from __future__ import annotations

import json
import logging
import math
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional


LOGGER = logging.getLogger(__name__)


@dataclass
class BlockFeatures:
    """Feature vector for a candidate DOM block."""

    text_length: float
    link_ratio: float
    word_count: float
    sentence_count: float
    heading_count: float
    tag_prior: float
    punctuation_ratio: float
    aria_role_score: float
    data_hint_score: float
    cta_to_text_ratio: float
    repeated_class_count: float
    noisy_kw_hits: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "text_length": self.text_length,
            "link_ratio": self.link_ratio,
            "word_count": self.word_count,
            "sentence_count": self.sentence_count,
            "heading_count": self.heading_count,
            "tag_prior": self.tag_prior,
            "punctuation_ratio": self.punctuation_ratio,
            "aria_role_score": self.aria_role_score,
            "data_hint_score": self.data_hint_score,
            "cta_to_text_ratio": self.cta_to_text_ratio,
            "repeated_class_count": self.repeated_class_count,
            "noisy_kw_hits": self.noisy_kw_hits,
        }


class LogisticBlockModel:
    """
    Lightweight logistic model loader for internal labeled data checkpoints.

    Expected JSON schema:
    {
      "model_type": "logistic_regression",
      "intercept": -2.1,
      "weights": {"text_length": 0.01, "link_ratio": -3.2, ...}
    }
    """

    def __init__(self, intercept: float, weights: Dict[str, float]):
        self.intercept = intercept
        self.weights = weights

    @classmethod
    def from_json_path(cls, model_path: str) -> "LogisticBlockModel":
        with open(model_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        if (raw.get("model_type") or "").lower() not in {"logistic_regression", "logistic"}:
            raise ValueError("Unsupported model_type for lightweight block ranker")

        return cls(
            intercept=float(raw.get("intercept", 0.0)),
            weights={k: float(v) for k, v in (raw.get("weights") or {}).items()},
        )

    def predict_proba(self, features: Dict[str, float]) -> float:
        z = self.intercept
        for name, value in features.items():
            z += self.weights.get(name, 0.0) * value

        # Numerically-stable enough for this small model.
        if z >= 0:
            ez = math.exp(-z)
            return 1.0 / (1.0 + ez)

        ez = math.exp(z)
        return ez / (1.0 + ez)


class BaseInferenceBackend(ABC):
    """Abstraction over block ranker inference backends."""

    backend_name = "base"

    def __init__(self, *, device: str = "cpu"):
        self.device = device

    @property
    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def predict_proba(self, features: Dict[str, float]) -> Optional[float]:
        raise NotImplementedError


class HeuristicBackend(BaseInferenceBackend):
    """No-ML fallback backend."""

    backend_name = "heuristic"

    @property
    def is_available(self) -> bool:
        return False

    def predict_proba(self, features: Dict[str, float]) -> Optional[float]:
        return None


class LogisticJsonBackend(BaseInferenceBackend):
    backend_name = "logistic_json"

    def __init__(self, *, model_path: str, device: str = "cpu"):
        super().__init__(device=device)
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"ML model not found: {model_path}")
        self._model = LogisticBlockModel.from_json_path(model_path)

    @property
    def is_available(self) -> bool:
        return self._model is not None

    def predict_proba(self, features: Dict[str, float]) -> Optional[float]:
        return self._model.predict_proba(features)


class TorchBackend(BaseInferenceBackend):
    backend_name = "torch"

    def __init__(self, *, model_path: str, device: str = "cpu"):
        super().__init__(device=device)

        try:
            import torch  # type: ignore
        except ImportError as exc:
            raise RuntimeError("PyTorch is not installed") from exc

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"ML model not found: {model_path}")

        self._torch = torch
        self._feature_order = [
            "text_length",
            "link_ratio",
            "word_count",
            "sentence_count",
            "heading_count",
            "tag_prior",
            "punctuation_ratio",
            "aria_role_score",
            "data_hint_score",
            "cta_to_text_ratio",
            "repeated_class_count",
            "noisy_kw_hits",
        ]
        map_location = "cuda" if device == "cuda" else "cpu"
        self._model = torch.jit.load(model_path, map_location=map_location)
        self._model.eval()
        self._runtime_device = torch.device(map_location)

    @property
    def is_available(self) -> bool:
        return self._model is not None

    def predict_proba(self, features: Dict[str, float]) -> Optional[float]:
        values = [float(features.get(name, 0.0)) for name in self._feature_order]
        tensor = self._torch.tensor(values, dtype=self._torch.float32, device=self._runtime_device).view(1, -1)
        with self._torch.no_grad():
            out = self._model(tensor)
        score = float(out.squeeze().item())
        return 1.0 / (1.0 + math.exp(-score))


class OnnxBackend(BaseInferenceBackend):
    backend_name = "onnx"

    def __init__(self, *, model_path: str, device: str = "cpu"):
        super().__init__(device=device)

        try:
            import onnxruntime as ort  # type: ignore
        except ImportError as exc:
            raise RuntimeError("onnxruntime is not installed") from exc

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"ML model not found: {model_path}")

        providers = ["CPUExecutionProvider"]
        if device == "cuda":
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]

        self._session = ort.InferenceSession(model_path, providers=providers)
        self._input_name = self._session.get_inputs()[0].name
        self._feature_order = [
            "text_length",
            "link_ratio",
            "word_count",
            "sentence_count",
            "heading_count",
            "tag_prior",
            "punctuation_ratio",
            "aria_role_score",
            "data_hint_score",
            "cta_to_text_ratio",
            "repeated_class_count",
            "noisy_kw_hits",
        ]

    @property
    def is_available(self) -> bool:
        return self._session is not None

    def predict_proba(self, features: Dict[str, float]) -> Optional[float]:
        import numpy as np

        values = [float(features.get(name, 0.0)) for name in self._feature_order]
        array = np.asarray([values], dtype=np.float32)
        outputs = self._session.run(None, {self._input_name: array})
        score = float(outputs[0].reshape(-1)[0])
        return 1.0 / (1.0 + math.exp(-score))


class BlockRanker:
    """Runtime scorer for main-content probability (is_main_content)."""

    def __init__(
        self,
        use_ml: bool = False,
        model_path: Optional[str] = None,
        inference_backend: str = "auto",
        model_type: Optional[str] = None,
        device_preference: str = "auto",
        enable_cuda: bool = True,
    ):
        self.use_ml = use_ml
        self.model_path = model_path
        backend_type = inference_backend
        if model_type and (inference_backend or "auto").lower() == "auto":
            backend_type = model_type
        self.inference_backend = (backend_type or "auto").lower()
        self.device_preference = (device_preference or "auto").lower()
        self.enable_cuda = enable_cuda
        self._backend: BaseInferenceBackend = HeuristicBackend()

        if not use_ml:
            return

        self._backend = self._initialize_backend()

    @property
    def is_available(self) -> bool:
        return self._backend.is_available

    def _is_cuda_runtime_available(self) -> bool:
        try:
            import torch  # type: ignore

            return bool(torch.cuda.is_available())
        except Exception as exc:
            LOGGER.info("CUDA availability check failed; assuming unavailable. error=%s", exc)
            return False

    def _resolve_backend_type(self) -> str:
        if self.inference_backend != "auto":
            return self.inference_backend

        if not self.model_path:
            return "heuristic"

        ext = os.path.splitext(self.model_path)[1].lower()
        if ext == ".json":
            return "logistic_json"
        if ext in {".pt", ".pth"}:
            return "torch"
        if ext == ".onnx":
            return "onnx"
        return "logistic_json"

    def _build_backend(self, backend_type: str, device: str) -> BaseInferenceBackend:
        if backend_type in {"heuristic", "none"}:
            return HeuristicBackend(device="cpu")

        if backend_type in {"logistic_json", "logistic"}:
            return LogisticJsonBackend(model_path=self.model_path or "", device="cpu")

        if backend_type == "torch":
            return TorchBackend(model_path=self.model_path or "", device=device)

        if backend_type == "onnx":
            return OnnxBackend(model_path=self.model_path or "", device=device)

        raise ValueError(f"Unsupported block-ranker model_type: {backend_type}")

    def _initialize_backend(self) -> BaseInferenceBackend:
        backend_type = self._resolve_backend_type()

        if backend_type == "heuristic":
            return HeuristicBackend(device="cpu")

        if not self.model_path:
            LOGGER.warning("ML block ranker enabled but ML_MODEL_PATH is empty. Falling back to heuristic backend.")
            return HeuristicBackend(device="cpu")

        candidate_devices = ["cpu"]
        if self.device_preference in {"cuda", "gpu", "auto"}:
            candidate_devices = ["cuda", "cpu"]
        if self.device_preference == "cpu" or not self.enable_cuda:
            candidate_devices = ["cpu"]

        if "cuda" in candidate_devices and not self._is_cuda_runtime_available():
            LOGGER.warning(
                "BlockRanker CUDA requested for backend=%s but CUDA runtime is unavailable. Falling back to CPU.",
                backend_type,
            )
            candidate_devices = ["cpu"]

        for device in candidate_devices:
            try:
                backend = self._build_backend(backend_type, device)
                LOGGER.info("BlockRanker initialized backend=%s device=%s", backend.backend_name, backend.device)
                return backend
            except Exception as exc:
                if device == "cuda":
                    LOGGER.warning(
                        "BlockRanker CUDA initialization failed for backend=%s; falling back to CPU. error=%s",
                        backend_type,
                        exc,
                    )
                    continue
                LOGGER.warning(
                    "BlockRanker CPU initialization failed for backend=%s. Falling back to heuristic backend. error=%s",
                    backend_type,
                    exc,
                )
                return HeuristicBackend(device="cpu")

        LOGGER.warning(
            "BlockRanker could not initialize backend=%s on any device. Falling back to heuristic backend.",
            backend_type,
        )
        return HeuristicBackend(device="cpu")

    def predict_main_content_probability(self, features: BlockFeatures) -> Optional[float]:
        if not self.is_available:
            return None
        return self._backend.predict_proba(features.to_dict())


# NOTE for phase-2 NN path:
# This module intentionally keeps a small inference surface so a mini transformer
# encoder can later be plugged in (feature embedding + small classification head)
# without changing html_extractor orchestration.
