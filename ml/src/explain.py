"""
explain.py — HumanFirst AI / ML Pipeline
========================================
Generates global feature importance and SHAP TreeExplainer explanations
for the trained activity recognition model.

Outputs
-------
- reports/feature_importance.png
- reports/shap_summary.png
- reports/feature_importance.json
- reports/shap_values.json

Usage
-----
  python src/explain.py
  python src/explain.py --max-samples 200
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
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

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

EXPLAINABILITY_LIMITATIONS = [
    "SHAP values reflect statistical associations in the training/test distribution, not causal biomechanics.",
    "Window statistics (e.g., std, range, min, max, energy) are correlated; SHAP distributes credit across collinear features.",
    "TreeExplainer is evaluated on a bounded sample of windows for tractable runtime.",
    "PAMAP2 consists of 9 healthy adult participants; feature attributions may shift on unseen industrial worker populations.",
]


def _normalize_shap_values(raw_shap: Any) -> list[np.ndarray]:
    """
    Normalize SHAP output across versions into a list of (n_samples, n_features)
    arrays, one per class.
    """
    if isinstance(raw_shap, list):
        return [np.asarray(arr) for arr in raw_shap]
    arr = np.asarray(raw_shap)
    if arr.ndim == 3:
        # Shape: (n_samples, n_features, n_classes)
        return [arr[:, :, c] for c in range(arr.shape[2])]
    if arr.ndim == 2:
        return [arr]
    raise ValueError(f"Unexpected SHAP values shape: {arr.shape}")


def explain_model(
    artifacts_dir: Path,
    features_path: Path,
    reports_dir: Path,
    max_samples: int = 200,
    random_state: int = 42,
) -> dict[str, Any]:
    """Compute SHAP explanations and save plots + JSON summaries."""
    model_path = artifacts_dir / "activity_model.joblib"
    pipeline_path = artifacts_dir / "feature_pipeline.joblib"
    le_path = artifacts_dir / "label_encoder.joblib"
    meta_path = artifacts_dir / "model_metadata.json"

    missing = [str(p) for p in (model_path, pipeline_path, le_path, meta_path) if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing model artifacts:\n  " + "\n  ".join(missing) + "\nRun `python src/train.py` first."
        )
    if not features_path.exists():
        raise FileNotFoundError(f"Features file not found: {features_path}")

    model = joblib.load(model_path)
    pipeline = joblib.load(pipeline_path)
    le = joblib.load(le_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    feature_names: list[str] = metadata["feature_names"]

    df = pd.read_parquet(features_path)
    test_subs = metadata.get("test_subjects", [])
    subset_df = df[df["subject_id"].isin(test_subs)] if test_subs else df
    if subset_df.empty:
        subset_df = df

    if len(subset_df) > max_samples:
        subset_df = subset_df.sample(n=max_samples, random_state=random_state)

    X_scaled = pipeline.transform(subset_df[feature_names].values.astype(np.float64))

    log.info("Running SHAP TreeExplainer on %d samples × %d features …", *X_scaled.shape)
    explainer = shap.TreeExplainer(model)
    raw_shap = explainer.shap_values(X_scaled)
    per_class_shap = _normalize_shap_values(raw_shap)

    # Global mean |SHAP| averaged across classes and samples
    mean_abs_per_class = np.stack([np.mean(np.abs(s), axis=0) for s in per_class_shap], axis=0)
    global_mean_abs = np.mean(mean_abs_per_class, axis=0)

    order = np.argsort(global_mean_abs)[::-1]
    model_importances = (
        model.feature_importances_.tolist()
        if hasattr(model, "feature_importances_")
        else [None] * len(feature_names)
    )

    ranked_features = [
        {
            "rank": rank + 1,
            "feature": feature_names[idx],
            "mean_abs_shap": round(float(global_mean_abs[idx]), 6),
            "model_importance": round(float(model_importances[idx]), 6)
            if model_importances[idx] is not None
            else None,
        }
        for rank, idx in enumerate(order)
    ]

    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. Bar plot of top 20 features
    top_n = min(20, len(ranked_features))
    top_items = ranked_features[:top_n][::-1]
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(
        [item["feature"] for item in top_items],
        [item["mean_abs_shap"] for item in top_items],
        color="#2563eb",
    )
    ax.set_xlabel("Mean |SHAP value| (average impact on model output)")
    ax.set_title(f"Top {top_n} Features by Global SHAP Importance")
    plt.tight_layout()
    fig.savefig(reports_dir / "feature_importance.png", dpi=150)
    plt.close(fig)

    # 2. SHAP summary plot (mean absolute across classes)
    fig = plt.figure(figsize=(10, 7))
    shap.summary_plot(
        per_class_shap,
        X_scaled,
        feature_names=feature_names,
        class_names=[ACTIVITY_LABELS.get(int(c), str(c)) for c in le.classes_],
        max_display=20,
        show=False,
    )
    plt.tight_layout()
    plt.savefig(reports_dir / "shap_summary.png", dpi=150, bbox_inches="tight")
    plt.close("all")

    # 3. feature_importance.json
    fi_payload = {
        "model_type": metadata.get("model_type"),
        "n_samples_explained": int(len(X_scaled)),
        "features": ranked_features,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    (reports_dir / "feature_importance.json").write_text(
        json.dumps(fi_payload, indent=2), encoding="utf-8"
    )

    # 4. shap_values.json
    per_class_top: dict[str, list[dict[str, Any]]] = {}
    for cls_idx, orig_id in enumerate(le.classes_):
        if cls_idx >= len(per_class_shap):
            break
        cls_name = ACTIVITY_LABELS.get(int(orig_id), str(orig_id))
        cls_vals = np.mean(np.abs(per_class_shap[cls_idx]), axis=0)
        cls_order = np.argsort(cls_vals)[::-1][:10]
        per_class_top[cls_name] = [
            {
                "feature": feature_names[i],
                "mean_abs_shap": round(float(cls_vals[i]), 6),
            }
            for i in cls_order
        ]

    shap_payload = {
        "explainer": "TreeExplainer",
        "model_type": metadata.get("model_type"),
        "n_samples_explained": int(len(X_scaled)),
        "top_global_features": ranked_features[:20],
        "per_class_top_features": per_class_top,
        "limitations": EXPLAINABILITY_LIMITATIONS,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    (reports_dir / "shap_values.json").write_text(
        json.dumps(shap_payload, indent=2), encoding="utf-8"
    )

    log.info("Explainability artifacts saved to %s", reports_dir.resolve())
    return shap_payload


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate SHAP explanations for trained model.")
    p.add_argument("--artifacts-dir", default="artifacts", help="Directory containing trained model artifacts")
    p.add_argument("--features-path", default="data/processed/features.parquet", help="Path to features.parquet")
    p.add_argument("--reports-dir", default="reports", help="Output directory for plots and JSON")
    p.add_argument("--max-samples", type=int, default=200, help="Max windows to pass to TreeExplainer")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    try:
        explain_model(
            artifacts_dir=Path(args.artifacts_dir),
            features_path=Path(args.features_path),
            reports_dir=Path(args.reports_dir),
            max_samples=args.max_samples,
        )
    except (FileNotFoundError, ValueError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
