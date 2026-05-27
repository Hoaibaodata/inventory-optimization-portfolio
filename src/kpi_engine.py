from __future__ import annotations

import numpy as np
import pandas as pd

from .config import SIMULATION_DEFAULTS


def compute_stock_risk(weekly_demand: pd.DataFrame, inventory_snapshot: pd.DataFrame) -> pd.DataFrame:
    rolling = (
        weekly_demand.sort_values(["sku_store_id", "week_start_date"])
        .groupby("sku_store_id", as_index=False)
        .tail(13)
        .groupby("sku_store_id", as_index=False)
        .agg(
            avg_weekly_demand=("weekly_units_sold", "mean"),
            avg_daily_demand=("weekly_units_sold", lambda s: s.mean() / 7.0),
            rolling_4w_demand=("weekly_units_sold", lambda s: s.tail(4).sum()),
            rolling_8w_demand=("weekly_units_sold", lambda s: s.tail(8).sum()),
            rolling_13w_demand=("weekly_units_sold", "sum"),
            latest_week_end_date=("week_end_date", "max"),
        )
    )

    stock_risk = inventory_snapshot.merge(
        rolling,
        on="sku_store_id",
        how="left",
        suffixes=("", "_recalc"),
        validate="one_to_one",
    )
    stock_risk["avg_weekly_demand"] = stock_risk["avg_weekly_demand_recalc"].fillna(
        stock_risk["avg_weekly_demand"]
    )
    stock_risk["avg_daily_demand"] = stock_risk["avg_daily_demand"].fillna(0.0)
    stock_risk["available_units"] = (
        stock_risk["simulated_on_hand_units"].fillna(0.0)
        + stock_risk["simulated_inbound_units"].fillna(0.0)
    )

    stock_risk["weeks_of_cover"] = np.where(
        stock_risk["avg_weekly_demand"] > 0,
        stock_risk["available_units"] / stock_risk["avg_weekly_demand"],
        np.nan,
    )
    stock_risk["days_of_cover"] = stock_risk["weeks_of_cover"] * 7
    cover_days = np.where(
        stock_risk["avg_daily_demand"] > 0,
        stock_risk["available_units"] / stock_risk["avg_daily_demand"],
        np.nan,
    )
    stock_risk["estimated_stockout_date"] = stock_risk["snapshot_date"] + pd.to_timedelta(
        cover_days,
        unit="D",
        errors="coerce",
    )
    stock_risk["demand_status"] = np.select(
        [
            stock_risk["avg_weekly_demand"] <= 0,
            stock_risk["avg_weekly_demand"] <= SIMULATION_DEFAULTS["low_demand_weekly_units"],
        ],
        ["No Demand", "Low Demand"],
        default="Active Demand",
    )

    critical = SIMULATION_DEFAULTS["critical_cover_weeks"]
    warning = SIMULATION_DEFAULTS["warning_cover_weeks"]
    excess = SIMULATION_DEFAULTS["excess_cover_weeks"]

    stock_risk["risk_band"] = np.select(
        [
            stock_risk["demand_status"].eq("No Demand") & stock_risk["available_units"].gt(0),
            stock_risk["available_units"].le(0) & stock_risk["avg_weekly_demand"].gt(0),
            stock_risk["weeks_of_cover"].fillna(-1).le(critical),
            stock_risk["weeks_of_cover"].fillna(-1).le(warning),
            stock_risk["weeks_of_cover"].fillna(-1).ge(excess),
        ],
        ["Excess", "Critical", "Critical", "Warning", "Excess"],
        default="Healthy",
    )

    stock_risk["planner_signal"] = np.select(
        [
            stock_risk["risk_band"].eq("Critical"),
            stock_risk["risk_band"].eq("Warning"),
            stock_risk["risk_band"].eq("Excess") & stock_risk["demand_status"].ne("No Demand"),
            stock_risk["demand_status"].eq("No Demand") & stock_risk["available_units"].gt(0),
        ],
        [
            "Expedite replenishment or rebalance supply",
            "Review next PO timing within 1-2 planning cycles",
            "Slow replenishment and review inventory policy",
            "Investigate dormant inventory and liquidation options",
        ],
        default="Monitor and keep current replenishment cadence",
    )

    stock_risk["inventory_value_estimate"] = (
        stock_risk["available_units"] * stock_risk["latest_sell_price"].fillna(0.0)
    )
    stock_risk["stockout_week_label"] = stock_risk["estimated_stockout_date"].dt.strftime("%Y-W%U")

    drop_cols = [col for col in stock_risk.columns if col.endswith("_recalc")]
    stock_risk = stock_risk.drop(columns=drop_cols)
    return stock_risk


def build_planner_action_list(stock_risk: pd.DataFrame) -> pd.DataFrame:
    rank_order = {"Critical": 0, "Warning": 1, "Healthy": 2, "Excess": 3}
    planner = stock_risk.copy()
    planner["risk_rank"] = planner["risk_band"].map(rank_order).fillna(99)
    planner = planner.sort_values(
        ["risk_rank", "days_of_cover", "inventory_value_estimate"],
        ascending=[True, True, False],
        na_position="last",
    )

    planner = planner[
        [
            "sku_store_id",
            "item_id",
            "store_id",
            "state_id",
            "cat_id",
            "dept_id",
            "risk_band",
            "demand_status",
            "avg_weekly_demand",
            "available_units",
            "weeks_of_cover",
            "estimated_stockout_date",
            "planner_signal",
            "inventory_value_estimate",
        ]
    ].head(SIMULATION_DEFAULTS["planner_action_limit"])
    return planner.reset_index(drop=True)
