"""Optional language-model adapter for guidance.

Disabled by default (GUIDANCE_LLM_PROVIDER=none). The application never depends on
it. When enabled it is only consulted after the deterministic red-flag screen has
passed and the rules produced LOW confidence. Its output must be JSON of the form
{"specialty_slugs": ["..."]}; anything not in the allowed list is discarded.
"""

from __future__ import annotations

import json
import logging
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.logging import log_event

logger = logging.getLogger("app.guidance.llm")


class GuidanceLLM(Protocol):
    name: str

    def suggest(self, text: str, allowed: list[tuple[str, str]]) -> list[str]:
        """Return candidate specialty slugs (unvalidated). Must never raise."""


def parse_llm_json(raw: str, allowed_slugs: set[str]) -> list[str]:
    """Strictly parse model output and keep only allowed slugs (max 2)."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    slugs = data.get("specialty_slugs")
    if not isinstance(slugs, list):
        return []
    clean = []
    for slug in slugs:
        if isinstance(slug, str) and slug in allowed_slugs and slug not in clean:
            clean.append(slug)
    return clean[:2]


class OllamaGuidanceLLM:
    """Local Ollama model (no API key, no paid service)."""

    def __init__(self, base_url: str, model: str, timeout: float):
        self.name = f"ollama/{model}"
        self._url = base_url.rstrip("/") + "/api/chat"
        self._model = model
        self._timeout = timeout

    def suggest(self, text: str, allowed: list[tuple[str, str]]) -> list[str]:
        allowed_slugs = {slug for slug, _ in allowed}
        catalogue = "\n".join(f"- {slug}: {name}" for slug, name in allowed)
        system = (
            "You help route patients to a hospital DEPARTMENT. You never diagnose, never name diseases and never "
            "give treatment advice. Choose at most two department slugs from this list only:\n" + catalogue +
            '\nRespond with JSON only: {"specialty_slugs": ["slug"]}. If unsure return {"specialty_slugs": []}.'
        )
        payload = {
            "model": self._model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
        }
        try:
            response = httpx.post(self._url, json=payload, timeout=self._timeout)
            response.raise_for_status()
            content = response.json().get("message", {}).get("content", "")
        except Exception as exc:  # network, timeout, malformed response: rules result stands
            log_event(logger, "guidance.llm_unavailable", logging.WARNING, error_type=type(exc).__name__)
            return []
        return parse_llm_json(content, allowed_slugs)


def get_llm() -> GuidanceLLM | None:
    settings = get_settings()
    if settings.guidance_llm_provider == "ollama":
        return OllamaGuidanceLLM(settings.ollama_base_url, settings.ollama_model, settings.guidance_llm_timeout_seconds)
    return None
