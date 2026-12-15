"""
evaluate.py — HumanFirst AI / ML Pipeline
=========================================
Evaluates the trained activity recognition model on held-out test subjects.

Outputs
-------
- reports/metrics.json
- reports/confusion_matrix.png
- reports/classification_report.txt

Usage
-----
  python src/evaluate.py
  python src/evaluate.py --config configs/evaluation.yaml
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import yaml
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_config(config_path: Path | None) -> dict[str, Any]:
    if config_path is None or not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_artifacts(artifacts_dir: Path) -> tuple[Any, Any, Any, dict[str, Any]]:
    """Load trained model, scaler pipeline, label encoder, and metadata."""
    required = {
        "model": artifacts_dir / "activity_model.joblib",
        "pipeline": artifacts_dir / "feature_pipeline.joblib",
        "label_encoder": artifacts_dir / "label_encoder.joblib",
        "metadata": artifacts_dir / "model_metadata.json",
    }
    missing = [str(p) for p in required.values() if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing required model artifacts:\n  "
            + "\n  ".join(missing)
            + "\nRun `python src/train.py` first."
        )

    model = joblib.load(required["model"])
    pipeline = joblib.load(required["pipeline"])
    label_encoder = joblib.load(required["label_encoder"])
    metadata = json.loads(required["metadata"].read_text(encoding="utf-8"))
    return model, pipeline, label_encoder, metadata


def benchmark_latency(
    model: Any,
    pipeline: Any,
    X_sample: np.ndarray,
    warmup_runs: int = 10,
    benchmark_runs: int = 200,
) -> dict[str, float]:
    """Measure single-window end-to-end inference latency in milliseconds."""
    single = X_sample[:1]
    for _ in range(warmup_runs):
        scaled = pipeline.transform(single)
        model.predict(scaled)

    latencies_ms: list[float] = []
    for idx in range(benchmark_runs):
        row = X_sample[idx % len(X_sample) : (idx % len(X_sample)) + 1]
        t0 = time.perf_counter()
        scaled = pipeline.transform(row)
        model.predict(scaled)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    arr = np.array(latencies_ms)
    return {
        "runs": int(benchmark_runs),
        "mean_ms": round(float(np.mean(arr)), 3),
        "p50_ms": round(float(np.percentile(arr, 50)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "min_ms": round(float(np.min(arr)), 3),
        "max_ms": round(float(np.max(arr)), 3),
    }


def save_confusion_matrix_plot(
    cm: np.ndarray,
    class_names: list[str],
    out_path: Path,
) -> None:
    """Render and save an annotated confusion matrix heatmap."""
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=class_names,
        yticklabels=class_names,
        ax=ax,
    )
    ax.set_xlabel("Predicted Activity")
    ax.set_ylabel("True Activity")
    ax.set_title("HumanFirst AI — Activity Recognition Confusion Matrix")
    plt.xticks(rotation=35, ha="right")
    plt.yticks(rotation=0)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def evaluate_model(
    artifacts_dir: Path,
    features_path: Path,
    reports_dir: Path,
    test_subjects: list[int] | None = None,
    warmup_runs: int = 10,
    benchmark_runs: int = 200,
) -> dict[str, Any]:
    """Run full evaluation and write reports."""
    model, pipeline, le, metadata = load_artifacts(artifacts_dir)

    if not features_path.exists():
        raise FileNotFoundError(
            f"Features file not found: {features_path}\nRun feature_engineering.py first."
        )

    df = pd.read_parquet(features_path)
    eval_subjects = test_subjects or metadata.get("test_subjects", [])
    test_df = df[df["subject_id"].isin(eval_subjects)].reset_index(drop=True)
    if test_df.empty:
        raise ValueError(
            f"No test windows found for subjects {eval_subjects}. "
            f"Available subjects: {sorted(df['subject_id'].unique().tolist())}"
        )

    feature_names: list[str] = metadata["feature_names"]
    X_test = test_df[feature_names].values.astype(np.float64)
    y_test = le.transform(test_df["activity_id"].astype(int))

    X_test_scaled = pipeline.transform(X_test)
    y_pred = model.predict(X_test_scaled)

    labels_idx = list(range(len(le.classes_)))
    class_names = [
        ACTIVITY_LABELS.get(int(orig), str(orig))
        for orig in le.classes_
    ]

    acc = float(accuracy_score(y_test, y_pred))
    macro_p = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
    macro_r = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))

    report_dict = classification_report(
        y_test,
        y_pred,
        labels=labels_idx,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )
    report_txt = classification_report(
        y_test,
        y_pred,
        labels=labels_idx,
        target_names=class_names,
        zero_division=0,
    )
    cm = confusion_matrix(y_test, y_pred, labels=labels_idx)

    per_class = {
        name: {
            "precision": round(float(report_dict[name]["precision"]), 4),
            "recall": round(float(report_dict[name]["recall"]), 4),
            "f1_score": round(float(report_dict[name]["f1-score"]), 4),
            "support": int(report_dict[name]["support"]),
        }
        for name in class_names
        if name in report_dict
    }

    latency = benchmark_latency(
        model, pipeline, X_test,
        warmup_runs=warmup_runs,
        benchmark_runs=benchmark_runs,
    )

    reports_dir.mkdir(parents=True, exist_ok=True)
    metrics_payload: dict[str, Any] = {
        "status": "evaluated",
        "note": "Evaluated on held-out test subjects.",
        "model": {
            "type": metadata.get("model_type"),
            "class": metadata.get("model_class"),
            "n_features": len(feature_names),
            "test_subjects": [int(s) for s in eval_subjects],
            "test_samples": int(len(test_df)),
        },
        "metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(macro_p, 4),
            "macro_recall": round(macro_r, 4),
            "macro_f1": round(macro_f1, 4),
            "weighted_f1": round(weighted_f1, 4),
            "per_class": per_class,
            "confusion_matrix": {
                "labels": class_names,
                "matrix": cm.tolist(),
            },
            "latency_ms": latency,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    (reports_dir / "metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )
    (reports_dir / "classification_report.txt").write_text(report_txt, encoding="utf-8")
    save_confusion_matrix_plot(cm, class_names, reports_dir / "confusion_matrix.png")

    log.info("Evaluation complete — Accuracy: %.4f | Macro F1: %.4f | p95 Latency: %.3f ms",
             acc, macro_f1, latency["p95_ms"])
    return metrics_payload


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate trained HumanFirst AI activity model.")
    p.add_argument("--config", default="configs/evaluation.yaml", help="Path to evaluation YAML config")
    p.add_argument("--artifacts-dir", default=None, help="Override artifacts directory")
    p.add_argument("--features-path", default=None, help="Override features.parquet path")
    p.add_argument("--reports-dir", default=None, help="Override reports directory")
    p.add_argument("--test-subjects", type=int, nargs="+", default=None, help="Override test subject IDs")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(Path(args.config) if args.config else None)
    eval_cfg = cfg.get("evaluation", {})
    lat_cfg = cfg.get("latency", {})

    artifacts_dir = Path(args.artifacts_dir or eval_cfg.get("artifacts_dir", "artifacts"))
    features_path = Path(args.features_path or eval_cfg.get("features_path", "data/processed/features.parquet"))
    reports_dir = Path(args.reports_dir or eval_cfg.get("reports_dir", "reports"))
    test_subjects = args.test_subjects or eval_cfg.get("test_subjects")

    try:
        evaluate_model(
            artifacts_dir=artifacts_dir,
            features_path=features_path,
            reports_dir=reports_dir,
            test_subjects=test_subjects,
            warmup_runs=int(lat_cfg.get("warmup_runs", 10)),
            benchmark_runs=int(lat_cfg.get("benchmark_runs", 200)),
        )
    except (FileNotFoundError, ValueError) as exc:
        log.error("%s", exc)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
