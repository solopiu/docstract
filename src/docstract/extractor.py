"""Extractors.

Three implementations of the same interface:

- HeuristicExtractor: regex/rules baseline. No model, runs anywhere. Exists so the
  evaluation has a floor to compare the LLM against (and so the pipeline is testable
  on machines without Apple Silicon).
- MLXExtractor (strategy="prompted", default): local LLM via mlx-lm. The JSON schema
  is put in the prompt; output is parsed, validated against the pydantic schema, and
  on failure the validation error is fed back to the model for up to `max_retries`
  attempts. This generate -> validate -> retry loop is the dependable strategy for
  small models and ports 1:1 to Swift.
- MLXExtractor (strategy="constrained", experimental): grammar-constrained decoding
  via Outlines, which masks invalid tokens so the output *must* match the schema.
  APIs in this space are still moving; treat as experimental.

All mlx/outlines imports are deferred so this module imports on any platform.
"""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from .validate import extract_first_json, infer_currency, normalize_amount, normalize_date

DEFAULT_MODEL = "mlx-community/Qwen2.5-3B-Instruct-4bit"


class Extractor(Protocol):
    name: str

    def extract(self, text: str, schema: type[BaseModel]) -> tuple[dict[str, Any], int]:
        """Return (raw record dict, number of attempts used)."""
        ...


# ------------------------------------------------------------------- heuristic


_DATE_RE = re.compile(r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
_TOTAL_LINE_RE = re.compile(r"^(?!.*sub).*\b(total|totale)\b", re.IGNORECASE)
_AMOUNT_RE = re.compile(r"-?\d+(?:[.,]\d{3})*[.,]\d{2}")


class HeuristicExtractor:
    """Rule-based baseline: first line = merchant, regex for date/time/total/payment."""

    name = "heuristic"

    def extract(self, text: str, schema: type[BaseModel]) -> tuple[dict[str, Any], int]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        record: dict[str, Any] = {
            "merchant_name": lines[0] if lines else "UNKNOWN",
            "items": [],
            "total": None,
        }
        m = _DATE_RE.search(text)
        if m:
            record["date"] = normalize_date(m.group(1))
        m = _TIME_RE.search(text)
        if m:
            record["time"] = m.group(1)
        record["currency"] = infer_currency(text)
        for ln in lines:
            if _TOTAL_LINE_RE.search(ln):
                amounts = _AMOUNT_RE.findall(ln)
                if amounts:
                    record["total"] = normalize_amount(amounts[-1])
        lowered = text.lower()
        if any(w in lowered for w in ("card", "carta", "visa", "mastercard", "bancomat")):
            record["payment_method"] = "card"
        elif any(w in lowered for w in ("cash", "contanti", "contante")):
            record["payment_method"] = "cash"
        return record, 1


# ------------------------------------------------------------------------ MLX


def build_prompt(text: str, schema: type[BaseModel]) -> tuple[str, str]:
    """(system, user) prompt pair for prompted extraction."""
    json_schema = json.dumps(schema.model_json_schema(), indent=2)
    system = (
        "You are a precise data-extraction engine. You read a document and return "
        "ONLY a single JSON object matching the provided JSON Schema. Rules:\n"
        "- Output JSON only. No prose, no markdown fences.\n"
        "- Dates in ISO format YYYY-MM-DD. Times as HH:MM.\n"
        "- Monetary amounts as plain decimal numbers (e.g. 12.5), never strings.\n"
        "- Use null for anything not present in the document. Never invent values.\n"
        "- currency is the ISO 4217 code inferred from symbols (€ -> EUR)."
    )
    user = f"JSON Schema:\n{json_schema}\n\nDocument:\n---\n{text}\n---\n\nJSON:"
    return system, user


class MLXExtractor:
    """Local LLM extraction via mlx-lm. Requires Apple Silicon and the `mlx` extra."""

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL,
        strategy: str = "prompted",
        max_retries: int = 2,
        max_tokens: int = 1024,
    ):
        if strategy not in ("prompted", "constrained"):
            raise ValueError("strategy must be 'prompted' or 'constrained'")
        self.model_id = model_id
        self.strategy = strategy
        self.max_retries = max_retries
        self.max_tokens = max_tokens
        self.name = f"mlx:{strategy}"
        self._model = None
        self._tokenizer = None

    # -- lazy model load ----------------------------------------------------
    def _load(self):
        if self._model is None:
            try:
                from mlx_lm import load
            except ImportError as e:  # pragma: no cover
                raise ImportError(
                    "mlx-lm is not installed (or this is not Apple Silicon). "
                    "Run `mise run setup` on an Apple Silicon Mac, or use "
                    "`--extractor heuristic`."
                ) from e
            self._model, self._tokenizer = load(self.model_id)
        return self._model, self._tokenizer

    def _generate(self, system: str, user: str) -> str:
        from mlx_lm import generate

        model, tokenizer = self._load()
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True)
        # Greedy decoding: extraction wants determinism, not creativity.
        try:
            from mlx_lm.sample_utils import make_sampler

            return generate(
                model,
                tokenizer,
                prompt=prompt,
                max_tokens=self.max_tokens,
                sampler=make_sampler(temp=0.0),
                verbose=False,
            )
        except (ImportError, TypeError):  # older mlx-lm API
            return generate(
                model, tokenizer, prompt=prompt, max_tokens=self.max_tokens, verbose=False
            )

    # -- strategies ----------------------------------------------------------
    def extract(self, text: str, schema: type[BaseModel]) -> tuple[dict[str, Any], int]:
        if self.strategy == "constrained":
            return self._extract_constrained(text, schema), 1
        return self._extract_prompted(text, schema)

    def _extract_prompted(
        self, text: str, schema: type[BaseModel]
    ) -> tuple[dict[str, Any], int]:
        system, user = build_prompt(text, schema)
        feedback = ""
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 2):
            raw = self._generate(system, user + feedback)
            try:
                data = extract_first_json(raw)
                schema.model_validate(data)  # raise early so retry gets the message
                return data, attempt
            except (ValueError, ValidationError) as e:
                last_error = e
                feedback = (
                    f"\n\nYour previous output was invalid: {e}\n"
                    "Return ONLY a corrected JSON object matching the schema."
                )
        raise RuntimeError(
            f"Extraction failed after {self.max_retries + 1} attempts: {last_error}"
        )

    def _extract_constrained(self, text: str, schema: type[BaseModel]) -> dict[str, Any]:
        """EXPERIMENTAL: grammar-constrained decoding via Outlines.

        Outlines' API has changed across releases; this targets the
        `outlines.models.mlxlm` interface and fails with a clear message
        otherwise.
        """
        try:
            from outlines import generate as o_generate
            from outlines import models as o_models
        except ImportError as e:  # pragma: no cover
            raise ImportError(
                "outlines is not installed. Run `mise run setup` (installs the "
                "'constrained' extra on macOS), or use the default prompted strategy."
            ) from e
        try:
            model = o_models.mlxlm(self.model_id)
            generator = o_generate.json(model, schema)
        except AttributeError as e:  # pragma: no cover
            raise RuntimeError(
                "Your installed outlines version exposes a different API. "
                "Constrained mode is experimental — use the default prompted "
                "strategy, or pin outlines to a version providing models.mlxlm."
            ) from e
        system, user = build_prompt(text, schema)
        result = generator(f"{system}\n\n{user}")
        if isinstance(result, BaseModel):
            return result.model_dump()
        return result


def make_extractor(kind: str, model_id: str = DEFAULT_MODEL, strategy: str = "prompted"):
    if kind == "heuristic":
        return HeuristicExtractor()
    if kind == "mlx":
        return MLXExtractor(model_id=model_id, strategy=strategy)
    raise ValueError(f"Unknown extractor '{kind}'. Use 'heuristic' or 'mlx'.")
