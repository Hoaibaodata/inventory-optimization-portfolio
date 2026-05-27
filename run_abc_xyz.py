"""Phase 2 entry point — build ABC-XYZ classification + summary matrix."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.abc_xyz import build_abc_xyz_summary, compute_abc_xyz
from src.config import ProjectPaths


def main() -> None:
    project_root = Path(__file__).resolve().parent
    paths = ProjectPaths.from_root(project_root)

    weekly_path = paths.processed_dir / "weekly_demand.csv"
    dim_item_path = paths.processed_dir / "dim_item.csv"

    if not weekly_path.exists() or not dim_item_path.exists():
        print("Phase 1 outputs missing. Run `python run_pipeline.py` first.")
        raise SystemExit(1)

    print("Loading processed data...")
    weekly = pd.read_csv(weekly_path)
    weekly["week_start_date"] = pd.to_datetime(weekly["week_start_date"])
    dim_item = pd.read_csv(dim_item_path)

    print("Computing ABC-XYZ classification...")
    classification = compute_abc_xyz(weekly, dim_item)
    summary = build_abc_xyz_summary(classification)

    classification_path = paths.export_dir / "abc_xyz_classification.csv"
    summary_path = paths.export_dir / "abc_xyz_summary.csv"
    classification.to_csv(classification_path, index=False)
    summary.to_csv(summary_path, index=False)

    print(f"\nClassification: {classification_path}")
    print(f"Summary matrix: {summary_path}\n")

    print("=" * 70)
    print("ABC-XYZ 9-CELL MATRIX")
    print("=" * 70)
    pretty = summary.copy()
    pretty["total_revenue"] = pretty["total_revenue"].round(0).astype(int)
    pretty["pct_of_skus"] = (pretty["pct_of_skus"] * 100).round(1).astype(str) + "%"
    pretty["pct_of_revenue"] = (pretty["pct_of_revenue"] * 100).round(1).astype(str) + "%"
    pretty["avg_cv"] = pretty["avg_cv"].round(2)
    print(
        pretty[
            ["abc_xyz", "sku_count", "pct_of_skus", "total_revenue", "pct_of_revenue", "avg_cv", "strategy"]
        ].to_string(index=False)
    )
    print("=" * 70)


if __name__ == "__main__":
    main()
