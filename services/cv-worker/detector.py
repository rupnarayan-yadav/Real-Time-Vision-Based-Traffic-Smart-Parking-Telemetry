from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from ultralytics import YOLO

LOGGER = logging.getLogger(__name__)
VEHICLE_CLASSES = (2, 3, 5, 7)
ALLOWED_ZONE_TYPES = {"PARKING_SLOT", "NO_PARKING", "TRAFFIC"}


@dataclass(frozen=True)
class Zone:
    zone_id: str
    name: str
    zone_type: str
    polygon: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class CameraConfig:
    camera_id: str
    name: str
    source: str
    zones: tuple[Zone, ...]


@dataclass(frozen=True)
class VehicleDetection:
    track_id: str | None
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]
    centroid: tuple[float, float]


def load_camera_configs(config_path: str | Path) -> list[CameraConfig]:
    path = Path(config_path)
    with path.open(encoding="utf-8") as config_file:
        document: Any = json.load(config_file)
    if not isinstance(document, dict) or not isinstance(document.get("cameras"), list):
        raise ValueError(f"Expected a cameras array in {path}")

    cameras: list[CameraConfig] = []
    seen_camera_ids: set[str] = set()
    seen_zone_ids: set[str] = set()
    for camera_data in document["cameras"]:
        if not isinstance(camera_data, dict):
            raise ValueError("Each camera entry must be a JSON object")
        camera_id = _required_string(camera_data, "camera_id")
        if camera_id in seen_camera_ids:
            raise ValueError(f"Duplicate camera_id: {camera_id}")
        seen_camera_ids.add(camera_id)
        zones_data = camera_data.get("zones")
        if not isinstance(zones_data, list):
            raise ValueError(f"Camera {camera_id} must define a zones array")

        zones: list[Zone] = []
        for zone_data in zones_data:
            if not isinstance(zone_data, dict):
                raise ValueError(f"Zones for {camera_id} must be JSON objects")
            zone_id = _required_string(zone_data, "zone_id")
            if zone_id in seen_zone_ids:
                raise ValueError(f"Duplicate zone_id: {zone_id}")
            seen_zone_ids.add(zone_id)
            zone_type = _required_string(zone_data, "zone_type")
            if zone_type not in ALLOWED_ZONE_TYPES:
                raise ValueError(f"Unsupported zone type {zone_type!r} for {zone_id}")
            polygon_data = zone_data.get("polygon")
            if not isinstance(polygon_data, list) or len(polygon_data) < 3:
                raise ValueError(f"Zone {zone_id} needs at least three polygon points")
            polygon: list[tuple[float, float]] = []
            for point in polygon_data:
                if (
                    not isinstance(point, list)
                    or len(point) != 2
                    or any(not isinstance(value, (int, float)) for value in point)
                ):
                    raise ValueError(f"Zone {zone_id} has an invalid polygon point")
                x, y = float(point[0]), float(point[1])
                if not 0.0 <= x <= 1.0 or not 0.0 <= y <= 1.0:
                    raise ValueError(f"Zone {zone_id} polygon coordinates must be normalized")
                polygon.append((x, y))

            zones.append(
                Zone(
                    zone_id=zone_id,
                    name=_required_string(zone_data, "name"),
                    zone_type=zone_type,
                    polygon=tuple(polygon),
                )
            )

        cameras.append(
            CameraConfig(
                camera_id=camera_id,
                name=_required_string(camera_data, "name"),
                source=_required_string(camera_data, "source"),
                zones=tuple(zones),
            )
        )
    if not cameras:
        raise ValueError("At least one camera must be configured")
    return cameras


def _required_string(data: dict[str, Any], field_name: str) -> str:
    value = data.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {field_name}")
    return value.strip()


class ZoneMatcher:
    def __init__(self, centroid_iou_threshold: float = 0.15) -> None:
        if not 0.0 <= centroid_iou_threshold <= 1.0:
            raise ValueError("centroid_iou_threshold must be between 0 and 1")
        self._iou_threshold = centroid_iou_threshold

    def matching_zones(
        self,
        detection: VehicleDetection,
        zones: tuple[Zone, ...],
        frame_shape: tuple[int, ...],
    ) -> list[Zone]:
        height, width = frame_shape[:2]
        x1, y1, x2, y2 = detection.bbox
        matches: list[Zone] = []
        for zone in zones:
            polygon = np.asarray(
                [(int(x * width), int(y * height)) for x, y in zone.polygon],
                dtype=np.int32,
            )
            inside = cv2.pointPolygonTest(polygon, detection.centroid, False) >= 0
            polygon_x, polygon_y, polygon_width, polygon_height = cv2.boundingRect(polygon)
            overlap = _box_iou(
                (x1, y1, x2, y2),
                (
                    float(polygon_x),
                    float(polygon_y),
                    float(polygon_x + polygon_width),
                    float(polygon_y + polygon_height),
                ),
            )
            if inside or overlap >= self._iou_threshold:
                matches.append(zone)
        return matches


def _box_iou(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> float:
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[2], second[2])
    bottom = min(first[3], second[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    first_area = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    second_area = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    union = first_area + second_area - intersection
    return intersection / union if union > 0 else 0.0


class YOLOv8Detector:
    def __init__(
        self,
        model_path: str,
        confidence: float = 0.35,
        device: str | None = None,
    ) -> None:
        if not 0.0 < confidence < 1.0:
            raise ValueError("confidence must be between 0 and 1")
        LOGGER.info("Loading YOLO model %s", model_path)
        self._model = YOLO(model_path)
        self._confidence = confidence
        self._device = device or None

    def detect(self, frame: np.ndarray) -> list[VehicleDetection]:
        results = self._model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=list(VEHICLE_CLASSES),
            conf=self._confidence,
            device=self._device,
            verbose=False,
        )
        if not results or results[0].boxes is None:
            return []

        boxes = results[0].boxes
        coordinates = boxes.xyxy.cpu().tolist()
        class_ids = boxes.cls.cpu().tolist()
        confidences = boxes.conf.cpu().tolist()
        track_ids = boxes.id.cpu().tolist() if boxes.id is not None else [None] * len(coordinates)
        names = results[0].names
        detections: list[VehicleDetection] = []
        for coordinates_item, class_id, confidence, track_id in zip(
            coordinates, class_ids, confidences, track_ids
        ):
            x1, y1, x2, y2 = (float(value) for value in coordinates_item)
            detections.append(
                VehicleDetection(
                    track_id=str(int(track_id)) if track_id is not None else None,
                    class_name=str(names[int(class_id)]),
                    confidence=float(confidence),
                    bbox=(x1, y1, x2, y2),
                    centroid=((x1 + x2) / 2, (y1 + y2) / 2),
                )
            )
        return detections
