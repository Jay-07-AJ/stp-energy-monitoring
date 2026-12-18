from __future__ import annotations

COLUMNS = ["v1n", "v2n", "v3n", "i1", "i2", "i3", "total_kw", "average_pf", "frequency", "thd_v1n", "thd_v2n", "thd_v3n"]
NOTE = (
    "IsolationForest flags multivariate deviations for engineering investigation. "
    "A statistical anomaly does not automatically identify an equipment fault."
)


def isolation_hits(rows):
    usable = []
    for row in rows:
        values = [getattr(row, column) for column in COLUMNS]
        if all(value is not None for value in values):
            usable.append((row, [float(value) for value in values]))
    if len(usable) < 25:
        return [], "IsolationForest was not run because fewer than 25 complete multivariate samples are available."
    import numpy as np
    from sklearn.ensemble import IsolationForest
    matrix = np.array([values for _, values in usable], dtype=float)
    model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
    prediction = model.fit_predict(matrix)
    hits = [row for (row, _), flag in zip(usable, prediction) if flag == -1]
    return hits, NOTE
