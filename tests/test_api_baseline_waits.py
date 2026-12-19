"""``details.days_until_available`` on values that wait for a baseline (synthetic rows)."""

from datetime import date, timedelta
from typing import Any, cast

import pytest

from pulso.api import queries

DAY = date(2024, 3, 20)


class _Stored:
    def __init__(self, known_back: set[int]) -> None:
        self.known_back = known_back

    def stored(self, _family: str, first: date, last: date) -> dict[str, Any]:
        days = (first + timedelta(days=i) for i in range((last - first).days + 1))
        return {
            d.isoformat(): {"metrics": {"total_sleep_time": {"value": 400.0}}}
            for d in days
            if (DAY - d).days in self.known_back
        }


@pytest.mark.parametrize(
    ("known_back", "today", "expected"),
    [
        (set(), None, 8),
        ({1, 2, 3, 4, 5, 6}, 400.0, 1),
        ({2, 3, 4, 5, 6, 7}, 400.0, 7),
        ({1, 2}, 400.0, 5),
    ],
)
def test_days_until_seven_complete_nights(
    known_back: set[int], today: float | None, expected: int
) -> None:
    summary: dict[str, Any] = {
        "metrics": {
            "total_sleep_time": {"value": today},
            "sleep_debt": {
                "value": None,
                "reasons": [{"code": "seven_complete_nights_required"}],
                "details": None,
            },
        }
    }
    queries._annotate_baseline_waits(cast(queries.Context, _Stored(known_back)), DAY, summary)
    assert summary["metrics"]["sleep_debt"]["details"] == {"days_until_available": expected}
