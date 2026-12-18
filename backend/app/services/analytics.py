from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from app.parameters import by_key, keys
from app.services.engineering import (
    CONSUMPTION_NOTE, PHASE_POWER_NOTE, THD_NOTE, UNBALANCE_NOTE,
    consumption_intervals, deviation_percent, mean, phase_share, stats, unbalance_percent,
)
from app.utils.timeutil import as_utc


def _vals(rows, key):
    return [getattr(row, key) for row in rows]


def _local(ts, tzname):
    try:
        zone = ZoneInfo(tzname)
    except Exception:
        zone = ZoneInfo("Asia/Kolkata")
    return as_utc(ts).astimezone(zone)


def voltage_report(rows, nominal_ln, nominal_ll):
    latest = rows[-1] if rows else None
    phases = [getattr(latest, "v1n", None), getattr(latest, "v2n", None), getattr(latest, "v3n", None)] if latest else [None, None, None]
    lines = [getattr(latest, "v12", None), getattr(latest, "v23", None), getattr(latest, "v31", None)] if latest else [None, None, None]
    return {
        "method": {"average": "Arithmetic mean of available readings. Missing values are excluded.", "unbalance": UNBALANCE_NOTE, "deviation": "(measured - nominal) / nominal x 100."},
        "latest": {
            "average_ln": mean(phases),
            "average_ll": mean(lines),
            "unbalance_ln": unbalance_percent(phases),
            "unbalance_ll": unbalance_percent(lines),
            "deviation_ln": {key: deviation_percent(getattr(latest, key), nominal_ln) if latest else None for key in ("v1n", "v2n", "v3n")},
            "deviation_ll": {key: deviation_percent(getattr(latest, key), nominal_ll) if latest else None for key in ("v12", "v23", "v31")},
        },
        "stats": {key: stats(_vals(rows, key)) for key in ("v1n", "v2n", "v3n", "v12", "v23", "v31")},
    }


def current_report(rows):
    latest = rows[-1] if rows else None
    currents = [getattr(latest, key, None) if latest else None for key in ("i1", "i2", "i3")]
    return {
        "method": {"unbalance": UNBALANCE_NOTE, "share": "Phase share uses available phase currents only."},
        "latest": {
            "unbalance": unbalance_percent(currents),
            "neutral": getattr(latest, "neutral_current", None) if latest else None,
            "distribution": phase_share(currents),
        },
        "stats": {key: stats(_vals(rows, key)) for key in ("i1", "i2", "i3", "neutral_current")},
    }


def power_report(rows):
    return {
        "method": {"phase_power": PHASE_POWER_NOTE},
        "stats": {key: stats(_vals(rows, key)) for key in ("total_kw", "total_kva", "total_kvar")},
        "latest": {key: getattr(rows[-1], key) if rows else None for key in ("total_kw", "total_kva", "total_kvar")},
    }


def power_factor_report(rows):
    latest = rows[-1] if rows else None
    return {
        "stats": {key: stats(_vals(rows, key)) for key in ("average_pf", "pf1", "pf2", "pf3")},
        "latest": {key: getattr(latest, key) if latest else None for key in ("average_pf", "pf1", "pf2", "pf3")},
    }


def quality_report(rows):
    latest = rows[-1] if rows else None
    return {
        "method": {"average_voltage_thd": THD_NOTE},
        "stats": {key: stats(_vals(rows, key)) for key in ("average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n")},
        "latest": {key: getattr(latest, key) if latest else None for key in ("average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n")},
        "calculated": latest is not None and (json.loads(latest.field_sources or "{}").get("average_voltage_thd") == "calculated"),
    }


def _bucket(intervals, tzname, kind):
    grouped = defaultdict(float)
    counted = defaultdict(int)
    for item in intervals:
        if item["delta"] is None:
            continue
        local = _local(item["end"], tzname)
        if kind == "hour":
            key = local.strftime("%Y-%m-%d %H:00")
        elif kind == "day":
            key = local.date().isoformat()
        elif kind == "week":
            key = f"{local.isocalendar().year}-W{local.isocalendar().week:02d}"
        else:
            key = local.strftime("%Y-%m")
        grouped[key] += item["delta"]
        counted[key] += 1
    return [{"period": key, "consumption": grouped[key], "intervals": counted[key]} for key in sorted(grouped)]


def _shift_name(local, shifts):
    minutes = local.hour * 60 + local.minute
    for shift in shifts:
        start_h, start_m = [int(part) for part in shift["start"].split(":")]
        end_h, end_m = [int(part) for part in shift["end"].split(":")]
        start = start_h * 60 + start_m
        end = end_h * 60 + end_m
        if start == end:
            continue
        if start < end and start <= minutes < end:
            return shift["name"]
        if start > end and (minutes >= start or minutes < end):
            return shift["name"]
    return None


def energy_report(rows, tzname, shifts, shifts_configured):
    registers = {}
    for field in ("total_kwh", "total_kvah", "total_kvarh"):
        result = consumption_intervals([(as_utc(row.timestamp), getattr(row, field)) for row in rows])
        registers[field] = {
            "consumption": result["total"],
            "resets": result["resets"],
            "gaps": result["gaps"],
            "samples": result["samples"],
            "first": result["intervals"][0]["start"].isoformat() if result["intervals"] else None,
            "last": result["intervals"][-1]["end"].isoformat() if result["intervals"] else None,
        }
        result["_intervals"] = result["intervals"]
        registers[field]["_intervals"] = result["intervals"]
    active = registers["total_kwh"]["_intervals"]
    demand = [row.total_kw for row in rows if row.total_kw is not None]
    shift_totals = []
    if shifts_configured and shifts:
        grouped = defaultdict(float)
        for item in active:
            if item["delta"] is None:
                continue
            name = _shift_name(_local(item["end"], tzname), shifts)
            if name:
                grouped[name] += item["delta"]
        shift_totals = [{"shift": name, "kwh": grouped[name]} for name in grouped]
    daily = _bucket(active, tzname, "day")
    return {
        "note": CONSUMPTION_NOTE,
        "phase_power_note": PHASE_POWER_NOTE,
        "registers": {key: {k: v for k, v in value.items() if k != "_intervals"} for key, value in registers.items()},
        "demand": {"peak_kw": max(demand) if demand else None, "mean_kw": sum(demand) / len(demand) if demand else None, "samples": len(demand)},
        "daily": daily,
        "weekly": _bucket(active, tzname, "week"),
        "monthly": _bucket(active, tzname, "month"),
        "hourly": _bucket(active, tzname, "hour")[-72:],
        "shifts_configured": bool(shifts_configured),
        "shifts": shift_totals if shifts_configured else [],
        "shift_message": None if shifts_configured else "Shift windows are not configured. Set them in Settings before shift consumption is calculated. No fixed plant roster is assumed.",
    }


def recommendations(voltage, current, power_factor, quality, energy):
    items = []
    unbalance = voltage["latest"]["unbalance_ln"]
    if unbalance is not None and unbalance > 2:
        items.append("Phase-to-neutral voltage unbalance is above 2%. Compare feeder loading across phases before treating it as an equipment fault.")
    pf = power_factor["latest"]["average_pf"]
    if pf is not None and pf < 0.9:
        items.append("Average power factor is below 0.90. Review inductive load and correction equipment. This is an investigation item.")
    thd = quality["latest"]["average_voltage_thd"]
    if thd is not None and thd > 5:
        items.append("Average voltage THD is above 5%. Review nonlinear loads. The average is calculated from the three phase THD readings when all three are present.")
    if energy["registers"]["total_kwh"]["resets"]:
        items.append("One or more negative active-energy steps were excluded as meter resets or rollovers. Confirm the register was not replaced or cleared.")
    if not items:
        items.append("No configured investigation threshold was crossed in the latest sample of this period. Continue routine monitoring.")
    return items
