from datetime import datetime, timedelta, timezone

from app.services.engineering import consumption_intervals, deviation_percent, mean, unbalance_percent


def test_mean_skips_missing():
    assert mean([230.0, None, 232.0]) == 231.0
    assert mean([None, None]) is None


def test_unbalance_zero_denominator():
    assert unbalance_percent([0.0, 0.0, 0.0]) is None
    assert unbalance_percent([230.0]) is None
    value = unbalance_percent([230.0, 220.0, 240.0])
    assert value is not None and value > 0


def test_deviation_safe():
    assert deviation_percent(None, 230) is None
    assert deviation_percent(253, 0) is None
    assert round(deviation_percent(253, 230), 2) == 10.0


def test_energy_reset_is_not_summed():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    samples = [
        (start, 100.0),
        (start + timedelta(hours=1), 110.0),
        (start + timedelta(hours=2), 5.0),
        (start + timedelta(hours=3), 8.0),
    ]
    result = consumption_intervals(samples)
    assert result["resets"] == 1
    assert result["total"] == 13.0
