from __future__ import annotations

import numpy as np
import pandas as pd

from app.parameters import by_key

FEATURE_COLS = ["elapsed", "hour_sin", "hour_cos", "lag_1", "lag_2", "lag_3", "roll_mean"]
MIN_LINEAR = 16
MIN_COMPLEX = 48


def _resample(rows, target: str, freq: str) -> pd.Series:
    meta = by_key()[target]
    stamps = []
    values = []
    for row in rows:
        value = getattr(row, target)
        if value is None:
            continue
        stamps.append(pd.Timestamp(row.timestamp))
        values.append(float(value))
    if not stamps:
        return pd.Series(dtype=float)
    index = pd.DatetimeIndex(stamps)
    if index.tz is None:
        index = index.tz_localize("UTC")
    else:
        index = index.tz_convert("UTC")
    series = pd.Series(values, index=index).sort_index()
    series = series[~series.index.duplicated(keep="last")]
    if meta["cumulative"]:
        return series.resample(freq).last().dropna()
    return series.resample(freq).mean().dropna()


def _features(series: pd.Series) -> pd.DataFrame:
    frame = pd.DataFrame({"y": series.astype(float)})
    origin = frame.index[0]
    elapsed = (frame.index - origin).total_seconds() / 3600.0
    hours = frame.index.hour + frame.index.minute / 60.0
    frame["elapsed"] = elapsed
    frame["hour_sin"] = np.sin(2 * np.pi * hours / 24.0)
    frame["hour_cos"] = np.cos(2 * np.pi * hours / 24.0)
    frame["lag_1"] = frame["y"].shift(1)
    frame["lag_2"] = frame["y"].shift(2)
    frame["lag_3"] = frame["y"].shift(3)
    frame["roll_mean"] = frame["y"].shift(1).rolling(3).mean()
    return frame.dropna()


def _model(name: str):
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import LinearRegression
    if name == "random_forest":
        return RandomForestRegressor(n_estimators=120, max_depth=8, random_state=42, n_jobs=1)
    if name == "gradient_boosting":
        return GradientBoostingRegressor(n_estimators=100, max_depth=3, learning_rate=0.08, random_state=42)
    return LinearRegression()


def forecast(rows, target: str, model_name: str, horizon: str) -> dict:
    if target not in by_key():
        return {"reliable": False, "message": "Unknown target parameter.", "predictions": [], "metrics": None}
    steps, freq = {"1h": (1, "1h"), "6h": (6, "1h"), "24h": (24, "1h"), "7d": (7, "1D")}.get(horizon, (24, "1h"))
    series = _resample(rows, target, freq)
    frame = _features(series) if len(series) else pd.DataFrame()
    samples = int(len(frame))
    base = {
        "target": target,
        "requested_model": model_name,
        "model": model_name,
        "horizon": horizon,
        "samples": samples,
        "frequency": freq,
        "predictions": [],
        "metrics": {"mae": None, "rmse": None, "r2": None, "test_samples": 0, "train_samples": 0},
        "reliable": False,
        "split": "chronological 80/20, no random shuffle",
        "features": FEATURE_COLS,
    }
    if samples < MIN_LINEAR:
        base["message"] = (
            f"Only {samples} feature rows are available after lag and rolling-mean engineering. "
            f"At least {MIN_LINEAR} are required before a forecast is shown. LinearRegression is the fallback, "
            "and it is not treated as reliable on a short history."
        )
        return base
    used = model_name if model_name in {"random_forest", "gradient_boosting", "linear"} else "linear"
    notes = []
    if used != "linear" and samples < MIN_COMPLEX:
        used = "linear"
        notes.append(
            f"{model_name} needs at least {MIN_COMPLEX} feature rows. LinearRegression was used instead."
        )
    cut = int(samples * 0.8)
    train = frame.iloc[:cut]
    test = frame.iloc[cut:]
    if len(train) < 8 or len(test) < 3:
        base["message"] = "The chronological holdout is too small to evaluate a forecast. No prediction is marked reliable."
        base["model"] = used
        return base
    model = _model(used)
    model.fit(train[FEATURE_COLS], train["y"])
    predicted = model.predict(test[FEATURE_COLS])
    actual = test["y"].to_numpy()
    residuals = actual - predicted
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    r2 = None if float(np.var(actual)) < 1e-12 else float(1 - np.sum(residuals ** 2) / np.sum((actual - actual.mean()) ** 2))
    sigma = float(np.std(residuals))
    full = _model(used)
    full.fit(frame[FEATURE_COLS], frame["y"])
    history = list(series.astype(float).values)
    origin = series.index[0]
    cursor = series.index[-1]
    step = pd.Timedelta(hours=1) if freq == "1h" else pd.Timedelta(days=1)
    points = []
    for _ in range(steps):
        cursor = cursor + step
        elapsed = (cursor - origin).total_seconds() / 3600.0
        hour = cursor.hour + cursor.minute / 60.0
        features = [
            elapsed,
            float(np.sin(2 * np.pi * hour / 24.0)),
            float(np.cos(2 * np.pi * hour / 24.0)),
            history[-1],
            history[-2],
            history[-3],
            float(np.mean(history[-3:])),
        ]
        yhat = float(full.predict(np.array(features, dtype=float).reshape(1, -1))[0])
        history.append(yhat)
        points.append({
            "timestamp": cursor.isoformat(),
            "predicted": yhat,
            "lower": yhat - 1.96 * sigma,
            "upper": yhat + 1.96 * sigma,
        })
    reliable = samples >= MIN_COMPLEX and len(test) >= 5 and r2 is not None
    if not reliable:
        notes.append("Forecast is indicative only. Holdout evaluation does not support treating it as an operational setpoint.")
    consumption = None
    if by_key()[target]["cumulative"] and points:
        consumption = points[-1]["predicted"] - float(series.iloc[-1])
        notes.append("For a cumulative register, expected consumption is predicted end value minus the last actual register value. It is not a sum of register readings.")
    base.update({
        "model": used,
        "predictions": points,
        "metrics": {"mae": mae, "rmse": rmse, "r2": r2, "test_samples": int(len(test)), "train_samples": int(len(train))},
        "reliable": reliable,
        "message": " ".join(notes) or "Holdout metrics are from the last 20% of the chronological feature rows.",
        "expected_consumption": consumption,
        "actual_tail": [{"timestamp": ts.isoformat(), "actual": float(val)} for ts, val in series.iloc[-min(len(series), 48):].items()],
    })
    return base
