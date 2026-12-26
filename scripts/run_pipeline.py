#!/usr/bin/env python3
"""Run the cleaning pipeline end to end.

Usage: .venv/bin/python scripts/run_pipeline.py [--data-dir PATH]
Data dir resolution: --data-dir > ZIPpto_DATA_DIR > data/raw >
../dataset/extracted > ../../dataset/extracted.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zippto.pipeline import run  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=None,
                        help="directory holding orders.csv etc.")
    args = parser.parse_args()
    summary = run(data_dir=args.data_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
