from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ETL_DEFAULTS, RAW_FILE_CANDIDATES, ProjectPaths


@dataclass
class Phase1Dataset:
    dim_item: pd.DataFrame
    demand_history: pd.DataFrame
    weekly_demand: pd.DataFrame
    inventory_snapshot: pd.DataFrame


def _find_raw_file(raw_dir: Path, candidates: list[str]) -> Path:
    for name in candidates:
        candidate = raw_dir / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"Missing raw file in {raw_dir}. Expected one of: {', '.join(candidates)}"
    )


def _read_raw_sources(paths: ProjectPaths) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sales_path = _find_raw_file(paths.raw_dir, RAW_FILE_CANDIDATES["sales"])
    calendar_path = _find_raw_file(paths.raw_dir, RAW_FILE_CANDIDATES["calendar"])
    prices_path = _find_raw_file(paths.raw_dir, RAW_FILE_CANDIDATES["prices"])

    sales = pd.read_csv(sales_path)
    calendar = pd.read_csv(calendar_path)
    prices = pd.read_csv(prices_path)

    sku_limit = ETL_DEFAULTS.get("sample_sku_limit")
    if sku_limit is not None and len(sales) > sku_limit:
        sales = (
            sales.sample(n=sku_limit, random_state=ETL_DEFAULTS["sample_random_seed"])
            .reset_index(drop=True)
        )
        sampled_keys = sales[["store_id", "item_id"]].drop_duplicates()
        prices = prices.merge(sampled_keys, on=["store_id", "item_id"], how="inner")

    return sales, calendar, prices


def _build_dim_item(sales: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    dim_item = (
        sales[
            ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]
        ]
        .drop_duplicates()
        .rename(columns={"id": "sku_store_id"})
        .copy()
    )

    price_rollup = (
        prices.groupby(["store_id", "item_id"], as_index=False)
        .agg(
            avg_sell_price=("sell_price", "mean"),
            latest_sell_price=("sell_price", "last"),
        )
    )

    dim_item = dim_item.merge(price_rollup, on=["store_id", "item_id"], how="left")
    dim_item["avg_sell_price"] = dim_item["avg_sell_price"].fillna(0.0)
    dim_item["latest_sell_price"] = dim_item["latest_sell_price"].fillna(dim_item["avg_sell_price"])
    return dim_item


def _build_demand_history(sales: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    day_columns = [col for col in sales.columns if col.startswith("d_")]
    melted = sales.melt(
        id_vars=["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"],
        value_vars=day_columns,
        var_name="d",
        value_name="units_sold",
    ).rename(columns={"id": "sku_store_id"})

    calendar_min = calendar[
        ["d", "date", "wm_yr_wk", "wday", "month", "year"]
    ].copy()
    calendar_min["date"] = pd.to_datetime(calendar_min["date"])

    demand_history = melted.merge(calendar_min, on="d", how="left", validate="many_to_one")
    demand_history["units_sold"] = demand_history["units_sold"].astype(float)
    demand_history["week_start_date"] = demand_history["date"] - pd.to_timedelta(
        demand_history["date"].dt.weekday, unit="D"
    )
    demand_history["week_end_date"] = demand_history["week_start_date"] + pd.Timedelta(days=6)
    return demand_history


def _build_weekly_demand(demand_history: pd.DataFrame) -> pd.DataFrame:
    weekly = (
        demand_history.groupby(
            [
                "sku_store_id",
                "item_id",
                "dept_id",
                "cat_id",
                "store_id",
                "state_id",
                "wm_yr_wk",
                "week_start_date",
                "week_end_date",
                "year",
                "month",
            ],
            as_index=False,
        )["units_sold"]
        .sum()
        .rename(columns={"units_sold": "weekly_units_sold"})
        .sort_values(["sku_store_id", "week_start_date"])
    )
    return weekly


def _stable_ratio(value: str) -> float:
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def _simulate_inventory_snapshot(weekly_demand: pd.DataFrame, dim_item: pd.DataFrame) -> pd.DataFrame:
    recent = (
        weekly_demand.sort_values(["sku_store_id", "week_start_date"])
        .groupby("sku_store_id", as_index=False)
        .tail(13)
    )

    weekly_stats = (
        recent.groupby("sku_store_id", as_index=False)
        .agg(
            avg_weekly_demand=("weekly_units_sold", "mean"),
            last_4w_demand=("weekly_units_sold", lambda s: s.tail(4).sum()),
            last_8w_demand=("weekly_units_sold", lambda s: s.tail(8).sum()),
            last_13w_demand=("weekly_units_sold", "sum"),
            demand_std_13w=("weekly_units_sold", "std"),
            latest_week_end_date=("week_end_date", "max"),
        )
    )

    weekly_stats["demand_std_13w"] = weekly_stats["demand_std_13w"].fillna(0.0)
    weekly_stats["hash_ratio"] = weekly_stats["sku_store_id"].map(_stable_ratio)
    weekly_stats["inventory_profile"] = np.select(
        [
            weekly_stats["hash_ratio"] < 0.2,
            weekly_stats["hash_ratio"] < 0.5,
            weekly_stats["hash_ratio"] < 0.85,
        ],
        ["critical", "warning", "healthy"],
        default="excess",
    )
    profile_weeks = {
        "critical": 0.8,
        "warning": 2.2,
        "healthy": 5.0,
        "excess": 10.0,
    }
    weekly_stats["simulated_cover_weeks"] = weekly_stats["inventory_profile"].map(profile_weeks)
    weekly_stats["avg_weekly_demand"] = weekly_stats["avg_weekly_demand"].fillna(0.0)
    weekly_stats["simulated_on_hand_units"] = np.where(
        weekly_stats["avg_weekly_demand"] <= 0,
        0,
        np.ceil(
            weekly_stats["avg_weekly_demand"] * weekly_stats["simulated_cover_weeks"]
            + weekly_stats["demand_std_13w"] * 0.5
        ),
    )
    weekly_stats["simulated_inbound_units"] = np.where(
        weekly_stats["inventory_profile"].isin(["critical", "warning"]),
        np.ceil(weekly_stats["avg_weekly_demand"] * 1.5),
        0,
    )
    weekly_stats["snapshot_date"] = weekly_stats["latest_week_end_date"]

    inventory_snapshot = weekly_stats.merge(
        dim_item[
            [
                "sku_store_id",
                "item_id",
                "dept_id",
                "cat_id",
                "store_id",
                "state_id",
                "avg_sell_price",
                "latest_sell_price",
            ]
        ],
        on="sku_store_id",
        how="left",
        validate="one_to_one",
    )
    return inventory_snapshot


def build_phase1_dataset(project_root: Path) -> Phase1Dataset:
    paths = ProjectPaths.from_root(project_root)
    sales, calendar, prices = _read_raw_sources(paths)
    dim_item = _build_dim_item(sales, prices)
    demand_history = _build_demand_history(sales, calendar)
    weekly_demand = _build_weekly_demand(demand_history)
    inventory_snapshot = _simulate_inventory_snapshot(weekly_demand, dim_item)
    return Phase1Dataset(
        dim_item=dim_item,
        demand_history=demand_history,
        weekly_demand=weekly_demand,
        inventory_snapshot=inventory_snapshot,
    )
