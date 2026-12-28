"""Phase 5 pure logic: keyword syntax, Smart Deal Score, AI suggestions, Telegram sender."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import respx

from connectors.base.models import NormalizedListing
from core.config import Settings
from modules.ai.keywords import KeywordRequest, KeywordSuggester, SuggestionError, clean_suggestions
from modules.matching.engine import MatchProfile, evaluate
from modules.matching.keywords import TextIndex, is_valid_keyword, keyword_in, search_text
from modules.matching.market import MarketReference
from modules.notifications.telegram import TelegramOutcome, TelegramSender

TEXT = TextIndex.build("Samsung Galaxy S24 Ultra 256 GB, like new", "Box and charger")


@pytest.mark.parametrize(
    ("keyword", "expected"),
    [
        ("galaxy s24", True),
        ("s24 galaxy", True),  # plain: order does not matter
        ('"galaxy s24"', True),
        ('"s24 galaxy"', False),  # phrase: order and adjacency
        ('"samsung s24"', False),
        ('"256gb"', True),  # compact form still works in a phrase
        ("galax*", True),
        ("ultr*", True),
        ("pixel*", False),
        ("~samsnug", True),  # transposition
        ("~galxy", True),  # deletion
        ("~gal", False),  # too short to be fuzzy
        ("samsnug", False),  # fuzzy only when asked
        ('"~samsnug galax*"', True),
        ('~"samsnug galaxy"', True),
        ("~charger", True),
        ("~chargers", True),
        ("~iphone", False),
    ],
)
def test_keyword_syntax(keyword: str, expected: bool) -> None:
    assert keyword_in(keyword, TEXT) is expected


def test_search_text_and_validation() -> None:
    assert search_text('"~Samsung Galax*"') == "samsung galax"
    assert search_text("iPhone 15") == "iphone 15"
    assert is_valid_keyword("~iphone") and not is_valid_keyword('"*"') and not is_valid_keyword("~")


NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)


def listing(price: str) -> NormalizedListing:
    return NormalizedListing(
        marketplace="mock",
        external_id="1",
        title="iPhone 15 Pro",
        price=Decimal(price),
        currency="MYR",
    )


def test_smart_deal_score_uses_market_median() -> None:
    base = MatchProfile(alternative_keywords=("iphone 15",), price_max=Decimal(3000))
    market = MarketReference(Decimal("2000"), 8, "MYR")
    smart = MatchProfile(
        alternative_keywords=("iphone 15",), price_max=Decimal(3000), market=market
    )

    cheap = evaluate(smart, listing("1400"), first_seen_at=NOW, now=NOW)
    at_median = evaluate(smart, listing("2000"), first_seen_at=NOW, now=NOW)
    pricey = evaluate(smart, listing("2600"), first_seen_at=NOW, now=NOW)
    assert cheap.breakdown["price"] == 30 and at_median.breakdown["price"] == 15
    assert pricey.breakdown["price"] == 0
    assert cheap.details == {
        "price_basis": "market",
        "market_median": "2000",
        "market_samples": 8,
        "price_vs_market_pct": -30.0,
    }
    assert "30.0% below market median" in " ".join(cheap.reasons)
    # Hard filters still apply first.
    assert not evaluate(smart, listing("3100"), first_seen_at=NOW, now=NOW).matched
    # Without a reference (or too few samples) the original range rule is used.
    plain = evaluate(base, listing("1400"), first_seen_at=NOW, now=NOW)
    assert plain.details == {"price_basis": "range"}
    few = MatchProfile(
        alternative_keywords=("iphone 15",), market=MarketReference(Decimal(1), 2, "MYR")
    )
    assert (
        evaluate(few, listing("1400"), first_seen_at=NOW, now=NOW).details["price_basis"] == "range"
    )


REQ = KeywordRequest(
    name="iPhone 15 Pro",
    keywords=["iPhone 15 Pro"],
    required_keywords=[],
    exclude_keywords=["case"],
)


def test_clean_suggestions_drops_duplicates_and_invalid() -> None:
    raw = {
        "suggestions": [
            {"keyword": "ip15 pro", "reason": "Common short form"},
            {"keyword": "IPHONE 15 PRO", "reason": "dup of existing"},
            {"keyword": "Case", "reason": "excluded"},
            {"keyword": '"15pro"', "reason": "quoted"},
            {"keyword": "ip15 pro", "reason": "repeat"},
            {"keyword": "!!!", "reason": "no words"},
            "garbage",
        ]
    }
    out = clean_suggestions(raw, REQ)
    assert [s.keyword for s in out] == ["ip15 pro", "15pro"]
    assert clean_suggestions("nope", REQ) == []


class FakeMessages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response, self.error, self.calls = response, error, []  # type: ignore[var-annotated]

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def reply(stop_reason: str, text: str) -> SimpleNamespace:
    return SimpleNamespace(
        stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)]
    )


SETTINGS = Settings(anthropic_api_key="test-key")


async def test_suggester_request_and_parsing() -> None:
    body = json.dumps({"suggestions": [{"keyword": "15 pro", "reason": "short"}]})
    fake = FakeMessages(reply("end_turn", body))
    out = await KeywordSuggester(SETTINGS, fake).suggest(REQ)
    assert [s.keyword for s in out] == ["15 pro"]
    (call,) = fake.calls
    assert call["model"] == "claude-opus-5-6"
    assert call["fallbacks"] == "default" and call["betas"] == ["server-side-fallback-2026-07-01"]
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert call["output_config"]["effort"] == "low"
    assert "Excluded keywords: case" in call["messages"][0]["content"]


@pytest.mark.parametrize(
    "fake",
    [
        FakeMessages(reply("schema_enforcement_failed", "")),
        FakeMessages(reply("refusal", "")),
        FakeMessages(reply("end_turn", "{not json")),
        FakeMessages(
            error=__import__("anthropic").APIConnectionError(
                request=httpx.Request("POST", "https://x")
            )
        ),
    ],
)
async def test_suggester_failures(fake: FakeMessages) -> None:
    with pytest.raises(SuggestionError):
        await KeywordSuggester(SETTINGS, fake).suggest(REQ)


TG = Settings(telegram_bot_token="123:abc", telegram_api_base="https://tg.example")
TG_URL = "https://tg.example/bot123:abc/sendMessage"


@pytest.mark.parametrize(
    ("response", "outcome"),
    [
        (httpx.Response(200, json={"ok": True}), TelegramOutcome.SENT),
        (httpx.Response(429, json={"description": "Too Many Requests"}), TelegramOutcome.RETRY),
        (httpx.Response(502, text="bad gateway"), TelegramOutcome.RETRY),
        (
            httpx.Response(400, json={"description": "Bad Request: chat not found"}),
            TelegramOutcome.FAILED,
        ),
        (
            httpx.Response(403, json={"description": "Forbidden: bot was blocked"}),
            TelegramOutcome.FAILED,
        ),
    ],
)
@respx.mock
async def test_telegram_sender_outcomes(response: httpx.Response, outcome: TelegramOutcome) -> None:
    route = respx.post(TG_URL).mock(return_value=response)
    sender = TelegramSender(TG)
    result = await sender.send("12345", "hello")
    await sender.aclose()
    assert result.outcome is outcome
    assert json.loads(route.calls[0].request.content)["chat_id"] == "12345"
    if outcome is TelegramOutcome.FAILED:
        assert "chat not found" in (result.error or "") or "blocked" in (result.error or "")


@respx.mock
async def test_telegram_network_error_is_retry() -> None:
    respx.post(TG_URL).mock(side_effect=httpx.ConnectError("down"))
    sender = TelegramSender(TG)
    assert (await sender.send("1", "x")).outcome is TelegramOutcome.RETRY
    await sender.aclose()
