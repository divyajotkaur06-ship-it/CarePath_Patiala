"""Text normalisation and pattern matching helpers for the guidance engine.

Deliberately simple and transparent: lowercase, expand common contractions, keep
clause punctuation, then run whole-word regular expressions. Negation handling is
narrow (clause-scoped, 3 words) so it can only suppress a match that is explicitly
denied, e.g. "no chest pain", never "no fever, chest pain since morning".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_CONTRACTIONS = (
    (r"\bcan'?t\b", "cannot"),
    (r"\bwon'?t\b", "will not"),
    (r"\bdon'?t\b", "do not"),
    (r"\bdoesn'?t\b", "does not"),
    (r"\bdidn'?t\b", "did not"),
    (r"\bisn'?t\b", "is not"),
    (r"\baren'?t\b", "are not"),
    (r"\bwasn'?t\b", "was not"),
    (r"\bhaven'?t\b", "have not"),
    (r"\bhasn'?t\b", "has not"),
    (r"\bcouldn'?t\b", "could not"),
    (r"\bi'?m\b", "i am"),
    (r"\bit'?s\b", "it is"),
    (r"\bcan not\b", "cannot"),
    (r"\bunable to\b", "unable to"),
)

_NEGATORS = {"no", "not", "without", "denies", "deny", "never", "nor", "none", "negative"}
_CLAUSE_BREAK_RE = re.compile(r"[,.;!?]|\bbut\b|\band\b|\bhowever\b|\balso\b|\bthough\b")

MAX_INPUT_CHARS = 1000


def normalize(text: str) -> str:
    t = text.lower()
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    for pattern, repl in _CONTRACTIONS:
        t = re.sub(pattern, repl, t)
    t = re.sub(r"[^a-z0-9\s,.;!?/'-]", " ", t)
    t = re.sub(r"([,.;!?])", r" \1 ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def is_negated(text: str, start: int) -> bool:
    """True when a negator appears within 3 words before `start`, in the same clause."""
    prefix = text[:start]
    breaks = list(_CLAUSE_BREAK_RE.finditer(prefix))
    clause = prefix[breaks[-1].end():] if breaks else prefix
    words = clause.split()[-3:]
    return any(w in _NEGATORS for w in words)


@dataclass(frozen=True)
class Match:
    pattern: str
    phrase: str
    start: int


def find_first(text: str, patterns: tuple[str, ...], allow_negation: bool = True) -> Match | None:
    """Return the first non-negated match of any pattern."""
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            if allow_negation and is_negated(text, m.start()):
                continue
            return Match(pattern=pattern, phrase=m.group(0).strip(), start=m.start())
    return None
