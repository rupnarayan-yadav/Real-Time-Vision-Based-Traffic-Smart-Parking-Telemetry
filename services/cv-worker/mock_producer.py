from __future__ import annotations

import logging
import random
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from detector import CameraConfig
from producer import KafkaEventProducer
from state import OccupancyDebouncer

LOGGER = logging.getLogger("cv-worker.mock")
SLOT_EVENTS_TOPIC = "parking.slot.events"
CONGESTION_TOPIC = "traffic.congestion.metrics"
VIOLATIONS_TOPIC = "parking.violations"
VEHICLE_CLASSES = ("car", "motorcycle", "bus", "truck")


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _mock_event(event_type: str, camera_id: str, **fields: Any) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "camera_id": camera_id,
        "timestamp": _timestamp(),
        "mock": True,
        **fields,
    }


def run_mock_stream(
    producer: KafkaEventProducer,
    cameras: list[CameraConfig],
    violation_threshold_sec: float,
) -> None:
    random_generator = random.Random()
    slot_states = {
        zone.zone_id: random_generator.choice((False, True))
        for camera in cameras
        for zone in camera.zones
        if zone.zone_type == "PARKING_SLOT"
    }
    slot_debouncers = {
        camera.camera_id: OccupancyDebouncer(
            [zone.zone_id for zone in camera.zones if zone.zone_type == "PARKING_SLOT"]
        )
        for camera in cameras
    }
    illegal_since: dict[str, float | None] = {camera.camera_id: None for camera in cameras}
    violation_emitted: dict[str, bool] = {camera.camera_id: False for camera in cameras}
    traffic_counts = {camera.camera_id: random_generator.randint(1, 7) for camera in cameras}
    cycle = 0
    next_track_id = 1000
    LOGGER.info("Mock stream enabled; publishing multi-camera events every 1-2 seconds")

    while True:
        cycle += 1
        now = time.monotonic()
        for camera in cameras:
            parking_zones = [zone for zone in camera.zones if zone.zone_type == "PARKING_SLOT"]
            no_parking_zones = [zone for zone in camera.zones if zone.zone_type == "NO_PARKING"]
            if parking_zones and cycle > 1 and random_generator.random() < 0.25:
                zone = random_generator.choice(parking_zones)
                slot_states[zone.zone_id] = not slot_states[zone.zone_id]
            occupied_zone_ids = {
                zone.zone_id for zone in parking_zones if slot_states[zone.zone_id]
            }
            for zone_id, state in slot_debouncers[camera.camera_id].update(occupied_zone_ids):
                zone = next(zone for zone in parking_zones if zone.zone_id == zone_id)
                event = _mock_event(
                    "SLOT_STATE_CHANGED",
                    camera.camera_id,
                    zone_id=zone.zone_id,
                    zone_name=zone.name,
                    state=state,
                    occupied=state == "OCCUPIED",
                )
                producer.publish(
                    SLOT_EVENTS_TOPIC,
                    event,
                    key=f"{camera.camera_id}:{zone.zone_id}",
                )

            next_track_id += 1
            detection_zone = random_generator.choice(camera.zones) if camera.zones else None
            detection = _mock_event(
                "VEHICLE_DETECTED",
                camera.camera_id,
                track_id=str(next_track_id),
                class_name=random_generator.choice(VEHICLE_CLASSES),
                confidence=round(random_generator.uniform(0.72, 0.99), 2),
                zone_id=detection_zone.zone_id if detection_zone else None,
            )
            producer.publish(
                SLOT_EVENTS_TOPIC,
                detection,
                key=f"{camera.camera_id}:{next_track_id}",
            )

            traffic_counts[camera.camera_id] = max(
                0,
                min(30, traffic_counts[camera.camera_id] + random_generator.randint(-2, 3)),
            )
            vehicle_count = traffic_counts[camera.camera_id]
            congestion = (
                "LOW" if vehicle_count < 5 else "MODERATE" if vehicle_count < 10 else "HEAVY"
            )
            metric = _mock_event(
                "CONGESTION_METRIC",
                camera.camera_id,
                vehicle_count=vehicle_count,
                vehicles_per_minute=vehicle_count * random_generator.randint(3, 8),
                congestion_level=congestion,
            )
            producer.publish(CONGESTION_TOPIC, metric, key=camera.camera_id)

            if no_parking_zones:
                illegal_zone = no_parking_zones[0]
                started_at = illegal_since[camera.camera_id]
                if started_at is None and cycle >= 2:
                    illegal_since[camera.camera_id] = now
                    violation_emitted[camera.camera_id] = False
                    started_at = now
                    LOGGER.info(
                        "Mock vehicle entered no-parking zone %s on %s",
                        illegal_zone.zone_id,
                        camera.camera_id,
                    )
                if started_at is not None:
                    illegal_track_id = f"illegal-{camera.camera_id}"
                    producer.publish(
                        SLOT_EVENTS_TOPIC,
                        _mock_event(
                            "VEHICLE_DETECTED",
                            camera.camera_id,
                            track_id=illegal_track_id,
                            class_name="car",
                            confidence=0.96,
                            zone_id=illegal_zone.zone_id,
                        ),
                        key=f"{camera.camera_id}:{illegal_track_id}",
                    )
                    dwell_seconds = now - started_at
                    if (
                        not violation_emitted[camera.camera_id]
                        and dwell_seconds >= violation_threshold_sec
                    ):
                        producer.publish(
                            VIOLATIONS_TOPIC,
                            _mock_event(
                                "VIOLATION_DETECTED",
                                camera.camera_id,
                                zone_id=illegal_zone.zone_id,
                                track_id=illegal_track_id,
                                violation_type="NO_PARKING_DWELL",
                                dwell_seconds=round(dwell_seconds, 2),
                                threshold_seconds=violation_threshold_sec,
                            ),
                            key=f"{camera.camera_id}:{illegal_zone.zone_id}:{illegal_track_id}",
                        )
                        violation_emitted[camera.camera_id] = True
                        LOGGER.warning(
                            "Mock no-parking violation emitted for %s", camera.camera_id
                        )
                    if violation_emitted[camera.camera_id] and dwell_seconds >= violation_threshold_sec + 8:
                        illegal_since[camera.camera_id] = None
                        violation_emitted[camera.camera_id] = False

        time.sleep(random_generator.uniform(1.0, 2.0))
