from __future__ import annotations

from datetime import datetime

PHASE_POWER_NOTE = (
    "The Selec MFM384-C mapping used by this system provides total active, apparent and reactive power only. "
    "Phase-specific kW, kVA and kVAr are not estimated."
)
THD_NOTE = (
    "Average voltage THD is calculated as (THD R + THD Y + THD B) / 3 "
    "only when all three phase readings are present. A missing phase is never treated as zero."
)
UNBALANCE_NOTE = (
    "Unbalance percent is the maximum absolute deviation from the average of the available phases, "
    "divided by that average, times 100. The result is undefined when fewer than two readings are present "
    "or the average is zero."
)
CONSUMPTION_NOTE = (
    "Interval consumption is the difference between successive cumulative register readings. "
    "Negative differences are treated as meter resets or rollovers and are excluded from totals. "
    "Cumulative register values are never summed as if they were interval consumption."
)


def finite(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def mean(values):
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def stats(values):
    nums = [v for v in values if v is not None]
    if not nums:
        return {"min": None, "max": None, "avg": None, "count": 0}
    return {"min": min(nums), "max": max(nums), "avg": sum(nums) / len(nums), "count": len(nums)}


def unbalance_percent(values):
    nums = [v for v in values if v is not None]
    if len(nums) < 2:
        return None
    avg = sum(nums) / len(nums)
    if abs(avg) < 1e-9:
        return None
    return max(abs(v - avg) for v in nums) / avg * 100.0


def deviation_percent(value, nominal):
    if value is None or nominal is None or abs(nominal) < 1e-9:
        return None
    return (value - nominal) / nominal * 100.0


def phase_share(currents):
    partial = any(c is None for c in currents)
    present = [c for c in currents if c is not None]
    if len(present) < 2:
        return {"shares": [None, None, None], "partial": True, "note": "At least two phase currents are required."}
    total = sum(present)
    if abs(total) < 1e-9:
        return {
            "shares": None,
            "partial": partial,
            "note": "Sum of available phase currents is zero, so percentage share is undefined.",
        }
    shares = [None if c is None else c / total * 100.0 for c in currents]
    note = "Share of each phase current over the sum of available phase currents."
    if partial:
        note += " One or more phases were missing and were excluded rather than treated as zero."
    return {"shares": shares, "partial": partial, "note": note}


def consumption_intervals(samples):
    """samples: sequence of (timestamp, value) sorted by time. value may be None."""
    usable = [(ts, val) for ts, val in samples if val is not None]
    intervals = []
    resets = 0
    gaps = 0
    for prev, cur in zip(usable, usable[1:]):
        delta = cur[1] - prev[1]
        gap_s = (cur[0] - prev[0]).total_seconds() if isinstance(cur[0], datetime) else None
        status = "ok"
        counted = delta
        if gap_s is not None and gap_s > 6 * 3600:
            status = "gap"
            gaps += 1
        if delta < -1e-6:
            status = "reset"
            resets += 1
            counted = None
        intervals.append({
            "start": prev[0],
            "end": cur[0],
            "delta": counted,
            "raw_delta": delta,
            "status": status,
            "gap_seconds": gap_s,
        })
    total = sum(item["delta"] for item in intervals if item["delta"] is not None and item["status"] != "reset")
    return {"intervals": intervals, "total": total, "resets": resets, "gaps": gaps, "samples": len(usable)}
