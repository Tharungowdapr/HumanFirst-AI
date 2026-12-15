"""
export_model.py — HumanFirst AI / ML Pipeline
=============================================
Validates exported joblib model artifacts, runs an inference sanity check,
and updates `artifacts/model_metadata.json` with export verification details.

Usage
-----
  python src/export_model.py
  python src/export_model.py --artifacts-dir artifacts
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from feature_engineering import ACTIVITY_LABELS

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def validate_and_export(artifacts_dir: Path) -> dict[str, Any]:
    """
    Validate that all required joblib artifacts load cleanly and pass a
    synthetic single-window inference sanity check. Updates model_metadata.json.
    """
    model_path = artifacts_dir / "activity_model.joblib"
    pipeline_path = artifacts_dir / "feature_pipeline.joblib"
    le_path = artifacts_dir / "label_encoder.joblib"
    meta_path = artifacts_dir / "model_metadata.json"

    for path in (model_path, pipeline_path, le_path, meta_path):
        if not path.exists():
            raise FileNotFoundError(
                f"Required artifact missing: {path}\nRun `python src/train.py` first."
            )

    log.info("Loading artifacts from %s …", artifacts_dir)
    model = joblib.load(model_path)
    pipeline = joblib.load(pipeline_path)
    le = joblib.load(le_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))

    n_features = int(metadata["n_features"])
    rng = np.random.default_rng(42)
    dummy_input = rng.normal(loc=0.0, scale=1.0, size=(1, n_features))

    scaled = pipeline.transform(dummy_input)
    if scaled.shape != (1, n_features):
        raise ValueError(f"Unexpected scaled shape {scaled.shape}, expected (1, {n_features})")

    pred_idx = model.predict(scaled)
    if pred_idx.shape != (1,):
        raise ValueError(f"Unexpected prediction shape {pred_idx.shape}, expected (1,)")

    pred_activity_id = int(le.inverse_transform(pred_idx)[0])
    pred_label = ACTIVITY_LABELS.get(pred_activity_id, str(pred_activity_id))

    prob_sum = None
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(scaled)
        prob_sum = float(np.sum(probs))
        if not np.isclose(prob_sum, 1.0, atol=1e-4):
            raise ValueError(f"predict_proba sum {prob_sum} != 1.0")

    metadata["export_validated"] = True
    metadata["export_validated_at"] = datetime.now(timezone.utc).isoformat()
    metadata["artifact_sizes_bytes"] = {
        "activity_model.joblib": model_path.stat().st_size,
        "feature_pipeline.joblib": pipeline_path.stat().st_size,
        "label_encoder.joblib": le_path.stat().st_size,
    }
    metadata["sanity_check"] = {
        "passed": True,
        "input_shape": [1, n_features],
        "predicted_activity_id": pred_activity_id,
        "predicted_label": pred_label,
        "proba_sum": round(prob_sum, 6) if prob_sum is not None else None,
    }

    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    log.info(
        "✓ Export validation passed (predicted=%s, proba_sum=%s). Updated %s",
        pred_label,
        metadata["sanity_check"]["proba_sum"],
        meta_path.name,
    )
    return metadata


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Validate and finalize exported ML artifacts.")
    p.add_argument("--artifacts-dir", default="artifacts", help="Directory containing model artifacts")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    try:
        validate_and_export(Path(args.artifacts_dir))
    except (FileNotFoundError, ValueError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
