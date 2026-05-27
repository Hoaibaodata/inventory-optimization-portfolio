"""Phase 4 entry point — benchmark 5 forecasting methods on M5 weekly demand."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.forecast_benchmark import DEFAULT_SAMPLE_SIZE, run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="Forecast method benchmark.")
    parser.add_argument(
        "--n-sample",
        type=int,
        default=DEFAULT_SAMPLE_SIZE,
        help=f"Number of SKU to benchmark (default {DEFAULT_SAMPLE_SIZE}). "
        "Smaller is faster — Prophet ~3s/SKU dominates runtime.",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    run_benchmark(project_root, n_sample=args.n_sample)


if __name__ == "__main__":
    main()
