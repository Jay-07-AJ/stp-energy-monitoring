from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.alerts import Alert, AnomalyThreshold
from app.parameters import by_key, keys
from app.utils.timeutil import as_utc, utcnow

INVESTIGATION = "Detected deviation requiring engineering investigation. This is not, by itself, a confirmed equipment fault."
Z_KEYS = [
    "v1n", "v2n", "v3n", "v12", "v23", "v31", "i1", "i2", "i3", "neutral_current",
    "total_kw", "total_kva", "total_kvar", "average_pf", "pf1", "pf2", "pf3",
    "frequency", "average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n",
]


def classify(value, threshold: AnomalyThreshold):
    if value is None or not threshold.enabled:
        return None, None
    if threshold.critical_max is not None and value > threshold.critical_max:
        return "critical", threshold.critical_max
    if threshold.critical_min is not None and value < threshold.critical_min:
        return "critical", threshold.critical_min
    if threshold.warning_max is not None and value > threshold.warning_max:
        return "warning", threshold.warning_max
    if threshold.warning_min is not None and value < threshold.warning_min:
        return "warning", threshold.warning_min
    return None, None


def _exists(db: Session, parameter: str, method: str, reading_id: int | None) -> bool:
    query = db.query(Alert).filter(Alert.parameter_key == parameter, Alert.method == method)
    if reading_id is None:
        cutoff = utcnow() - timedelta(minutes=15)
        return query.filter(Alert.created_at >= cutoff).first() is not None
    return query.filter(Alert.reading_id == reading_id).first() is not None


def record(db: Session, *, timestamp, parameter, message, severity, actual, limit, method, reading_id, details):
    if _exists(db, parameter, method, reading_id):
        return None
    meta = by_key().get(parameter, {})
    unit = meta.get("unit") or ""
    text = message
    if unit and unit not in text:
        text = f"{text} {unit}".strip()
    alert = Alert(
        timestamp=timestamp,
        parameter_key=parameter,
        message=text,
        severity=severity,
        actual_value=actual,
        threshold_value=limit,
        method=method,
        reading_id=reading_id,
        acknowledged=False,
        details=details,
        created_at=utcnow(),
    )
    db.add(alert)
    return alert


def threshold_alerts(db: Session, row) -> int:
    thresholds = {item.parameter_key: item for item in db.query(AnomalyThreshold).all()}
    created = 0
    for key in keys():
        threshold = thresholds.get(key)
        if threshold is None:
            continue
        severity, limit = classify(getattr(row, key), threshold)
        if not severity:
            continue
        meta = by_key()[key]
        alert = record(
            db,
            timestamp=row.timestamp,
            parameter=key,
            message=f"{meta['name']} is {getattr(row, key)} {meta['unit']}, outside the {severity} limit of {limit}.",
            severity=severity,
            actual=getattr(row, key),
            limit=limit,
            method="threshold",
            reading_id=row.id,
            details=INVESTIGATION,
        )
        if alert:
            created += 1
    return created


def _zscores(values, window=30):
    found = []
    for index, value in enumerate(values):
        if value is None or index < window:
            continue
        prev = [item for item in values[index - window:index] if item is not None]
        if len(prev) < max(8, window // 2):
            continue
        mu = sum(prev) / len(prev)
        var = sum((item - mu) ** 2 for item in prev) / len(prev)
        std = var ** 0.5
        if std < 1e-9:
            continue
        found.append((index, (value - mu) / std))
    return found


def scan(db: Session, rows: list) -> dict:
    created = 0
    notes = []
    for row in rows:
        created += threshold_alerts(db, row)
    for key in Z_KEYS:
        values = [getattr(row, key) for row in rows]
        for index, score in _zscores(values):
            severity = "critical" if abs(score) >= 4 else "warning"
            row = rows[index]
            alert = record(
                db,
                timestamp=row.timestamp,
                parameter=key,
                message=f"Rolling Z-score for {by_key()[key]['name']} is {score:.2f}.",
                severity=severity,
                actual=getattr(row, key),
                limit=3.0,
                method="zscore",
                reading_id=row.id,
                details=INVESTIGATION + " Rolling window is 30 samples. |z| >= 3 is a warning and |z| >= 4 is critical.",
            )
            if alert:
                created += 1
    if len(rows) >= 2:
        gaps = []
        for prev, cur in zip(rows, rows[1:]):
            gaps.append((as_utc(cur.timestamp) - as_utc(prev.timestamp)).total_seconds())
        if len(gaps) >= 5:
            ordered = sorted(gaps)
            median = ordered[len(ordered) // 2]
            limit = max(60.0, median * 3)
            for gap, cur in zip(gaps, rows[1:]):
                if gap > limit:
                    alert = record(
                        db,
                        timestamp=cur.timestamp,
                        parameter="missing_readings",
                        message=f"Gap of {int(gap)} seconds exceeds 3x the recent median interval.",
                        severity="warning",
                        actual=gap,
                        limit=limit,
                        method="missing",
                        reading_id=cur.id,
                        details="A missing-sample gap is a data-quality event, not an electrical fault.",
                    )
                    if alert:
                        created += 1
    energy = []
    for prev, cur in zip(rows, rows[1:]):
        if prev.total_kwh is None or cur.total_kwh is None:
            continue
        energy.append((cur, cur.total_kwh - prev.total_kwh))
    deltas = [item[1] for item in energy if item[1] >= 0]
    if len(deltas) >= 8:
        ordered = sorted(deltas)
        median = ordered[len(ordered) // 2]
        for row, delta in energy:
            if delta > max(5.0, median * 3) and median > 0:
                alert = record(
                    db,
                    timestamp=row.timestamp,
                    parameter="total_kwh",
                    message=f"Active-energy interval increased by {delta:.3f} kWh, above 3x the recent median interval.",
                    severity="warning",
                    actual=delta,
                    limit=median * 3,
                    method="energy_step",
                    reading_id=row.id,
                    details=INVESTIGATION + " Negative register steps are handled as resets and are not alerted as consumption.",
                )
                if alert:
                    created += 1
    isolation_note = "IsolationForest was not run."
    try:
        from app.ml.isolation_forest import isolation_hits
        hits, isolation_note = isolation_hits(rows)
        for row in hits:
            alert = record(
                db,
                timestamp=row.timestamp,
                parameter="multivariate",
                message="IsolationForest marked this multivariate sample as a statistical deviation.",
                severity="warning",
                actual=None,
                limit=None,
                method="isolation_forest",
                reading_id=row.id,
                details=isolation_note,
            )
            if alert:
                created += 1
    except Exception as exc:
        isolation_note = f"IsolationForest could not run: {exc.__class__.__name__}"
        notes.append(isolation_note)
    if rows:
        latest = rows[-1]
        age = (utcnow() - as_utc(latest.timestamp)).total_seconds()
        from app.models.settings import ApplicationSetting
        settings = db.query(ApplicationSetting).first()
        stale = settings.stale_seconds if settings else 60
        if age > stale and latest.origin == "meter":
            alert = record(
                db,
                timestamp=utcnow(),
                parameter="communication",
                message="No fresh meter telemetry is available. The last packet is stale.",
                severity="critical",
                actual=age,
                limit=stale,
                method="communication",
                reading_id=None,
                details="Communication failure. Electrical values from this packet must not be treated as live.",
            )
            if alert:
                created += 1
    elif True:
        alert = record(
            db,
            timestamp=utcnow(),
            parameter="communication",
            message="No telemetry has been received.",
            severity="critical",
            actual=None,
            limit=None,
            method="communication",
            reading_id=None,
            details="The backend has no stored meter packets.",
        )
        if alert:
            created += 1
    db.commit()
    notes.append(isolation_note)
    return {"created": created, "notes": notes}
