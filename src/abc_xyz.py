"""
Phase 2 — ABC-XYZ Classification

ABC: value-based segmentation (Pareto). Sort SKU by revenue, cumulative %.
    A = top 80% revenue, B = next 15%, C = bottom 5%.
XYZ: variability-based segmentation. Coefficient of Variation (CV = std/mean).
    X = CV < 0.5 (stable), Y = 0.5-1.0 (medium), Z = >= 1.0 (erratic).
Output: 9-cell matrix (AX, AY, AZ, BX, ...) → each cell maps to a planning strategy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


ABC_THRESHOLDS = {"A_upper": 0.80, "B_upper": 0.95}
XYZ_THRESHOLDS = {"X_upper": 0.5, "Y_upper": 1.0}

LOOKBACK_WEEKS_VARIABILITY = 26


# Strategy matrix — short label per cell, used in dashboard
ABC_XYZ_STRATEGY = {
    "AX": "Tight safety stock, daily review, JIT — high revenue + predictable",
    "AY": "Larger buffer, weekly review — high revenue + moderate variability",
    "AZ": "Forecast intensive, multi-supplier, hedge — high revenue + erratic",
    "BX": "Standard reorder point, biweekly review",
    "BY": "Standard reorder + moderate buffer",
    "BZ": "Pool inventory across stores; forecast often",
    "CX": "Auto-replenish, minimal review effort",
    "CY": "Monthly review, accept higher stockout cost",
    "CZ": "Make-to-order or discontinue evaluation",
}


def compute_abc_xyz(
    weekly_demand: pd.DataFrame,
    dim_item: pd.DataFrame,
    lookback_weeks: int = LOOKBACK_WEEKS_VARIABILITY,
) -> pd.DataFrame:
    """
    Build ABC-XYZ classification per sku_store_id.

    Returns DataFrame with columns:
        sku_store_id, revenue_recent, cum_revenue_pct, abc_class,
        cv, xyz_class, abc_xyz, strategy
    """
    sku_stats = (
        weekly_demand.sort_values(["sku_store_id", "week_start_date"])
        .groupby("sku_store_id", as_index=False)
        .agg(
            avg_weekly_demand=("weekly_units_sold", "mean"),
            std_weekly_demand=("weekly_units_sold", "std"),
            recent_units_sold=(
                "weekly_units_sold",
                lambda s: s.tail(lookback_weeks).sum(),
            ),
            recent_avg=(
                "weekly_units_sold",
                lambda s: s.tail(lookback_weeks).mean(),
            ),
            recent_std=(
                "weekly_units_sold",
                lambda s: s.tail(lookback_weeks).std(),
            ),
        )
    )
    sku_stats["std_weekly_demand"] = sku_stats["std_weekly_demand"].fillna(0.0)
    sku_stats["recent_std"] = sku_stats["recent_std"].fillna(0.0)

    price_lookup = dim_item[["sku_store_id", "latest_sell_price", "avg_sell_price"]]
    sku_stats = sku_stats.merge(price_lookup, on="sku_store_id", how="left")
    sku_stats["latest_sell_price"] = sku_stats["latest_sell_price"].fillna(0.0)

    sku_stats["revenue_recent"] = (
        sku_stats["recent_units_sold"] * sku_stats["latest_sell_price"]
    )

    # ABC — sort by revenue desc, cumulative %
    sku_stats = sku_stats.sort_values("revenue_recent", ascending=False).reset_index(
        drop=True
    )
    total_revenue = sku_stats["revenue_recent"].sum()
    if total_revenue > 0:
        sku_stats["cum_revenue_pct"] = (
            sku_stats["revenue_recent"].cumsum() / total_revenue
        )
    else:
        sku_stats["cum_revenue_pct"] = 0.0

    sku_stats["abc_class"] = np.select(
        [
            sku_stats["cum_revenue_pct"] <= ABC_THRESHOLDS["A_upper"],
            sku_stats["cum_revenue_pct"] <= ABC_THRESHOLDS["B_upper"],
        ],
        ["A", "B"],
        default="C",
    )

    # XYZ — coefficient of variation on recent window
    sku_stats["cv"] = np.where(
        sku_stats["recent_avg"] > 0,
        sku_stats["recent_std"] / sku_stats["recent_avg"],
        np.inf,
    )

    sku_stats["xyz_class"] = np.select(
        [
            sku_stats["cv"] < XYZ_THRESHOLDS["X_upper"],
            sku_stats["cv"] < XYZ_THRESHOLDS["Y_upper"],
        ],
        ["X", "Y"],
        default="Z",
    )

    sku_stats["abc_xyz"] = sku_stats["abc_class"] + sku_stats["xyz_class"]
    sku_stats["strategy"] = sku_stats["abc_xyz"].map(ABC_XYZ_STRATEGY)

    return sku_stats[
        [
            "sku_store_id",
            "revenue_recent",
            "cum_revenue_pct",
            "abc_class",
            "avg_weekly_demand",
            "cv",
            "xyz_class",
            "abc_xyz",
            "strategy",
        ]
    ]


def build_abc_xyz_summary(classification: pd.DataFrame) -> pd.DataFrame:
    """9-cell matrix summary: count SKU + total revenue per cell."""
    summary = (
        classification.groupby("abc_xyz", as_index=False)
        .agg(
            sku_count=("sku_store_id", "count"),
            total_revenue=("revenue_recent", "sum"),
            avg_cv=("cv", "mean"),
        )
        .sort_values("abc_xyz")
    )
    summary["pct_of_skus"] = summary["sku_count"] / summary["sku_count"].sum()
    summary["pct_of_revenue"] = summary["total_revenue"] / summary["total_revenue"].sum()
    summary["strategy"] = summary["abc_xyz"].map(ABC_XYZ_STRATEGY)
    return summary
