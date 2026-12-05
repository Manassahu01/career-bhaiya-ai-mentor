"""Regenerate the training-only data audit.

Run from repo root:
    python backend/training/data_audit.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.preprocessing import load_dataset_with_report  # noqa: E402
from training.audit import run_audit  # noqa: E402

OUT = REPO_ROOT / "data" / "data_audit_results.json"


def main() -> dict:
    df, cleaning = load_dataset_with_report(REPO_ROOT / "data" / "student_performance_dataset.csv")
    results = {"cleaning": cleaning, **run_audit(df)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(REPO_ROOT)}")
    return results


if __name__ == "__main__":
    main()
