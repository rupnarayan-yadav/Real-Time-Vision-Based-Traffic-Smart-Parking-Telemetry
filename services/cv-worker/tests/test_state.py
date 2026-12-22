import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state import OccupancyDebouncer


class OccupancyDebouncerTests(unittest.TestCase):
    def test_requires_four_consecutive_observations(self) -> None:
        debouncer = OccupancyDebouncer(["slot-1"])

        self.assertEqual(debouncer.update({"slot-1"}), [])
        self.assertEqual(debouncer.update({"slot-1"}), [])
        self.assertEqual(debouncer.update({"slot-1"}), [])
        self.assertEqual(debouncer.update({"slot-1"}), [("slot-1", "OCCUPIED")])
        self.assertEqual(debouncer.update({"slot-1"}), [])

    def test_vacancy_transition_is_also_debounced(self) -> None:
        debouncer = OccupancyDebouncer(["slot-1"])
        for _ in range(4):
            debouncer.update({"slot-1"})

        for _ in range(3):
            self.assertEqual(debouncer.update(set()), [])
        self.assertEqual(debouncer.update(set()), [("slot-1", "VACANT")])

    def test_rejects_confirmation_count_of_three_or_less(self) -> None:
        with self.assertRaises(ValueError):
            OccupancyDebouncer(["slot-1"], confirmation_checks=3)


if __name__ == "__main__":
    unittest.main()
