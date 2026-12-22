import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mock_producer
from detector import CameraConfig, Zone


class DeterministicRandom:
    def choice(self, values):
        return values[0]

    def randint(self, lower, upper):
        return lower

    def random(self):
        return 0.9

    def uniform(self, lower, upper):
        return lower


class RecordingProducer:
    def __init__(self):
        self.events = []

    def publish(self, topic, event, key=None):
        self.events.append((topic, event, key))


class MockProducerTests(unittest.TestCase):
    def test_mock_stream_debounces_slots_and_emits_all_event_families(self):
        camera = CameraConfig(
            camera_id="cam-test",
            name="Test Camera",
            source="test.mp4",
            zones=(
                Zone("slot-1", "Slot 1", "PARKING_SLOT", ((0.1, 0.1), (0.2, 0.1), (0.2, 0.2))),
                Zone(
                    "no-parking-1",
                    "No Parking",
                    "NO_PARKING",
                    ((0.3, 0.3), (0.4, 0.3), (0.4, 0.4)),
                ),
                Zone("traffic-1", "Traffic", "TRAFFIC", ((0.5, 0.5), (0.6, 0.5), (0.6, 0.6))),
            ),
        )
        producer = RecordingProducer()
        sleep_results = [None, None, None, KeyboardInterrupt]
        with (
            patch.object(mock_producer.random, "Random", return_value=DeterministicRandom()),
            patch.object(mock_producer.time, "sleep", side_effect=sleep_results),
            self.assertRaises(KeyboardInterrupt),
        ):
            mock_producer.run_mock_stream(producer, [camera], violation_threshold_sec=0.0)

        slot_events = [
            event for topic, event, _ in producer.events
            if topic == mock_producer.SLOT_EVENTS_TOPIC
            and event["event_type"] == "SLOT_STATE_CHANGED"
        ]
        self.assertEqual(len(slot_events), 1)
        self.assertEqual(slot_events[0]["zone_id"], "slot-1")
        self.assertTrue(
            any(topic == mock_producer.CONGESTION_TOPIC for topic, _, _ in producer.events)
        )
        self.assertTrue(
            any(topic == mock_producer.VIOLATIONS_TOPIC for topic, _, _ in producer.events)
        )


if __name__ == "__main__":
    unittest.main()
