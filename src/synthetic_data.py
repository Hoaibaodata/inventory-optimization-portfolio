"""
Synthetic data generators for Phase 5 MRP demo.

M5 dataset has demand history but lacks:
    - Vendor master (no supplier info)
    - Material master (no MOQ/MPQ/MOV/unit price)
    - Planning policy (no SS strategy per SKU)
    - Pending IQC inventory (no in-transit data)

Generate plausible synthetic data so MRP engine has realistic test scenarios.
Deterministic via random_state for reproducibility.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_SEED = 42
NUM_VENDORS = 10
FACTORIES_PER_VENDOR = 3

# Vendor location → transit days mapping (calibrated to industry typicals)
LOCATION_PROFILES = {
    "China_Shanghai": {"transit_days_mean": 14, "transit_days_std": 3},
    "China_Shenzhen": {"transit_days_mean": 14, "transit_days_std": 3},
    "Vietnam_Hanoi": {"transit_days_mean": 18, "transit_days_std": 4},
    "Mexico_Tijuana": {"transit_days_mean": 5, "transit_days_std": 1},
    "Mexico_Monterrey": {"transit_days_mean": 6, "transit_days_std": 1},
    "USA_Chicago": {"transit_days_mean": 3, "transit_days_std": 1},
    "USA_Texas": {"transit_days_mean": 4, "transit_days_std": 1},
    "USA_California": {"transit_days_mean": 5, "transit_days_std": 1},
    "Taiwan_Taipei": {"transit_days_mean": 16, "transit_days_std": 3},
    "Thailand_Bangkok": {"transit_days_mean": 20, "transit_days_std": 5},
}


def generate_vendor_master(seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Generate 10 vendors × 3 factories each = 30 vendor-factory rows.

    Each factory has its own transit_days (mean + sigma) based on location.
    """
    rng = np.random.default_rng(seed)
    location_keys = list(LOCATION_PROFILES.keys())

    rows = []
    for v in range(1, NUM_VENDORS + 1):
        vendor_id = f"V{v:03d}"
        vendor_name = f"Vendor {chr(64 + v)}"  # A, B, C, ...
        # Pick 3 random locations for this vendor's factories
        chosen_locations = rng.choice(location_keys, size=FACTORIES_PER_VENDOR, replace=False)
        for f, loc in enumerate(chosen_locations, start=1):
            profile = LOCATION_PROFILES[loc]
            transit_mean = profile["transit_days_mean"] + rng.integers(-1, 2)
            transit_std = profile["transit_days_std"]
            rows.append(
                {
                    "vendor_id": vendor_id,
                    "vendor_name": vendor_name,
                    "factory_id": f"{vendor_id}_F{f}",
                    "factory_location": loc,
                    "transit_days": int(max(transit_mean, 1)),
                    "sigma_transit_days": int(transit_std),
                    "is_preferred": f == 1,  # First factory is preferred for each vendor
                }
            )
    return pd.DataFrame(rows)


def generate_material_master(
    dim_item_df: pd.DataFrame,
    vendor_df: pd.DataFrame,
    seed: int = DEFAULT_SEED,
) -> pd.DataFrame:
    """Assign each SKU to a vendor + factory with MOQ/MPQ/MOV/unit_price.

    Logic:
        - Random assign vendor (uniform)
        - Random pick factory within that vendor (weighted to preferred)
        - MOQ: lognormal distribution ~1000-50000 (industry-typical)
        - MPQ: smaller divisor of MOQ (pack size)
        - MOV: $500-$10000 per shipment
        - unit_price: from M5 dim_item if available, else random
    """
    rng = np.random.default_rng(seed)
    vendors = vendor_df["vendor_id"].unique()
    rows = []

    for _, row in dim_item_df.iterrows():
        sku = row["sku_store_id"]
        vendor_id = rng.choice(vendors)
        vendor_factories = vendor_df[vendor_df["vendor_id"] == vendor_id]
        # 70% chance preferred factory, 30% other
        if rng.random() < 0.7 and vendor_factories["is_preferred"].any():
            factory_row = vendor_factories[vendor_factories["is_preferred"]].iloc[0]
        else:
            factory_row = vendor_factories.sample(1, random_state=int(rng.integers(0, 1e6))).iloc[0]

        unit_price = float(row.get("latest_sell_price", 5.0)) or 5.0
        if unit_price <= 0:
            unit_price = 5.0

        # MOQ: lognormal (most SKU have moderate MOQ, few have huge)
        moq = float(rng.choice([500, 1000, 2000, 5000, 10000], p=[0.3, 0.3, 0.2, 0.15, 0.05]))
        # MPQ: divisor of MOQ (50%, 25%, or 100% of MOQ)
        mpq_ratio = rng.choice([0.5, 0.25, 1.0], p=[0.5, 0.3, 0.2])
        mpq = float(moq * mpq_ratio)
        # MOV: random $500-$10000
        mov = float(rng.choice([0, 500, 1000, 2000, 5000], p=[0.3, 0.3, 0.2, 0.15, 0.05]))

        rows.append(
            {
                "sku_store_id": sku,
                "item_id": row["item_id"],
                "vendor_id": vendor_id,
                "factory_id": factory_row["factory_id"],
                "moq": moq,
                "mpq": mpq,
                "mov": mov,
                "unit_price": unit_price,
            }
        )

    return pd.DataFrame(rows)


def generate_planning_policy(
    dim_item_df: pd.DataFrame,
    seed: int = DEFAULT_SEED,
) -> pd.DataFrame:
    """Assign planning model per SKU.

    Distribution (matches industry survey):
        - 70% lot_for_lot with WOS 2-4 (most ops teams use this)
        - 20% classical_z_fixed_lt with service 90-99%
        - 7%  classical_z_demand_var
        - 3%  classical_z_full_var (advanced, MNC tier-1 only)
    """
    rng = np.random.default_rng(seed)
    rows = []
    models = [
        "lot_for_lot",
        "classical_z_fixed_lt",
        "classical_z_demand_var",
        "classical_z_full_var",
    ]
    weights = [0.70, 0.20, 0.07, 0.03]

    for _, row in dim_item_df.iterrows():
        sku = row["sku_store_id"]
        model = rng.choice(models, p=weights)

        if model == "lot_for_lot":
            target_wos = float(rng.choice([1.0, 2.0, 3.0, 4.0], p=[0.1, 0.5, 0.3, 0.1]))
            service_level = None
        else:
            target_wos = None
            service_level = float(rng.choice([0.90, 0.95, 0.98, 0.99], p=[0.2, 0.5, 0.2, 0.1]))

        rows.append(
            {
                "sku_store_id": sku,
                "planning_model": model,
                "target_wos": target_wos,
                "service_level": service_level,
            }
        )
    return pd.DataFrame(rows)


def generate_pending_inventory(
    dim_item_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    seed: int = DEFAULT_SEED,
    pending_ratio: float = 0.15,  # 15% of SKU have pending PO
) -> pd.DataFrame:
    """Generate pending IQC inventory for some SKUs.

    Each pending: qty + eta_week_index (1-4 weeks ahead).
    10% have eta_week_index = NaN (unknown ETA — fallback to week 1 in engine).
    """
    rng = np.random.default_rng(seed)
    inventory_lookup = inventory_df.set_index("sku_store_id")["avg_weekly_demand"].to_dict() if "avg_weekly_demand" in inventory_df.columns else {}

    rows = []
    for _, row in dim_item_df.iterrows():
        if rng.random() > pending_ratio:
            continue
        sku = row["sku_store_id"]
        avg_demand = inventory_lookup.get(sku, 10.0) or 10.0
        # Pending qty: 1-4 weeks of avg demand
        qty = float(max(round(avg_demand * rng.uniform(1, 4)), 1))
        # ETA: 1-4 weeks ahead, 10% chance NaN
        if rng.random() < 0.1:
            eta = None
        else:
            eta = int(rng.integers(1, 5))
        rows.append({"sku_store_id": sku, "qty": qty, "eta_week_index": eta})

    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame(columns=["sku_store_id", "qty", "eta_week_index"])
    return df


def generate_all_synthetic_data(
    project_root: Path,
    output_dir_name: str = "synthetic",
    seed: int = DEFAULT_SEED,
) -> dict[str, Path]:
    """Generate all 4 synthetic tables from M5 Phase 1 outputs.

    Reads:
        data/processed/dim_item.csv
        data/processed/inventory_snapshot.csv

    Writes to data/<output_dir>/:
        vendor_master.csv
        material_master.csv
        planning_policy.csv
        pending_inventory.csv
    """
    processed_dir = project_root / "data" / "processed"
    output_dir = project_root / "data" / output_dir_name
    output_dir.mkdir(parents=True, exist_ok=True)

    dim_item = pd.read_csv(processed_dir / "dim_item.csv")
    inventory = pd.read_csv(processed_dir / "inventory_snapshot.csv")

    vendor_df = generate_vendor_master(seed=seed)
    material_df = generate_material_master(dim_item, vendor_df, seed=seed)
    policy_df = generate_planning_policy(dim_item, seed=seed)
    pending_df = generate_pending_inventory(dim_item, inventory, seed=seed)

    paths = {
        "vendor_master": output_dir / "vendor_master.csv",
        "material_master": output_dir / "material_master.csv",
        "planning_policy": output_dir / "planning_policy.csv",
        "pending_inventory": output_dir / "pending_inventory.csv",
    }

    vendor_df.to_csv(paths["vendor_master"], index=False)
    material_df.to_csv(paths["material_master"], index=False)
    policy_df.to_csv(paths["planning_policy"], index=False)
    pending_df.to_csv(paths["pending_inventory"], index=False)

    return paths
