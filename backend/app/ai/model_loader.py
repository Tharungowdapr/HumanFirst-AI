"""Thread-safe singleton model loader for HumanFirst AI."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

import joblib

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ModelLoader:
    """Singleton loader for the trained activity classification artifact."""

    _instance: ModelLoader | None = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> ModelLoader:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._model: Any = None
        self._label_encoder: Any = None
        self._scaler: Any = None
        self._feature_names: list[str] = []
        self._metadata: dict[str, Any] = {
            "loaded": False,
            "model_version": "unloaded",
            "model_path": None,
            "framework": None,
            "classes": [],
            "feature_count": 0,
            "scaler_loaded": False,
        }
        self._initialized = True

    def load_model(
        self,
        model_path: str | Path | None = None,
        label_encoder_path: str | Path | None = None,
        feature_names_path: str | Path | None = None,
        scaler_path: str | Path | None = None,
    ) -> bool:
        """Load the model plus the encoder, feature names and fitted scaler.

        Training fits a ``StandardScaler`` on the training split. Runtime
        inference must apply the same transform before calling the classifier.
        """
        settings = get_settings()
        target_path = Path(model_path or settings.MODEL_PATH)

        with self._lock:
            if not target_path.exists():
                logger.warning("Model artifact not found at %s; running in fallback mode.", target_path)
                self._model = None
                self._scaler = None
                self._metadata = {
                    "loaded": False,
                    "model_version": settings.MODEL_VERSION,
                    "model_path": str(target_path),
                    "framework": None,
                    "classes": [],
                    "feature_count": 0,
                    "scaler_loaded": False,
                    "error": f"Artifact not found: {target_path}",
                }
                return False

            try:
                loaded_obj = joblib.load(target_path)
                if isinstance(loaded_obj, dict) and "model" in loaded_obj:
                    self._model = loaded_obj["model"]
                    self._label_encoder = loaded_obj.get("label_encoder")
                    self._feature_names = list(loaded_obj.get("feature_names", []))
                    self._scaler = loaded_obj.get("scaler", loaded_obj.get("pipeline"))
                    version = loaded_obj.get("version", settings.MODEL_VERSION)
                else:
                    self._model = loaded_obj
                    version = settings.MODEL_VERSION

                if label_encoder_path and Path(label_encoder_path).exists():
                    self._label_encoder = joblib.load(label_encoder_path)
                if feature_names_path and Path(feature_names_path).exists():
                    self._feature_names = json.loads(Path(feature_names_path).read_text(encoding="utf-8"))
                if scaler_path and Path(scaler_path).exists():
                    self._scaler = joblib.load(scaler_path)

                classes: list[str] = []
                if self._label_encoder is not None and hasattr(self._label_encoder, "classes_"):
                    classes = [str(c) for c in self._label_encoder.classes_]
                elif hasattr(self._model, "classes_"):
                    classes = [str(c) for c in self._model.classes_]

                self._metadata = {
                    "loaded": True,
                    "model_version": str(version),
                    "model_path": str(target_path),
                    "framework": type(self._model).__module__.split(".")[0],
                    "model_class": type(self._model).__name__,
                    "classes": classes,
                    "feature_count": len(self._feature_names) or getattr(self._model, "n_features_in_", 0),
                    "scaler_loaded": self._scaler is not None,
                }
                logger.info("Loaded model %s from %s", self._metadata["model_version"], target_path)
                return True
            except Exception as exc:
                logger.exception("Failed to load model from %s: %s", target_path, exc)
                self._model = None
                self._scaler = None
                self._metadata = {
                    "loaded": False,
                    "model_version": "error",
                    "model_path": str(target_path),
                    "framework": None,
                    "classes": [],
                    "feature_count": 0,
                    "scaler_loaded": False,
                    "error": str(exc),
                }
                return False

    def get_model(self) -> Any | None:
        """Return the loaded model instance, or None if not loaded."""
        return self._model

    def get_label_encoder(self) -> Any | None:
        """Return the loaded label encoder, if any."""
        return self._label_encoder

    def get_scaler(self) -> Any | None:
        """Return the fitted StandardScaler used during training, if available."""
        return self._scaler

    def get_feature_names(self) -> list[str]:
        """Return expected feature names if available."""
        return list(self._feature_names)

    def get_model_metadata(self) -> dict[str, Any]:
        """Return metadata about the currently loaded model."""
        return dict(self._metadata)

    def is_loaded(self) -> bool:
        """Return True when a model artifact is loaded in memory."""
        return self._model is not None

    def reset(self) -> None:
        """Unload model state (primarily for tests)."""
        with self._lock:
            self._model = None
            self._label_encoder = None
            self._scaler = None
            self._feature_names = []
            self._metadata = {
                "loaded": False,
                "model_version": "unloaded",
                "model_path": None,
                "framework": None,
                "classes": [],
                "feature_count": 0,
                "scaler_loaded": False,
            }
