"""Synthetic regression checks for the freshness of published pulse intervals."""

import pytest

from pulso.ble.state import LivePublisher
from pulso.protocol.heart_rate import HeartRateMeasurement


@pytest.fixture
def publisher(monkeypatch: pytest.MonkeyPatch) -> LivePublisher:
    result = LivePublisher()
    monkeypatch.setattr(result, "publish", lambda: None)
    monkeypatch.setattr("pulso.ble.state.time.time_ns", lambda: 10_000_000_000)
    return result


@pytest.mark.parametrize("rr", [(), (0,), (900, 0)])
def test_missing_or_zero_intervals_clear_previous_values(
    publisher: LivePublisher, rr: tuple[int, ...]
) -> None:
    publisher.sample(HeartRateMeasurement(60, True, (950, 1050) * 10))
    publisher.sample(HeartRateMeasurement(61, True, rr))

    assert publisher.state.hr_bpm == 61
    assert publisher.state.rr_ms == []

    publisher.sample(HeartRateMeasurement(62, True, (970,)))
    assert publisher.state.rr_ms == [970]


@pytest.mark.parametrize("next_ms", [15_001, 9_999])
def test_new_sample_starts_interval_buffer_after_gap_or_clock_reversal(
    publisher: LivePublisher, monkeypatch: pytest.MonkeyPatch, next_ms: int
) -> None:
    publisher.sample(HeartRateMeasurement(60, True, (950, 1050)))
    monkeypatch.setattr("pulso.ble.state.time.time_ns", lambda: next_ms * 1_000_000)

    publisher.sample(HeartRateMeasurement(61, True, (970,)))

    assert publisher.state.rr_ms == [970]


def test_contact_loss_breaks_interval_buffer(publisher: LivePublisher) -> None:
    publisher.sample(HeartRateMeasurement(60, True, (950, 1050)))
    publisher.sample(HeartRateMeasurement(60, False, (970,)))
    publisher.sample(HeartRateMeasurement(61, True, (980,)))

    assert publisher.state.rr_ms == [980]


def test_intervals_expire_even_when_heart_rate_is_missing(
    publisher: LivePublisher, monkeypatch: pytest.MonkeyPatch
) -> None:
    publisher.sample(HeartRateMeasurement(0, True, (950, 1050)))
    monkeypatch.setattr("pulso.ble.state.time.time", lambda: 15.001)

    publisher.expire_sample()

    assert publisher.state.hr_bpm is None
    assert publisher.state.rr_ms == []


def test_continuous_samples_keep_latest_twenty_intervals(publisher: LivePublisher) -> None:
    publisher.sample(HeartRateMeasurement(60, True, (950, 1050) * 10))
    publisher.sample(HeartRateMeasurement(61, True, (970,)))

    assert publisher.state.rr_ms == [1050, *([950, 1050] * 9), 970]
