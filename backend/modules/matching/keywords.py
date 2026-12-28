"""Keyword matching primitives (case-insensitive, token based).

Plain keywords match when all their tokens appear anywhere in the text, or when their compacted
form appears (so "256GB" matches "256 GB"). Advanced syntax (Phase 5):

- `"iphone 15 pro"` - phrase: the tokens must appear next to each other, in this order.
- `galax*`          - prefix: a token ending in `*` matches any word starting with it.
- `~samsung`        - fuzzy: tolerates small typos (1 edit for 4+ letters, 2 for 8+).

The syntax can be combined, e.g. `"~samsung galax*"`.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

_TOKEN = re.compile(r"[\w]+", re.UNICODE)


def tokenize(text: str | None) -> list[str]:
    return _TOKEN.findall(text.lower()) if text else []


@dataclass(frozen=True)
class TextIndex:
    tokens: frozenset[str]
    compact: str
    sequence: tuple[str, ...] = ()

    @classmethod
    def build(cls, *texts: str | None) -> "TextIndex":
        toks = [t for text in texts for t in tokenize(text)]
        return cls(tokens=frozenset(toks), compact="".join(toks), sequence=tuple(toks))


@dataclass(frozen=True)
class KeywordPattern:
    tokens: tuple[str, ...]
    prefix: tuple[bool, ...]
    phrase: bool = False
    fuzzy: bool = False

    @property
    def plain(self) -> bool:
        return not (self.phrase or self.fuzzy or any(self.prefix))


@lru_cache(maxsize=4096)
def parse_keyword(raw: str) -> KeywordPattern:
    text = raw.strip()
    fuzzy = phrase = False
    if text.startswith("~"):
        fuzzy, text = True, text[1:].strip()
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        phrase, text = True, text[1:-1].strip()
    if text.startswith("~"):
        fuzzy, text = True, text[1:].strip()
    tokens: list[str] = []
    prefix: list[bool] = []
    for word in text.split():
        toks = tokenize(word)
        if not toks:
            continue
        tokens.extend(toks)
        prefix.extend([False] * (len(toks) - 1) + [word.endswith("*")])
    return KeywordPattern(tuple(tokens), tuple(prefix), phrase=phrase, fuzzy=fuzzy)


def search_text(raw: str) -> str:
    """The keyword without matching syntax, for marketplace search queries."""
    return " ".join(parse_keyword(raw).tokens)


def is_valid_keyword(raw: str) -> bool:
    return bool(parse_keyword(raw).tokens)


def _edits_allowed(token: str) -> int:
    return 2 if len(token) >= 8 else 1 if len(token) >= 4 else 0


def _within_distance(a: str, b: str, limit: int) -> bool:
    """Damerau-Levenshtein (optimal string alignment) distance <= limit."""
    if abs(len(a) - len(b)) > limit:
        return False
    prev2: list[int] = []
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > limit:
            return False
        prev2, prev = prev, cur
    return prev[-1] <= limit


def _token_matches(want: str, word: str, *, prefix: bool, fuzzy: bool) -> bool:
    if word == want or (prefix and word.startswith(want)):
        return True
    if fuzzy:
        limit = _edits_allowed(want)
        if limit:
            if prefix:
                word = word[: len(want) + limit]
            return _within_distance(want, word, limit)
    return False


def _any_token(pattern: KeywordPattern, i: int, index: TextIndex) -> bool:
    want, prefix = pattern.tokens[i], pattern.prefix[i]
    if not prefix and not pattern.fuzzy:
        return want in index.tokens
    return any(
        _token_matches(want, word, prefix=prefix, fuzzy=pattern.fuzzy) for word in index.tokens
    )


def _phrase_in(pattern: KeywordPattern, index: TextIndex) -> bool:
    n, seq = len(pattern.tokens), index.sequence
    for start in range(len(seq) - n + 1):
        if all(
            _token_matches(
                pattern.tokens[k], seq[start + k], prefix=pattern.prefix[k], fuzzy=pattern.fuzzy
            )
            for k in range(n)
        ):
            return True
    if not pattern.fuzzy and not any(pattern.prefix):
        return "".join(pattern.tokens) in index.compact
    return False


def keyword_in(keyword: str, index: TextIndex) -> bool:
    pattern = parse_keyword(keyword)
    if not pattern.tokens:
        return False
    if pattern.phrase:
        return _phrase_in(pattern, index)
    if all(_any_token(pattern, i, index) for i in range(len(pattern.tokens))):
        return True
    return pattern.plain and "".join(pattern.tokens) in index.compact
