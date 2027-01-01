"""Pluggable scorer interface with yosr-json-kit built in."""
from __future__ import annotations

import importlib
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Mapping, Sequence


class Scorer(ABC):
    """Base interface for evaluating predictions on an eval set."""

    name: str = "custom"

    @abstractmethod
    def score_row(self, eval_row: Mapping[str, Any], prediction: str) -> Dict[str, Any]:
        """Score a single prediction against an eval row."""

    @abstractmethod
    def aggregate(self, row_scores: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        """Aggregate per-row score dicts into summary metrics."""


class ExactScorer(Scorer):
    """Zero-dependency exact string match scorer."""

    name = "exact"

    def score_row(self, eval_row: Mapping[str, Any], prediction: str) -> Dict[str, Any]:
        gold = eval_row.get("expected")
        if gold is None:
            gold = eval_row.get("extraction", "")
        gold_str = gold if isinstance(gold, str) else str(gold)
        ok = prediction.strip() == gold_str.strip()
        return {"exact_ok": ok}

    def aggregate(self, row_scores: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        n = len(row_scores)
        exact = sum(1 for r in row_scores if r.get("exact_ok"))
        return {
            "count": n,
            "exact_match_rate": round(exact / n, 4) if n else 0.0,
        }


class JsonKitScorer(Scorer):
    """Built-in wrapper around yosr-json-kit (exact-value JSON Schema scorer)."""

    name = "json-kit"

    def __init__(self) -> None:
        try:
            import yosr_json_kit as yjk
        except ImportError as exc:
            raise ImportError(
                "The 'json-kit' scorer requires yosr-json-kit. "
                "Install it with: pip install 'yosr-quant-ladder[json-kit]'"
            ) from exc
        self._yjk = yjk

    def score_row(self, eval_row: Mapping[str, Any], prediction: str) -> Dict[str, Any]:
        return dict(self._yjk.score_row(dict(eval_row), prediction))

    def aggregate(self, row_scores: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        return dict(self._yjk.aggregate([dict(r) for r in row_scores]))


class _CallableScorer(Scorer):
    """Adapts a plain (eval_row, prediction) -> dict function into a Scorer."""

    def __init__(self, name: str, fn: Callable[[Mapping[str, Any], str], Dict[str, Any]]) -> None:
        self.name = name
        self._fn = fn

    def score_row(self, eval_row: Mapping[str, Any], prediction: str) -> Dict[str, Any]:
        return dict(self._fn(eval_row, prediction))

    def aggregate(self, row_scores: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        n = len(row_scores)
        if not n:
            return {"count": 0}
        out: Dict[str, Any] = {"count": n}
        for key in ("json_ok", "schema_ok", "exact_ok"):
            if all(key in r for r in row_scores):
                rate_key = {
                    "json_ok": "json_valid_rate",
                    "schema_ok": "schema_valid_rate",
                    "exact_ok": "exact_match_rate",
                }[key]
                out[rate_key] = round(sum(1 for r in row_scores if r[key]) / n, 4)
        return out


_REGISTRY: Dict[str, Callable[[], Scorer]] = {
    "json-kit": JsonKitScorer,
    "exact": ExactScorer,
}


def register_scorer(name: str, factory: Callable[[], Scorer]) -> None:
    """Register a custom scorer factory under name."""
    _REGISTRY[name] = factory


def get_scorer(spec: str) -> Scorer:
    """Resolve a built-in scorer name or module.path:attr specification."""
    if spec in _REGISTRY:
        return _REGISTRY[spec]()
    if ":" in spec:
        mod_name, attr_name = spec.split(":", 1)
        mod = importlib.import_module(mod_name)
        obj = getattr(mod, attr_name)
        if isinstance(obj, Scorer):
            return obj
        if isinstance(obj, type) and issubclass(obj, Scorer):
            return obj()
        if callable(obj):
            return _CallableScorer(spec, obj)
    raise ValueError(
        f"Unknown scorer {spec!r}. Choose from {sorted(_REGISTRY)} or pass 'module.path:callable'."
    )
