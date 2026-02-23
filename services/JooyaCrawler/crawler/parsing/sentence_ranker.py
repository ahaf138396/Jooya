from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class SentenceFeatures:
    """Feature vector for a sentence-level noise classifier."""

    link_ratio: float
    noisy_word_ratio: float
    sentence_length: float
    repetition_ratio: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "link_ratio": self.link_ratio,
            "noisy_word_ratio": self.noisy_word_ratio,
            "sentence_length": self.sentence_length,
            "repetition_ratio": self.repetition_ratio,
        }


class LogisticSentenceModel:
    def __init__(self, intercept: float, weights: Dict[str, float]):
        self.intercept = intercept
        self.weights = weights

    @classmethod
    def from_json_path(cls, model_path: str) -> "LogisticSentenceModel":
        with open(model_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        if (raw.get("model_type") or "").lower() not in {"logistic_regression", "logistic"}:
            raise ValueError("Unsupported model_type for sentence ranker")

        return cls(
            intercept=float(raw.get("intercept", 0.0)),
            weights={k: float(v) for k, v in (raw.get("weights") or {}).items()},
        )

    def predict_proba(self, features: Dict[str, float]) -> float:
        z = self.intercept
        for name, value in features.items():
            z += self.weights.get(name, 0.0) * value

        if z >= 0:
            ez = math.exp(-z)
            return 1.0 / (1.0 + ez)

        ez = math.exp(z)
        return ez / (1.0 + ez)


class SentenceRanker:
    """Sentence-level noise scorer with graceful fallback when model is unavailable."""

    def __init__(self, use_ml: bool = False, model_path: Optional[str] = None):
        self.use_ml = use_ml
        self.model_path = model_path
        self._model: Optional[LogisticSentenceModel] = None

        if not use_ml or not model_path or not os.path.exists(model_path):
            return

        try:
            self._model = LogisticSentenceModel.from_json_path(model_path)
        except Exception:
            self._model = None

    @property
    def is_available(self) -> bool:
        return self._model is not None

    def predict_noise_probability(self, features: SentenceFeatures) -> Optional[float]:
        if not self._model:
            return None
        return self._model.predict_proba(features.to_dict())
