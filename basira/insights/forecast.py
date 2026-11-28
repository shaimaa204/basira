"""Forecast monthly revenue or orders, choosing the model by rolling backtest.

Candidates: naive (same as last month), 3-month moving average, simple exponential
smoothing, and Holt's damped trend. Each is tested from several past origins: train on
the months before the origin, predict the next months, measure the error (MAPE). The
candidate with the lowest average error makes the forecast, and the report states its
error next to the naive baseline.

With only ~20 complete months there is not enough history to learn yearly seasonality
(e.g. the November peak), so no candidate models it; the report says so.
"""
from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd

from basira.insights.common import complete_months, fmt

BACKTEST_MONTHS = 3     # forecast length tested at each origin
BACKTEST_ORIGINS = 4    # number of rolling origins
GRID = np.round(np.arange(0.1, 1.0, 0.1), 2)
PHI_GRID = (0.8, 0.9, 0.98)


@dataclass
class ForecastResult:
    metric: str
    facts: list[str]
    table: pd.DataFrame
    mape_model: float
    mape_naive: float
    model: str = ""


def _holt_damped(y: np.ndarray, alpha: float, beta: float, phi: float):
    level, trend = y[0], y[1] - y[0]
    fitted = [y[0]]
    for t in range(1, len(y)):
        pred = level + phi * trend
        fitted.append(pred)
        new_level = alpha * y[t] + (1 - alpha) * pred
        trend = beta * (new_level - level) + (1 - beta) * phi * trend
        level = new_level
    return level, trend, np.array(fitted)


def fit(y: np.ndarray) -> dict:
    best = None
    for a, b, phi in product(GRID, GRID, PHI_GRID):
        _, _, fitted = _holt_damped(y, a, b, phi)
        sse = float(np.sum((y[2:] - fitted[2:]) ** 2))
        if best is None or sse < best["sse"]:
            best = {"alpha": a, "beta": b, "phi": phi, "sse": sse}
    level, trend, fitted = _holt_damped(y, best["alpha"], best["beta"], best["phi"])
    best.update(level=level, trend=trend, resid_std=float(np.std(y[2:] - fitted[2:], ddof=1)))
    return best


def predict(model: dict, h: int) -> np.ndarray:
    phi = model["phi"]
    damp = np.cumsum([phi ** k for k in range(1, h + 1)])
    return model["level"] + damp * model["trend"]


def mape(actual: np.ndarray, pred: np.ndarray) -> float:
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)


def _ses(y: np.ndarray) -> dict:
    """Simple exponential smoothing = damped Holt with no trend."""
    best = None
    for a in GRID:
        level, _, fitted = _holt_damped_level_only(y, a)
        sse = float(np.sum((y[1:] - fitted[1:]) ** 2))
        if best is None or sse < best[0]:
            best = (sse, level, float(np.std(y[1:] - fitted[1:], ddof=1)))
    return {"level": best[1], "trend": 0.0, "phi": 0.0, "resid_std": best[2]}


def _holt_damped_level_only(y: np.ndarray, alpha: float):
    level, fitted = y[0], [y[0]]
    for t in range(1, len(y)):
        fitted.append(level)
        level = alpha * y[t] + (1 - alpha) * level
    return level, 0.0, np.array(fitted)


def _naive(y: np.ndarray) -> dict:
    diffs = np.diff(y)
    return {"level": y[-1], "trend": 0.0, "phi": 0.0, "resid_std": float(np.std(diffs, ddof=1))}


def _moving_avg(y: np.ndarray) -> dict:
    fitted = np.convolve(y, np.ones(3) / 3, mode="valid")[:-1]
    return {"level": float(y[-3:].mean()), "trend": 0.0, "phi": 0.0,
            "resid_std": float(np.std(y[3:] - fitted, ddof=1))}


CANDIDATES = {
    "naive (same as last month)": _naive,
    "3-month moving average": _moving_avg,
    "simple exponential smoothing": _ses,
    "damped trend (Holt)": fit,
}


def rolling_backtest(y: np.ndarray, make) -> float:
    errors = []
    n = len(y)
    for origin in range(n - BACKTEST_MONTHS - BACKTEST_ORIGINS + 1, n - BACKTEST_MONTHS + 1):
        train, test = y[:origin], y[origin: origin + BACKTEST_MONTHS]
        errors.append(mape(test, predict(make(train), len(test))))
    return float(np.mean(errors))


def forecast(metric: str = "revenue", horizon: int = 3) -> ForecastResult:
    metric = metric if metric in ("revenue", "orders") else "revenue"
    horizon = int(min(max(horizon, 1), 6))
    m = complete_months()
    y = m[metric].to_numpy(dtype=float)
    months = m["month"]

    scores = {name: rolling_backtest(y, make) for name, make in CANDIDATES.items()}
    chosen = min(scores, key=scores.get)
    mape_model, mape_naive = scores[chosen], scores["naive (same as last month)"]
    model = CANDIDATES[chosen](y)
    pred = predict(model, horizon)
    # Approximate 95% interval, widening with the horizon
    spread = 1.96 * model["resid_std"] * np.sqrt(np.arange(1, horizon + 1))
    future = pd.date_range(months.iloc[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    table = pd.DataFrame({
        "month": future.strftime("%Y-%m"),
        "forecast": np.round(pred, 2),
        "low_95": np.round(np.maximum(pred - spread, 0), 2),
        "high_95": np.round(pred + spread, 2),
    })

    unit = " BRL" if metric == "revenue" else " orders"
    d = 2 if metric == "revenue" else 0
    last = months.iloc[-1].strftime("%Y-%m")
    facts = [
        f"history used: {len(y)} complete months, {months.iloc[0]:%Y-%m} to {last}; last actual {metric}: {fmt(y[-1], d)}{unit}",
    ]
    for r in table.itertuples():
        facts.append(
            f"forecast {r.month}: {fmt(r.forecast, d)}{unit} (approximate 95% range {fmt(r.low_95, d)} to {fmt(r.high_95, d)})"
        )
    ranking = "; ".join(f"{k} {v:.1f}%" for k, v in sorted(scores.items(), key=lambda kv: kv[1]))
    facts += [
        f"model chosen by rolling backtest ({BACKTEST_ORIGINS} origins, {BACKTEST_MONTHS}-month forecasts): "
        f"{chosen}, average error (MAPE) {mape_model:.1f}%",
        f"backtest error of every candidate: {ranking}",
        "limitations: too little history to model yearly seasonality (e.g. the November peak), "
        "so seasonal months may be under- or over-predicted",
    ]
    return ForecastResult(metric, facts, table, mape_model, mape_naive, chosen)
