"""Synthetic recipes of science.md §8.4 (energy)."""

from __future__ import annotations

import numpy as np
import pytest

from pulso.analytics import energy as en

M_KJ = -55.0969 + 0.6309 * 150 + 0.1988 * 80 + 0.2017 * 30
F_KJ = -20.4022 + 0.4472 * 150 - 0.1263 * 80 + 0.0740 * 30


def _session(hr: float = 150.0, minutes: int = 30) -> tuple[np.ndarray, np.ndarray]:
    h = np.full(minutes * 60, hr)
    return h, np.ones(h.size, dtype=bool)


def test_resting_energy_expenditure() -> None:  # resting_energy_expenditure
    assert en.resting_energy_expenditure("male", 30, 80, 180).value == 1780
    assert en.resting_energy_expenditure("female", 30, 80, 180).value == 1614
    assert en.resting_energy_expenditure(None, 30, 80, 180).quality == "unsupported"
    assert en.resting_energy_expenditure("male", 15, 80, 180).value is None
    assert en.resting_energy_expenditure("male", 30, 20, 180).value is None
    assert en.resting_energy_expenditure("male", float("nan"), 80, 180).value is None
    assert en.resting_energy_expenditure("female", 30, 31, 121).quality == "low"


def test_exercise_energy_gross_male_female() -> None:  # exercise_energy_gross
    hr, mask = _session()
    male = en.exercise_energy_gross(hr, mask, "male", 30, 80, 190)
    female = en.exercise_energy_gross(hr, mask, "female", 30, 80, 190)
    assert pytest.approx(61.4931, abs=1e-4) == M_KJ
    assert male.value == pytest.approx(M_KJ * 30 / 4.184)
    assert female.value == pytest.approx(38.7938 * 30 / 4.184, abs=1e-3)
    assert female.value == pytest.approx(278.1582, abs=1e-3)
    assert male.details["modeled_minutes"] == 30


def test_exercise_energy_gross_domain_and_gates() -> None:
    hr, mask = _session(60.0)  # 31.6% HRmax: outside the model domain
    assert en.exercise_energy_gross(hr, mask, "male", 30, 80, 190).value is None
    hr, mask = _session(150.0, 5)  # <10 eligible minutes
    assert en.exercise_energy_gross(hr, mask, "male", 30, 80, 190).value is None
    hr, mask = _session()
    hr[:400] = np.nan  # coverage <90%
    assert en.exercise_energy_gross(hr, mask, "male", 30, 80, 190).value is None
    hr, mask = _session()
    hr[:400] = 60.0  # valid HR but outside domain for >10% of the session
    assert en.exercise_energy_gross(hr, mask, "male", 30, 80, 190).value is None
    hr, mask = _session()
    assert en.exercise_energy_gross(hr, mask, "male", 60, 80, 190).value is None
    assert en.exercise_energy_gross(hr, mask, "male", 30, 150, 190).value is None
    assert en.exercise_energy_gross(hr, mask, None, 30, 80, 190).quality == "unsupported"
    assert en.exercise_energy_gross(hr, np.zeros(hr.size, bool), "male", 30, 80, 190).value is None
    cand = en.exercise_energy_gross(hr, mask, "male", 30, 80, 190, passive_candidate=True)
    assert "passive_candidate_modality_unknown" in cand.reasons


def test_exercise_energy_net() -> None:  # exercise_energy_net
    hr, mask = _session()
    gross = en.exercise_energy_gross(hr, mask, "male", 30, 80, 190)
    ree = en.resting_energy_expenditure("male", 30, 80, 180)
    net = en.exercise_energy_net(gross, ree)
    assert net.value == pytest.approx(gross.value - 1780 * 30 / 1440)
    no_ree = en.resting_energy_expenditure(None, 30, 80, 180)
    assert en.exercise_energy_net(gross, no_ree).value is None
    low_gross = en.exercise_energy_gross(hr[:0], mask[:0], "male", 30, 80, 190)
    assert en.exercise_energy_net(low_gross, ree).value is None


def test_exercise_energy_net_never_negative() -> None:
    from pulso.analytics._signal import MetricResult

    tiny = MetricResult(
        "exercise_energy_gross",
        1.0,
        "kcal",
        "low",
        "experimental",
        (),
        600,
        {"modeled_minutes": 30.0},
    )
    ree = en.resting_energy_expenditure("male", 30, 80, 180)
    assert en.exercise_energy_net(tiny, ree).value == 0.0


def test_energy_accounted() -> None:  # energy_accounted
    from pulso.analytics._signal import MetricResult

    ree = en.resting_energy_expenditure("male", 30, 80, 180)
    net = MetricResult("exercise_energy_net", 400.0, "kcal", "low", "convention")
    assert en.energy_accounted(ree, 86400, [net], True).value == pytest.approx(2180)
    assert en.energy_accounted(ree, 86400, [], True).value == pytest.approx(1780)
    missing = MetricResult("exercise_energy_net", None, "kcal", "insufficient", "convention")
    assert en.energy_accounted(ree, 86400, [net, missing], True).value is None
    assert en.energy_accounted(ree, 23 * 3600, [], True).value == pytest.approx(1780 * 23 / 24)
    assert en.energy_accounted(ree, 86400, [net], False).value is None
    bad = en.resting_energy_expenditure(None, 30, 80, 180)
    assert en.energy_accounted(bad, 86400, [], True).value is None
    assert en.energy_accounted(ree, 0, [], True).value is None
