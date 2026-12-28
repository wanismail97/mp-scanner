"""AI keyword expansion via the Claude API (Phase 5, optional).

Suggests alternative keywords sellers use for the same item (abbreviations, model codes,
spelling and spacing variants, Malay/English terms). Suggestions are only shown to the user,
who picks which to add; nothing is added automatically. Disabled without
`MPS_ANTHROPIC_API_KEY`.
"""

import json
from dataclasses import dataclass
from typing import Any, Protocol

import anthropic

from core.config import Settings
from core.logging import get_logger
from modules.matching.keywords import is_valid_keyword, parse_keyword

log = get_logger(__name__)

MAX_SUGGESTIONS = 10

SYSTEM_PROMPT = """\
You suggest extra search keywords for a tool that watches second-hand and retail marketplace \
listings in Malaysia (Facebook Marketplace, Carousell, Mudah.my, Shopee, Lazada).

Given a user's search, suggest keywords that sellers commonly write in listing titles for the \
same item: abbreviations and nicknames, model numbers or codes, spacing and spelling variants, \
and Malay or English terms used locally. Every suggestion must describe the same product the \
user is looking for, not accessories, parts or different models, and must not repeat a keyword \
the user already has. Respect the excluded keywords: never suggest something they would exclude.

Each keyword is plain text of at most 40 characters: no quotes, operators or punctuation beyond \
what appears in product names. Give each one a short reason (under 80 characters). Suggest up \
to 8 keywords, fewer if few good variants exist; an empty list is fine."""

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["keyword", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["suggestions"],
    "additionalProperties": False,
}


class SuggestionError(Exception):
    """The Claude API could not produce suggestions."""


@dataclass(frozen=True)
class KeywordRequest:
    name: str | None
    keywords: list[str]
    required_keywords: list[str]
    exclude_keywords: list[str]


@dataclass(frozen=True)
class KeywordSuggestion:
    keyword: str
    reason: str


class _Messages(Protocol):
    async def create(self, **kwargs: Any) -> Any: ...


def _signature(keyword: str) -> tuple[str, ...]:
    return parse_keyword(keyword).tokens


def build_prompt(request: KeywordRequest) -> str:
    lines = []
    if request.name:
        lines.append(f"Search name: {request.name}")
    lines.append(f"Keywords (any may match): {', '.join(request.keywords) or '-'}")
    lines.append(
        f"Required keywords (all must match): {', '.join(request.required_keywords) or '-'}"
    )
    lines.append(f"Excluded keywords: {', '.join(request.exclude_keywords) or '-'}")
    return "\n".join(lines)


def clean_suggestions(raw: Any, request: KeywordRequest) -> list[KeywordSuggestion]:
    """Validate the model output and drop duplicates of existing or excluded keywords."""
    existing = {
        _signature(k)
        for k in (*request.keywords, *request.required_keywords, *request.exclude_keywords)
    }
    out: list[KeywordSuggestion] = []
    seen: set[tuple[str, ...]] = set()
    for item in raw.get("suggestions", []) if isinstance(raw, dict) else []:
        if not isinstance(item, dict):
            continue
        keyword = str(item.get("keyword", "")).strip().strip("\"'")[:60]
        reason = str(item.get("reason", "")).strip()[:120]
        if not keyword or not is_valid_keyword(keyword):
            continue
        sig = _signature(keyword)
        if sig in existing or sig in seen:
            continue
        seen.add(sig)
        out.append(KeywordSuggestion(keyword=keyword, reason=reason))
        if len(out) >= MAX_SUGGESTIONS:
            break
    return out


class KeywordSuggester:
    def __init__(self, settings: Settings, messages: _Messages | None = None) -> None:
        self._settings = settings
        if messages is None:
            client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key, timeout=settings.anthropic_timeout_seconds
            )
            self._messages: Any = client.beta.messages
        else:
            self._messages = messages

    async def suggest(self, request: KeywordRequest) -> list[KeywordSuggestion]:
        try:
            response = await self._messages.create(
                model=self._settings.anthropic_model,
                max_tokens=4000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_prompt(request)}],
                output_config={
                    "effort": self._settings.anthropic_effort,
                    "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
                },
            )
        except anthropic.APIError as exc:
            log.warning("keyword_suggestions_api_error", error=type(exc).__name__)
            raise SuggestionError("The Claude API request failed") from exc
        if response.stop_reason != "end_turn":
            log.warning("keyword_suggestions_no_output", stop_reason=response.stop_reason)
            raise SuggestionError(f"No usable output ({response.stop_reason})")
        text = next(
            (b.text for b in reversed(response.content) if getattr(b, "type", "") == "text"),
            "",
        )
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise SuggestionError("The Claude API returned invalid JSON") from exc
        return clean_suggestions(data, request)
