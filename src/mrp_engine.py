"""
Phase 5 — MRP Engine

Time-phased Material Requirements Planning with:
    - 4 safety-stock planning models (lot-for-lot coverage, classical Z with 3 variance modes)
    - Running gap calculation (industry-standard: gap[t] = gap[t-1] + arrivals - demand)
    - Supply Reply suggestion engine with MOQ/MPQ/MOV constraint chain
    - Time-phased availability with pending IQC ETA (NOT naive sum)

Design references:
    - docs/MRP-INSIGHTS-FROM-INDUSTRY.md — field knowledge from manufacturing plant
    - Coverage policy (WOS-based) is default; classical Z is opt-in per SKU
    - Multi-vendor + multi-factory transit time supported via policy.source_factory_id

Output schema:
    sku_id × week → {firm, forecast, pending_arr, supply_reply, gap, wos, signal}
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from scipy.stats import norm

PlanningModel = Literal[
    "lot_for_lot",
    "classical_z_fixed_lt",
    "classical_z_demand_var",
    "classical_z_full_var",
]


# ============================================================
# Constants — defaults aligned with Milwaukee plant practice
# ============================================================
DEFAULT_PLANNING_HORIZON_WEEKS = 26
DEFAULT_TARGET_WOS = 2.0  # 2 weeks coverage (import default)
DEFAULT_SERVICE_LEVEL = 0.95  # Z ≈ 1.65
DEFAULT_FORECAST_FIRMNESS_RATIO = 0.4  # 40% of demand is "firm", rest is forecast


# ============================================================
# Safety Stock — 4 planning models
# ============================================================
def safety_stock_lot_for_lot(target_wos: float, avg_weekly_demand: float) -> float:
    """Coverage-based SS. Industry-standard for non-tech ops teams.

    Why: Planner non-tech hiểu "target 2 tuần" dễ hơn "Z = 1.65". MNC tier-2 + below dùng đa số.
    """
    return target_wos * avg_weekly_demand


def safety_stock_classical_z_fixed_lt(
    service_level: float,
    sigma_demand_weekly: float,
    lead_time_weeks: float,
) -> float:
    """Classical SS assuming lead time is constant.

    SS = Z × σ_demand × √LT (Central Limit Theorem for sum over LT periods).
    Why √LT not LT: std dev of sum of N i.i.d. demand = √N × σ.
    """
    z = norm.ppf(service_level)
    return z * sigma_demand_weekly * math.sqrt(max(lead_time_weeks, 0.0))


def safety_stock_classical_z_demand_var(
    service_level: float,
    sigma_demand_weekly: float,
    lead_time_weeks: float,
) -> float:
    """Alias for fixed_lt — demand variability only (LT assumed constant)."""
    return safety_stock_classical_z_fixed_lt(service_level, sigma_demand_weekly, lead_time_weeks)


def safety_stock_classical_z_full_var(
    service_level: float,
    sigma_demand_weekly: float,
    lead_time_weeks: float,
    avg_demand_weekly: float,
    sigma_lead_time_weeks: float,
) -> float:
    """Full variability — both demand and lead time fluctuate.

    SS = Z × √(LT × σ_d² + μ_d² × σ_LT²)
    Why: This captures BOTH demand spikes AND supplier slip. MNC tier-1 standard.
    """
    z = norm.ppf(service_level)
    variance_term = (
        lead_time_weeks * (sigma_demand_weekly**2)
        + (avg_demand_weekly**2) * (sigma_lead_time_weeks**2)
    )
    return z * math.sqrt(max(variance_term, 0.0))


def compute_safety_stock(
    planning_model: PlanningModel,
    avg_weekly_demand: float,
    sigma_demand_weekly: float,
    lead_time_weeks: float,
    sigma_lead_time_weeks: float = 0.0,
    target_wos: float = DEFAULT_TARGET_WOS,
    service_level: float = DEFAULT_SERVICE_LEVEL,
) -> float:
    """Dispatch to correct SS formula based on planning model.

    Strategy pattern — each SKU's policy.planning_model decides formula.
    """
    if planning_model == "lot_for_lot":
        return safety_stock_lot_for_lot(target_wos, avg_weekly_demand)
    if planning_model == "classical_z_fixed_lt":
        return safety_stock_classical_z_fixed_lt(service_level, sigma_demand_weekly, lead_time_weeks)
    if planning_model == "classical_z_demand_var":
        return safety_stock_classical_z_demand_var(service_level, sigma_demand_weekly, lead_time_weeks)
    if planning_model == "classical_z_full_var":
        return safety_stock_classical_z_full_var(
            service_level,
            sigma_demand_weekly,
            lead_time_weeks,
            avg_weekly_demand,
            sigma_lead_time_weeks,
        )
    raise ValueError(f"Unknown planning_model: {planning_model}")


# ============================================================
# MOQ / MPQ / MOV constraint chain
# ============================================================
@dataclass
class ConstraintResult:
    final_qty: float
    order_value: float
    warnings: list[str] = field(default_factory=list)


def apply_order_constraints(
    qty_needed: float,
    moq: float,
    mpq: float,
    mov: float,
    unit_price: float,
) -> ConstraintResult:
    """Apply MOQ → MPQ rounding → MOV check, in that order.

    Why order matters:
    1. MOQ first — vendor refuses below MOQ, no point computing MPQ
    2. MPQ rounding — actual ship must be pack multiples
    3. MOV last — value depends on final qty; warn if below (suggest bundling)
    """
    warnings: list[str] = []

    if qty_needed <= 0:
        return ConstraintResult(final_qty=0.0, order_value=0.0)

    qty = max(qty_needed, moq) if moq > 0 else qty_needed

    if mpq > 0:
        qty = math.ceil(qty / mpq) * mpq

    order_value = qty * unit_price
    if mov > 0 and order_value < mov:
        warnings.append(
            f"MOV violation: order value ${order_value:.0f} < MOV ${mov:.0f}. "
            "Consider bundling with other SKU from same vendor."
        )

    return ConstraintResult(final_qty=float(qty), order_value=float(order_value), warnings=warnings)


# ============================================================
# Time-phased grid builder
# ============================================================
@dataclass
class MRPInput:
    sku_id: str
    weeks: list[int]  # 1..N
    demand_firm: list[float]
    demand_forecast: list[float]
    pending_arrivals: list[float]  # pending IQC convert to stock per week
    on_hand_qty: float  # immediately available
    avg_weekly_demand: float  # from history
    sigma_demand_weekly: float
    lead_time_weeks: float
    sigma_lead_time_weeks: float
    planning_model: PlanningModel
    target_wos: float
    service_level: float
    moq: float
    mpq: float
    mov: float
    unit_price: float


@dataclass
class MRPOutput:
    sku_id: str
    week: int
    firm: float
    forecast: float
    pending_arr: float
    supply_reply: float
    gap_before_reply: float
    gap_after_reply: float
    wos: float
    safety_stock_target: float
    signal: str  # "OK" | "DEFICIT" | "EXPEDITE" | "MOV_VIOLATION"
    notes: str


def run_mrp_for_sku(input: MRPInput) -> tuple[list[MRPOutput], list[str]]:
    """Run MRP for one SKU over the planning horizon.

    Algorithm — 2-pass:
        Pass 1: Compute gap assuming NO orders → identify deficit weeks
        Pass 2: Assign supply_reply at (deficit_week - lead_time_weeks)
                Re-compute running gap with orders

    Why 2-pass: order timing depends on LT. Ordering at deficit_week is too late
    (vendor needs LT weeks to deliver). Backshift by LT.
    """
    n_weeks = len(input.weeks)
    safety_stock = compute_safety_stock(
        planning_model=input.planning_model,
        avg_weekly_demand=input.avg_weekly_demand,
        sigma_demand_weekly=input.sigma_demand_weekly,
        lead_time_weeks=input.lead_time_weeks,
        sigma_lead_time_weeks=input.sigma_lead_time_weeks,
        target_wos=input.target_wos,
        service_level=input.service_level,
    )

    lt_weeks_int = max(int(round(input.lead_time_weeks)), 1)

    # --- Pass 1: gap without orders ---
    gap_no_reply = np.zeros(n_weeks)
    running = input.on_hand_qty
    for i in range(n_weeks):
        running = running + input.pending_arrivals[i] - input.demand_firm[i] - input.demand_forecast[i]
        gap_no_reply[i] = running

    # --- Pass 2: identify deficit weeks, plan orders backshift by LT ---
    supply_reply = np.zeros(n_weeks)
    warnings: list[str] = []

    # A deficit week = end-of-week gap < safety_stock target
    # Order placed at (deficit_week - LT) arrives at deficit_week
    # We iterate forward and accumulate cumulative orders into running balance
    running = input.on_hand_qty
    for i in range(n_weeks):
        running = running + input.pending_arrivals[i] - input.demand_firm[i] - input.demand_forecast[i]
        # Add any orders already placed that arrive at week i
        running += supply_reply[i]

        if running < safety_stock:
            qty_needed = safety_stock - running
            constraint = apply_order_constraints(
                qty_needed=qty_needed,
                moq=input.moq,
                mpq=input.mpq,
                mov=input.mov,
                unit_price=input.unit_price,
            )

            arrival_week_idx = i  # we want it to arrive at week i
            order_week_idx = arrival_week_idx - lt_weeks_int

            if order_week_idx < 0:
                # Can't backshift — order must arrive sooner than LT allows
                # Mark as EXPEDITE — order now and arrives at lt_weeks_int (best case)
                expedite_arrival = min(lt_weeks_int, n_weeks - 1)
                supply_reply[expedite_arrival] += constraint.final_qty
                warnings.append(
                    f"Week {input.weeks[i]}: EXPEDITE needed — deficit detected but "
                    f"lead time {lt_weeks_int}w exceeds available planning window. "
                    f"Order {constraint.final_qty:.0f} units to arrive week {input.weeks[expedite_arrival]} at earliest."
                )
                if i < n_weeks:
                    running += constraint.final_qty if expedite_arrival == i else 0
            else:
                supply_reply[arrival_week_idx] += constraint.final_qty
                running += constraint.final_qty

            for w in constraint.warnings:
                warnings.append(f"Week {input.weeks[i]}: {w}")

    # --- Build output rows ---
    outputs: list[MRPOutput] = []
    running = input.on_hand_qty
    for i in range(n_weeks):
        gap_before = (
            running
            + input.pending_arrivals[i]
            - input.demand_firm[i]
            - input.demand_forecast[i]
        )
        gap_after = gap_before + supply_reply[i]
        wos = gap_after / input.avg_weekly_demand if input.avg_weekly_demand > 0 else float("inf")

        signal = "OK"
        notes = ""
        if gap_before < 0:
            signal = "DEFICIT"
        if gap_before < 0 and supply_reply[i] == 0 and i < lt_weeks_int:
            signal = "EXPEDITE"
        if gap_after >= safety_stock and gap_before < safety_stock:
            notes = f"Supply reply restores cover to {wos:.1f} WOS"

        outputs.append(
            MRPOutput(
                sku_id=input.sku_id,
                week=input.weeks[i],
                firm=input.demand_firm[i],
                forecast=input.demand_forecast[i],
                pending_arr=input.pending_arrivals[i],
                supply_reply=float(supply_reply[i]),
                gap_before_reply=float(gap_before),
                gap_after_reply=float(gap_after),
                wos=float(wos) if math.isfinite(wos) else 9999.0,
                safety_stock_target=float(safety_stock),
                signal=signal,
                notes=notes,
            )
        )
        running = gap_after

    return outputs, warnings


# ============================================================
# Batch runner — process all SKUs from DataFrames
# ============================================================
def run_mrp_batch(
    demand_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    vendor_df: pd.DataFrame,
    material_df: pd.DataFrame,
    policy_df: pd.DataFrame,
    pending_df: pd.DataFrame,
    horizon_weeks: int = DEFAULT_PLANNING_HORIZON_WEEKS,
    forecast_firmness_ratio: float = DEFAULT_FORECAST_FIRMNESS_RATIO,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run MRP for all SKUs and return (grid_df, warnings_df).

    Input DataFrames:
        demand_df:    sku_store_id × week_start_date × weekly_units_sold (from Phase 1)
        inventory_df: sku_store_id × simulated_on_hand_units (from Phase 1)
        vendor_df:    vendor_id, factory_id, transit_days, sigma_transit_days
        material_df:  sku_store_id, vendor_id, factory_id, moq, mpq, mov, unit_price
        policy_df:    sku_store_id, planning_model, target_wos, service_level
        pending_df:   sku_store_id, qty, eta_week_index (or NaN if unknown)
    """
    # --- Prep demand grid: per SKU, vector of demand per week ---
    # Take latest `horizon_weeks` of demand history as forward forecast (simple proxy)
    latest_demand = (
        demand_df.sort_values(["sku_store_id", "week_start_date"])
        .groupby("sku_store_id")
        .tail(horizon_weeks)
        .reset_index(drop=True)
    )
    latest_demand["week_idx"] = latest_demand.groupby("sku_store_id").cumcount() + 1

    pivot_demand = latest_demand.pivot_table(
        index="sku_store_id",
        columns="week_idx",
        values="weekly_units_sold",
        fill_value=0.0,
    )

    # Ensure exactly horizon_weeks columns
    for w in range(1, horizon_weeks + 1):
        if w not in pivot_demand.columns:
            pivot_demand[w] = 0.0
    pivot_demand = pivot_demand[list(range(1, horizon_weeks + 1))]

    # Stats per SKU from history (for sigma calculation)
    demand_stats = (
        demand_df.groupby("sku_store_id")
        .agg(
            avg_weekly_demand=("weekly_units_sold", "mean"),
            sigma_demand_weekly=("weekly_units_sold", "std"),
        )
        .fillna(0.0)
    )

    # On-hand from Phase 1 inventory_snapshot
    inventory_lookup = inventory_df.set_index("sku_store_id")["simulated_on_hand_units"].to_dict()

    # Pending arrivals per week per SKU
    pending_arrivals: dict[str, np.ndarray] = {}
    for sku, group in pending_df.groupby("sku_store_id"):
        arr = np.zeros(horizon_weeks)
        for _, row in group.iterrows():
            eta = row.get("eta_week_index")
            qty = row["qty"]
            if pd.isna(eta):
                # No ETA — fallback: assume arrival next week (week 1)
                arr[0] += qty
            else:
                idx = int(eta) - 1
                if 0 <= idx < horizon_weeks:
                    arr[idx] += qty
        pending_arrivals[sku] = arr

    # Build material + vendor lookup
    material_indexed = material_df.set_index("sku_store_id")
    vendor_indexed = vendor_df.set_index(["vendor_id", "factory_id"])
    policy_indexed = policy_df.set_index("sku_store_id")

    all_outputs: list[MRPOutput] = []
    all_warnings: list[dict] = []

    sku_list = pivot_demand.index.tolist()
    for i, sku in enumerate(sku_list):
        if i % 500 == 0 or i == len(sku_list) - 1:
            print(f"  Processing SKU {i + 1}/{len(sku_list)}: {sku}")

        if sku not in material_indexed.index or sku not in policy_indexed.index:
            continue

        mat = material_indexed.loc[sku]
        pol = policy_indexed.loc[sku]
        stats_row = demand_stats.loc[sku] if sku in demand_stats.index else None

        try:
            vendor = vendor_indexed.loc[(mat["vendor_id"], mat["factory_id"])]
        except KeyError:
            continue

        demand_total_week = pivot_demand.loc[sku].values
        firm = demand_total_week * forecast_firmness_ratio
        forecast = demand_total_week * (1 - forecast_firmness_ratio)
        pending = pending_arrivals.get(sku, np.zeros(horizon_weeks))

        mrp_input = MRPInput(
            sku_id=sku,
            weeks=list(range(1, horizon_weeks + 1)),
            demand_firm=firm.tolist(),
            demand_forecast=forecast.tolist(),
            pending_arrivals=pending.tolist(),
            on_hand_qty=float(inventory_lookup.get(sku, 0.0)),
            avg_weekly_demand=float(stats_row["avg_weekly_demand"]) if stats_row is not None else 0.0,
            sigma_demand_weekly=float(stats_row["sigma_demand_weekly"]) if stats_row is not None else 0.0,
            lead_time_weeks=float(vendor["transit_days"]) / 7.0,
            sigma_lead_time_weeks=float(vendor["sigma_transit_days"]) / 7.0,
            planning_model=pol["planning_model"],
            target_wos=float(pol["target_wos"]) if pd.notna(pol["target_wos"]) else DEFAULT_TARGET_WOS,
            service_level=float(pol["service_level"]) if pd.notna(pol["service_level"]) else DEFAULT_SERVICE_LEVEL,
            moq=float(mat["moq"]),
            mpq=float(mat["mpq"]),
            mov=float(mat["mov"]),
            unit_price=float(mat["unit_price"]),
        )

        outputs, warnings = run_mrp_for_sku(mrp_input)
        all_outputs.extend(outputs)
        for w in warnings:
            all_warnings.append({"sku_store_id": sku, "warning": w})

    grid_df = pd.DataFrame([o.__dict__ for o in all_outputs])
    warnings_df = pd.DataFrame(all_warnings)
    return grid_df, warnings_df


def build_action_summary(grid_df: pd.DataFrame, top_n: int = 100) -> pd.DataFrame:
    """Aggregate per SKU: total supply_reply needed, first deficit week, total value."""
    summary = (
        grid_df.groupby("sku_id")
        .agg(
            total_supply_reply=("supply_reply", "sum"),
            num_deficit_weeks=("signal", lambda s: (s == "DEFICIT").sum()),
            num_expedite_weeks=("signal", lambda s: (s == "EXPEDITE").sum()),
            min_gap=("gap_after_reply", "min"),
            min_wos=("wos", "min"),
            first_signal_week=(
                "week",
                lambda w: int(w.iloc[0]) if len(w) > 0 else 0,
            ),
        )
        .reset_index()
        .sort_values(
            ["num_expedite_weeks", "num_deficit_weeks", "total_supply_reply"],
            ascending=[False, False, False],
        )
    )
    return summary.head(top_n)
