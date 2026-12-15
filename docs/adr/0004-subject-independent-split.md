# ADR 0004 — Subject-independent PAMAP2 split

## Status

Accepted, 2026-11-26.

## Context

A random window-level split would leak information because adjacent windows from the same subject are highly correlated and share sensor characteristics. Metrics from such a split would overstate generalization.

## Decision

Split by subject. Train on `[101,102,103,104,105,106,109]` and hold out `[107,108]` for testing. Use the same feature contract and label encoder for preprocessing, training, evaluation and runtime inference.

## Consequences

Positive:

- Evaluation measures unseen-subject generalization rather than window overlap.
- Verified accuracy `0.8576` and macro F1 `0.8531` are more defensible than leaked-window metrics.
- Subject separation is recorded in `model_metadata.json`.

Negative:

- Test performance may be lower than a leaked split.
- Only two held-out subjects means the estimate has limited breadth.

## Notes

This is still a benchmark on a small public dataset, not industrial or clinical validation.
