import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detector import VehicleDetection, Zone, ZoneMatcher, load_camera_configs


class ZoneMatcherTests(unittest.TestCase):
    def setUp(self):
        self.zone = Zone(
            "slot-1",
            "Slot 1",
            "PARKING_SLOT",
            ((0.1, 0.1), (0.5, 0.1), (0.5, 0.5), (0.1, 0.5)),
        )
        self.matcher = ZoneMatcher()

    def test_matches_detection_by_centroid_inside_zone(self):
        detection = VehicleDetection("42", "car", 0.9, (20, 20, 40, 40), (30, 30))

        self.assertEqual(self.matcher.matching_zones(detection, (self.zone,), (100, 100, 3)), [self.zone])

    def test_matches_detection_by_bbox_iou_when_centroid_is_outside(self):
        detection = VehicleDetection("43", "car", 0.9, (42, 20, 58, 40), (50, 30))
        matcher = ZoneMatcher(centroid_iou_threshold=0.05)

        self.assertEqual(matcher.matching_zones(detection, (self.zone,), (100, 100, 3)), [self.zone])

    def test_default_camera_configuration_is_valid(self):
        config_path = Path(__file__).resolve().parents[1] / "config" / "zones.json"

        cameras = load_camera_configs(config_path)

        self.assertEqual(len(cameras), 2)
        self.assertTrue(all(any(zone.zone_type == "PARKING_SLOT" for zone in camera.zones) for camera in cameras))


if __name__ == "__main__":
    unittest.main()
