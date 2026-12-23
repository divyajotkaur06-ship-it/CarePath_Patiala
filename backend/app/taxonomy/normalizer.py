"""Normalise the semi-structured workbook specialty text into canonical specialties."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process

from app.taxonomy.specialties import ALIAS_INDEX, IGNORED_TERMS, MULTISPECIALITY_TERMS

_SPLIT_RE = re.compile(r"[,;/\n|]+")
_TRAILING_RE = re.compile(r"\s+and\s+(more|other specialties|other dental specialties)$")
_WS_RE = re.compile(r"\s+")

FUZZY_MIN_SCORE = 90.0
FUZZY_MIN_MARGIN = 5.0
FUZZY_MIN_LENGTH = 6


def clean_text(value: object) -> str:
    """Trim, replace non-breaking spaces and collapse runs of whitespace."""
    if value is None:
        return ""
    text = str(value).replace("\xa0", " ").replace("’", "'").replace("‘", "'")
    return _WS_RE.sub(" ", text).strip()


def normalize_term(term: str) -> str:
    term = clean_text(term).lower().strip(" .-:")
    return term


@dataclass
class FuzzyMatch:
    term: str
    alias: str
    slugs: tuple[str, ...]
    score: float


@dataclass
class NormalizationResult:
    # slug -> original terms (as written in the workbook) that produced it
    specialties: dict[str, list[str]] = field(default_factory=dict)
    is_multispeciality: bool = False
    unmatched: list[str] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)
    fuzzy: list[FuzzyMatch] = field(default_factory=list)

    def _add(self, slugs: tuple[str, ...], original: str) -> None:
        for slug in slugs:
            terms = self.specialties.setdefault(slug, [])
            if original not in terms:
                terms.append(original)


def split_terms(raw: str) -> list[str]:
    parts: list[str] = []
    for chunk in _SPLIT_RE.split(clean_text(raw)):
        chunk = chunk.strip()
        if not chunk:
            continue
        match = _TRAILING_RE.search(chunk.lower())
        if match:
            parts.append(chunk[: match.start()].strip())
            parts.append(match.group(1))
        else:
            parts.append(chunk)
    return [p for p in parts if p]


def _resolve_exact(key: str) -> tuple[str, tuple[str, ...]] | None:
    if key in MULTISPECIALITY_TERMS:
        return ("multi", ())
    if key in ALIAS_INDEX:
        return ("map", ALIAS_INDEX[key])
    if key in IGNORED_TERMS:
        return ("ignore", ())
    return None


def _fuzzy(key: str) -> FuzzyMatch | None:
    if len(key) < FUZZY_MIN_LENGTH:
        return None
    candidates = process.extract(key, list(ALIAS_INDEX.keys()), scorer=fuzz.ratio, limit=5)
    if not candidates:
        return None
    best_alias, best_score, _ = candidates[0]
    if best_score < FUZZY_MIN_SCORE:
        return None
    best_slugs = ALIAS_INDEX[best_alias]
    for alias, score, _ in candidates[1:]:
        # A competing alias for a *different* specialty that scores nearly as well
        # (e.g. "nurology" vs neurology/urology) makes the typo ambiguous: refuse.
        if ALIAS_INDEX[alias] != best_slugs and best_score - score < FUZZY_MIN_MARGIN:
            return None
    return FuzzyMatch(term=key, alias=best_alias, slugs=best_slugs, score=round(best_score, 1))


def normalize_specialty_text(raw: object) -> NormalizationResult:
    result = NormalizationResult()
    text = clean_text(raw)
    if not text:
        return result
    for original in split_terms(text):
        key = normalize_term(original)
        if not key:
            continue
        resolved = _resolve_exact(key)
        if resolved is None and " and " in key:
            # e.g. "Surgery and skin": accept only if every part resolves exactly.
            parts = [p.strip() for p in key.split(" and ") if p.strip()]
            part_results = [_resolve_exact(p) for p in parts]
            if parts and all(part_results):
                for part, res in zip(parts, part_results):
                    kind, slugs = res  # type: ignore[misc]
                    if kind == "multi":
                        result.is_multispeciality = True
                    elif kind == "map":
                        result._add(slugs, original)
                    else:
                        result.ignored.append(part)
                continue
        if resolved is None:
            fuzzy = _fuzzy(key)
            if fuzzy:
                result.fuzzy.append(fuzzy)
                result._add(fuzzy.slugs, original)
            else:
                result.unmatched.append(original)
            continue
        kind, slugs = resolved
        if kind == "multi":
            result.is_multispeciality = True
        elif kind == "map":
            result._add(slugs, original)
        else:
            result.ignored.append(original)
    return result
