"""
Phase 4 — ML Forecast Benchmark Engine

Compares 5 forecasting methods on M5 weekly demand:
    1. Naive (lag-1)                — baseline
    2. Moving Average (4-week)      — simple statistical
    3. Holt-Winters Exp. Smoothing  — classical with seasonality
    4. Prophet (Facebook/Meta)      — additive model with changepoints
    5. XGBoost regression           — ML with lag features

Output: exports/forecast_benchmark.csv (per-SKU per-method MAE/RMSE/MAPE/time)
        exports/forecast_benchmark_summary.csv (aggregated by method)
"""
from __future__ import annotations

import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

from .config import ProjectPaths

warnings.filterwarnings("ignore")


FORECAST_HORIZON_WEEKS = 8
TEST_WINDOW_WEEKS = 12
MIN_HISTORY_WEEKS = 52
DEFAULT_SAMPLE_SIZE = 30
RANDOM_SEED = 42


@dataclass
class ForecastResult:
    sku_store_id: str
    method: str
    mae: float
    rmse: float
    mape: float
    training_seconds: float


# ---------- Metrics ----------

def metric_mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(mean_absolute_error(actual, predicted))


def metric_rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(mean_squared_error(actual, predicted)))


def metric_mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    mask = actual != 0
    if mask.sum() == 0:
        return float("nan")
    return float(np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])) * 100)


# ---------- Forecasting methods ----------

def forecast_naive(train: pd.Series, horizon: int) -> list[float]:
    """Last observed value repeated forward."""
    last_value = float(train.iloc[-1])
    return [last_value] * horizon


def forecast_moving_average(train: pd.Series, horizon: int, window: int = 4) -> list[float]:
    """Average of last `window` observations."""
    avg = float(train.iloc[-window:].mean())
    return [avg] * horizon


def forecast_holt_winters(train: pd.Series, horizon: int) -> list[float]:
    """Exponential smoothing with additive trend; seasonality if enough history."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    series = train.astype(float).values
    seasonal_periods = 52
    use_seasonality = len(series) >= 2 * seasonal_periods

    try:
        if use_seasonality:
            model = ExponentialSmoothing(
                series,
                trend="add",
                seasonal="add",
                seasonal_periods=seasonal_periods,
                initialization_method="estimated",
            )
        else:
            model = ExponentialSmoothing(
                series,
                trend="add",
                seasonal=None,
                initialization_method="estimated",
            )
        fit = model.fit(optimized=True)
        forecast = fit.forecast(horizon)
        return [float(x) for x in forecast]
    except Exception:
        return forecast_naive(train, horizon)


def forecast_prophet(train: pd.Series, train_dates: pd.Series, horizon: int) -> list[float] | None:
    """Facebook Prophet with yearly seasonality only (weekly data)."""
    try:
        from prophet import Prophet
    except ImportError:
        return None

    import logging
    logging.getLogger("prophet").setLevel(logging.WARNING)
    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)

    df = pd.DataFrame({"ds": pd.to_datetime(train_dates), "y": train.astype(float).values})
    try:
        model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=False,
            daily_seasonality=False,
            changepoint_prior_scale=0.05,
        )
        model.fit(df)
        future = model.make_future_dataframe(periods=horizon, freq="W-MON")
        forecast = model.predict(future)
        return forecast["yhat"].tail(horizon).tolist()
    except Exception:
        return None


def forecast_xgboost(train: pd.Series, horizon: int, lags: tuple[int, ...] = (1, 2, 4, 8, 13)) -> list[float] | None:
    """XGBoost regression with lag features, iterative forecasting."""
    try:
        from xgboost import XGBRegressor
    except ImportError:
        return None

    series = train.astype(float).values
    max_lag = max(lags)
    if len(series) <= max_lag + 1:
        return None

    X_train, y_train = [], []
    for i in range(max_lag, len(series)):
        X_train.append([series[i - lag] for lag in lags])
        y_train.append(series[i])
    X_train = np.array(X_train)
    y_train = np.array(y_train)

    try:
        model = XGBRegressor(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.1,
            verbosity=0,
            random_state=RANDOM_SEED,
        )
        model.fit(X_train, y_train)
    except Exception:
        return None

    history = list(series[-max_lag:])
    forecasts = []
    for _ in range(horizon):
        features = np.array([[history[-lag] for lag in lags]])
        pred = float(model.predict(features)[0])
        forecasts.append(pred)
        history.append(pred)
    return forecasts


# ---------- Benchmark runner ----------

METHODS: dict[str, Callable] = {
    "naive": lambda train, dates, h: forecast_naive(train, h),
    "moving_avg": lambda train, dates, h: forecast_moving_average(train, h),
    "holt_winters": lambda train, dates, h: forecast_holt_winters(train, h),
    "prophet": lambda train, dates, h: forecast_prophet(train, dates, h),
    "xgboost": lambda train, dates, h: forecast_xgboost(train, h),
}


def benchmark_single_sku(
    sku_id: str,
    weekly_df: pd.DataFrame,
    test_weeks: int = TEST_WINDOW_WEEKS,
) -> list[ForecastResult]:
    sku_data = (
        weekly_df[weekly_df["sku_store_id"] == sku_id]
        .sort_values("week_start_date")
        .reset_index(drop=True)
    )
    if len(sku_data) < MIN_HISTORY_WEEKS + test_weeks:
        return []

    train_series = sku_data["weekly_units_sold"].iloc[:-test_weeks]
    train_dates = sku_data["week_start_date"].iloc[:-test_weeks]
    test_values = sku_data["weekly_units_sold"].iloc[-test_weeks:].values

    results: list[ForecastResult] = []
    for name, method_fn in METHODS.items():
        start = time.perf_counter()
        try:
            forecast = method_fn(train_series, train_dates, test_weeks)
            elapsed = time.perf_counter() - start
            if forecast is None:
                continue
            forecast_arr = np.asarray(forecast, dtype=float)
            results.append(
                ForecastResult(
                    sku_store_id=sku_id,
                    method=name,
                    mae=metric_mae(test_values, forecast_arr),
                    rmse=metric_rmse(test_values, forecast_arr),
                    mape=metric_mape(test_values, forecast_arr),
                    training_seconds=elapsed,
                )
            )
        except Exception as exc:
            print(f"[WARN] {name} failed on {sku_id}: {exc}")
    return results


def stratified_sample_skus(
    weekly_df: pd.DataFrame,
    n_total: int,
    seed: int = RANDOM_SEED,
) -> list[str]:
    """Stratified sample by cat_id so benchmark covers each category."""
    skus_per_cat = max(1, n_total // weekly_df["cat_id"].nunique())
    sampled = (
        weekly_df.drop_duplicates(["sku_store_id", "cat_id"])
        .groupby("cat_id", group_keys=False)
        .apply(lambda g: g.sample(min(skus_per_cat, len(g)), random_state=seed))
    )
    return sampled["sku_store_id"].tolist()


def run_benchmark(project_root: Path, n_sample: int = DEFAULT_SAMPLE_SIZE) -> pd.DataFrame:
    paths = ProjectPaths.from_root(project_root)
    weekly_path = paths.processed_dir / "weekly_demand.csv"

    print(f"Loading weekly demand from {weekly_path.name}...")
    weekly = pd.read_csv(weekly_path)
    weekly["week_start_date"] = pd.to_datetime(weekly["week_start_date"])

    sample_skus = stratified_sample_skus(weekly, n_sample)
    print(f"Benchmarking {len(sample_skus)} SKU x {len(METHODS)} methods...")
    print(f"  Train: full history minus last {TEST_WINDOW_WEEKS} weeks")
    print(f"  Test:  last {TEST_WINDOW_WEEKS} weeks (out-of-sample)")

    all_results: list[ForecastResult] = []
    for i, sku in enumerate(sample_skus, start=1):
        if i % 5 == 0 or i == len(sample_skus):
            print(f"  [{i}/{len(sample_skus)}] {sku}")
        all_results.extend(benchmark_single_sku(sku, weekly))

    if not all_results:
        print("[ERROR] No results — check history requirements.")
        return pd.DataFrame()

    df = pd.DataFrame([r.__dict__ for r in all_results])
    output_path = paths.export_dir / "forecast_benchmark.csv"
    df.to_csv(output_path, index=False)
    print(f"\nDetailed results: {output_path}")

    summary = (
        df.groupby("method")
        .agg(
            avg_mae=("mae", "mean"),
            median_mae=("mae", "median"),
            avg_rmse=("rmse", "mean"),
            avg_mape=("mape", "mean"),
            avg_train_seconds=("training_seconds", "mean"),
            n_skus=("sku_store_id", "count"),
        )
        .round(3)
        .sort_values("avg_mae")
    )
    summary_path = paths.export_dir / "forecast_benchmark_summary.csv"
    summary.to_csv(summary_path)
    print(f"Summary table: {summary_path}\n")
    print("=" * 70)
    print("METHOD BENCHMARK SUMMARY (lower MAE = better)")
    print("=" * 70)
    print(summary)
    print("=" * 70)
    return df
