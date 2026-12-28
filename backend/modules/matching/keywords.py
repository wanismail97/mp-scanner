"""Keyword matching primitives (case-insensitive, token based)."""

import re
from dataclasses import dataclass

_TOKEN = re.compile(r"[\w]+", re.UNICODE)


def tokenize(text: str | None) -> list[str]:
    return _TOKEN.findall(text.lower()) if text else []


@dataclass(frozen=True)
class TextIndex:
    tokens: frozenset[str]
    compact: str

    @classmethod
    def build(cls, *texts: str | None) -> "TextIndex":
        toks = [t for text in texts for t in tokenize(text)]
        return cls(tokens=frozenset(toks), compact="".join(toks))


def keyword_in(keyword: str, index: TextIndex) -> bool:
    """A keyword matches when all its tokens appear, or its compacted form appears
    (so "256GB" matches "256 GB")."""
    kw_tokens = tokenize(keyword)
    if not kw_tokens:
        return False
    if all(t in index.tokens for t in kw_tokens):
        return True
    return "".join(kw_tokens) in index.compact
