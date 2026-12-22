from __future__ import annotations

import logging
import math
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2

from detector import (
    CameraConfig,
    VehicleDetection,
    YOLOv8Detector,
    Zone,
    ZoneMatcher,
    load_camera_configs,
)
from producer import KafkaEventProducer
from state import OccupancyDebouncer

LOGGER = logging.getLogger("cv-worker")
SLOT_EVENTS_TOPIC = "parking.slot.events"
CONGESTION_TOPIC = "traffic.congestion.metrics"
VIOLATIONS_TOPIC = "parking.violations"


@dataclass
class DwellRecord:
    zone_id: str
    first_seen: float
    last_seen: float
    violation_emitted: bool = False


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _positive_int(name: str, default: int, minimum: int = 1) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _positive_float(name: str, default: float) -> float:
    raw_value = os.getenv(name, str(default))
    try:
        value = float(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be a number") from error
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and greater than zero")
    return value


def _env_flag(name: str, default: bool) -> bool:
    raw_value = os.getenv(name, str(default)).strip().lower()
    if raw_value in {"1", "true", "yes", "on"}:
        return True
    if raw_value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


def _event(event_type: str, camera_id: str, **fields: Any) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "camera_id": camera_id,
        "timestamp": _utc_timestamp(),
        **fields,
    }


def _video_source(source: str, sample_video_dir: Path) -> str | int:
    if source.isdecimal():
        return int(source)
    path = Path(source)
    return str(path if path.is_absolute() else sample_video_dir / path)


def _congestion_level(vehicle_count: int) -> str:
    if vehicle_count < 5:
        return "LOW"
    if vehicle_count < 10:
        return "MODERATE"
    return "HEAVY"


def _publish_slot_transition(
    producer: KafkaEventProducer,
    camera_id: str,
    zone: Zone,
    state: str,
) -> None:
    event = _event(
        "SLOT_STATE_CHANGED",
        camera_id,
        zone_id=zone.zone_id,
        zone_name=zone.name,
        state=state,
        occupied=state == "OCCUPIED",
    )
    producer.publish(SLOT_EVENTS_TOPIC, event, key=f"{camera_id}:{zone.zone_id}")
    LOGGER.info("%s changed to %s on camera %s", zone.zone_id, state, camera_id)


def _process_camera(
    camera: CameraConfig,
    producer: KafkaEventProducer,
    model_path: str,
    confidence: float,
    device: str | None,
    sample_video_dir: Path,
    frame_skip: int,
    confirmation_checks: int,
    violation_threshold_sec: float,
    metrics_interval_sec: float,
    video_loop: bool,
) -> None:
    source = _video_source(camera.source, sample_video_dir)
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(
            f"Could not open video source {source!s} for camera {camera.camera_id}; "
            "place the configured video under sample-videos or update zones.json"
        )

    try:
        detector = YOLOv8Detector(model_path, confidence, device)
        matcher = ZoneMatcher()
        parking_zones = tuple(zone for zone in camera.zones if zone.zone_type == "PARKING_SLOT")
        debouncer = OccupancyDebouncer(
            [zone.zone_id for zone in parking_zones],
            confirmation_checks,
        )
        zones_by_id = {zone.zone_id: zone for zone in parking_zones}
        dwell_records: dict[str, DwellRecord] = {}
        traffic_track_times: dict[str, float] = {}
        frame_index = 0
        last_metrics_at = 0.0

        while True:
            success, frame = capture.read()
            if not success:
                if video_loop:
                    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    success, frame = capture.read()
                    if not success:
                        raise RuntimeError(f"Video source {source!s} contains no readable frames")
                else:
                    break
            frame_index += 1
            if frame_index % frame_skip != 0:
                continue

            now = time.monotonic()
            detections = detector.detect(frame)
            matched_by_detection: list[tuple[VehicleDetection, list[Zone]]] = [
                (detection, matcher.matching_zones(detection, camera.zones, frame.shape))
                for detection in detections
            ]

            occupied_zone_ids = {
                zone.zone_id
                for _, matched_zones in matched_by_detection
                for zone in matched_zones
                if zone.zone_type == "PARKING_SLOT"
            }
            for zone_id, new_state in debouncer.update(occupied_zone_ids):
                _publish_slot_transition(producer, camera.camera_id, zones_by_id[zone_id], new_state)

            visible_no_parking_tracks: set[str] = set()
            active_traffic_tracks: set[str] = set()
            for detection, matched_zones in matched_by_detection:
                matched_no_parking = next(
                    (zone for zone in matched_zones if zone.zone_type == "NO_PARKING"),
                    None,
                )
                if matched_no_parking is not None and detection.track_id is not None:
                    track_key = f"{camera.camera_id}:{detection.track_id}"
                    visible_no_parking_tracks.add(track_key)
                    record = dwell_records.get(track_key)
                    if record is None or record.zone_id != matched_no_parking.zone_id:
                        record = DwellRecord(matched_no_parking.zone_id, now, now)
                        dwell_records[track_key] = record
                    record.last_seen = now
                    dwell_seconds = now - record.first_seen
                    if not record.violation_emitted and dwell_seconds >= violation_threshold_sec:
                        event = _event(
                            "VIOLATION_DETECTED",
                            camera.camera_id,
                            zone_id=record.zone_id,
                            track_id=detection.track_id,
                            violation_type="NO_PARKING_DWELL",
                            dwell_seconds=round(dwell_seconds, 2),
                            threshold_seconds=violation_threshold_sec,
                        )
                        producer.publish(
                            VIOLATIONS_TOPIC,
                            event,
                            key=f"{camera.camera_id}:{record.zone_id}:{detection.track_id}",
                        )
                        record.violation_emitted = True
                        LOGGER.warning(
                            "No-parking dwell violation on camera %s, track %s",
                            camera.camera_id,
                            detection.track_id,
                        )

                if detection.track_id is not None and any(
                    zone.zone_type == "TRAFFIC" for zone in matched_zones
                ):
                    active_traffic_tracks.add(detection.track_id)

            for track_key, record in list(dwell_records.items()):
                if track_key not in visible_no_parking_tracks and now - record.last_seen > 3.0:
                    del dwell_records[track_key]

            for track_id in active_traffic_tracks:
                traffic_track_times[track_id] = now
            traffic_track_times = {
                track_id: seen_at
                for track_id, seen_at in traffic_track_times.items()
                if now - seen_at <= 60.0
            }

            if now - last_metrics_at >= metrics_interval_sec:
                vehicle_count = len(active_traffic_tracks)
                metric_event = _event(
                    "CONGESTION_METRIC",
                    camera.camera_id,
                    vehicle_count=vehicle_count,
                    vehicles_per_minute=len(traffic_track_times),
                    congestion_level=_congestion_level(vehicle_count),
                )
                producer.publish(CONGESTION_TOPIC, metric_event, key=camera.camera_id)
                last_metrics_at = now
    finally:
        capture.release()
        LOGGER.info("Stopped camera worker %s", camera.camera_id)


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s",
    )
    default_config = Path(__file__).parent / "config" / "zones.json"
    cameras = load_camera_configs(os.getenv("ZONE_CONFIG_PATH", str(default_config)))
    use_mock_stream = _env_flag("USE_MOCK_STREAM", True)
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
    producer = KafkaEventProducer(bootstrap_servers)
    try:
        if use_mock_stream:
            from mock_producer import run_mock_stream

            run_mock_stream(
                producer,
                cameras,
                _positive_float("VIOLATION_THRESHOLD_SEC", 15.0),
            )
            return

        sample_video_dir = Path(os.getenv("SAMPLE_VIDEO_DIR", "sample-videos"))
        frame_skip = _positive_int("FRAME_SKIP", 3)
        confirmation_checks = _positive_int("DEBOUNCE_CHECKS", 4, minimum=4)
        violation_threshold_sec = _positive_float("VIOLATION_THRESHOLD_SEC", 15.0)
        metrics_interval_sec = _positive_float("METRICS_INTERVAL_SEC", 1.0)
        model_path = os.getenv("MODEL_PATH", "yolov8n.pt")
        confidence = float(os.getenv("YOLO_CONFIDENCE", "0.35"))
        device = os.getenv("YOLO_DEVICE") or None
        video_loop = _env_flag("VIDEO_LOOP", True)

        LOGGER.info(
            "Starting %d camera worker(s), frame skip=%d, debounce checks=%d",
            len(cameras),
            frame_skip,
            confirmation_checks,
        )
        with ThreadPoolExecutor(
            max_workers=len(cameras),
            thread_name_prefix="camera",
        ) as executor:
            futures = [
                executor.submit(
                    _process_camera,
                    camera,
                    producer,
                    model_path,
                    confidence,
                    device,
                    sample_video_dir,
                    frame_skip,
                    confirmation_checks,
                    violation_threshold_sec,
                    metrics_interval_sec,
                    video_loop,
                )
                for camera in cameras
            ]
            for future in as_completed(futures):
                future.result()
    finally:
        producer.flush()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        LOGGER.info("Shutdown requested")
