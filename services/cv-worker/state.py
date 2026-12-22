from __future__ import annotations


class OccupancyDebouncer:
    """Require a stable state across more than three observations."""

    def __init__(self, zone_ids: list[str], confirmation_checks: int = 4) -> None:
        if confirmation_checks < 4:
            raise ValueError("confirmation_checks must be at least 4")
        self._confirmation_checks = confirmation_checks
        self._stable = {zone_id: "UNKNOWN" for zone_id in zone_ids}
        self._candidate = {zone_id: None for zone_id in zone_ids}
        self._candidate_checks = {zone_id: 0 for zone_id in zone_ids}

    def update(self, occupied_zone_ids: set[str]) -> list[tuple[str, str]]:
        transitions: list[tuple[str, str]] = []
        for zone_id, stable_state in self._stable.items():
            candidate_state = "OCCUPIED" if zone_id in occupied_zone_ids else "VACANT"
            if self._candidate[zone_id] == candidate_state:
                self._candidate_checks[zone_id] += 1
            else:
                self._candidate[zone_id] = candidate_state
                self._candidate_checks[zone_id] = 1

            if (
                self._candidate_checks[zone_id] >= self._confirmation_checks
                and stable_state != candidate_state
            ):
                self._stable[zone_id] = candidate_state
                transitions.append((zone_id, candidate_state))
        return transitions
