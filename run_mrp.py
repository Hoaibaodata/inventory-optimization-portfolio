"""Phase 5 entry point — generate synthetic data, run MRP, export grid + actions."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.config import ProjectPaths
from src.mrp_engine import build_action_summary, run_mrp_batch
from src.synthetic_data import generate_all_synthetic_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 5 MRP planning engine.")
    parser.add_argument(
        "--horizon-weeks",
        type=int,
        default=26,
        help="Planning horizon in weeks (default 26 = 6 months).",
    )
    parser.add_argument(
        "--skip-synthetic-gen",
        action="store_true",
        help="Skip regenerating synthetic data (reuse existing files).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for synthetic data generation.",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    paths = ProjectPaths.from_root(project_root)

    # --- Step 1: Generate synthetic data (vendor, material, policy, pending) ---
    synthetic_dir = project_root / "data" / "synthetic"
    if args.skip_synthetic_gen and synthetic_dir.exists() and any(synthetic_dir.iterdir()):
        print("Skipping synthetic data generation (--skip-synthetic-gen).")
    else:
        print("Generating synthetic data from M5 Phase 1 outputs...")
        synth_paths = generate_all_synthetic_data(project_root, seed=args.seed)
        for name, path in synth_paths.items():
            print(f"  {name}: {path}")

    # --- Step 2: Load all inputs ---
    print("\nLoading inputs...")
    demand_df = pd.read_csv(paths.processed_dir / "weekly_demand.csv")
    demand_df["week_start_date"] = pd.to_datetime(demand_df["week_start_date"])
    inventory_df = pd.read_csv(paths.processed_dir / "inventory_snapshot.csv")
    vendor_df = pd.read_csv(synthetic_dir / "vendor_master.csv")
    material_df = pd.read_csv(synthetic_dir / "material_master.csv")
    policy_df = pd.read_csv(synthetic_dir / "planning_policy.csv")
    pending_df = pd.read_csv(synthetic_dir / "pending_inventory.csv")

    print(f"  Demand: {len(demand_df):,} rows ({demand_df['sku_store_id'].nunique()} SKUs)")
    print(f"  Vendor master: {len(vendor_df)} factory rows ({vendor_df['vendor_id'].nunique()} vendors)")
    print(f"  Material master: {len(material_df):,} SKU-vendor mappings")
    print(f"  Policy: {policy_df['planning_model'].value_counts().to_dict()}")
    print(f"  Pending PO: {len(pending_df)} pending shipments")

    # --- Step 3: Run MRP batch ---
    print(f"\nRunning MRP over {args.horizon_weeks}-week horizon...")
    grid_df, warnings_df = run_mrp_batch(
        demand_df=demand_df,
        inventory_df=inventory_df,
        vendor_df=vendor_df,
        material_df=material_df,
        policy_df=policy_df,
        pending_df=pending_df,
        horizon_weeks=args.horizon_weeks,
    )

    # --- Step 4: Build action summary ---
    action_summary = build_action_summary(grid_df, top_n=100)

    # --- Step 5: Export ---
    grid_path = paths.export_dir / "mrp_grid.csv"
    grid_parquet = paths.export_dir / "mrp_grid.parquet"
    actions_path = paths.export_dir / "mrp_action_summary.csv"
    warnings_path = paths.export_dir / "mrp_warnings.csv"

    paths.export_dir.mkdir(parents=True, exist_ok=True)
    grid_df.to_csv(grid_path, index=False)
    grid_df.to_parquet(grid_parquet, index=False)
    action_summary.to_csv(actions_path, index=False)
    warnings_df.to_csv(warnings_path, index=False)

    print(f"\nOutputs:")
    print(f"  Full MRP grid: {grid_path} ({len(grid_df):,} rows)")
    print(f"  Parquet copy: {grid_parquet}")
    print(f"  Top 100 actions: {actions_path}")
    print(f"  Warnings: {warnings_path} ({len(warnings_df)} warnings)")

    # --- Step 6: Summary stats ---
    print("\n" + "=" * 70)
    print("MRP RUN SUMMARY")
    print("=" * 70)
    signal_counts = grid_df["signal"].value_counts()
    print(f"Signals: {signal_counts.to_dict()}")
    print(f"Total supply_reply suggested: {grid_df['supply_reply'].sum():,.0f} units")
    print(f"SKU with at least 1 deficit week: {(action_summary['num_deficit_weeks'] > 0).sum()}")
    print(f"SKU requiring EXPEDITE: {(action_summary['num_expedite_weeks'] > 0).sum()}")
    print("=" * 70)
    print("\nTop 10 actions:")
    print(action_summary.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
