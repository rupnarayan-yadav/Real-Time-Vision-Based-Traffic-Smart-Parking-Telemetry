import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import _video_source


class VideoSourceTests(unittest.TestCase):
    def test_relative_video_path_is_resolved_under_sample_directory_as_string(self):
        source = _video_source("north.mp4", Path("sample-videos"))

        self.assertEqual(source, str(Path("sample-videos") / "north.mp4"))

    def test_numeric_source_selects_camera_device(self):
        self.assertEqual(_video_source("0", Path("sample-videos")), 0)


if __name__ == "__main__":
    unittest.main()
