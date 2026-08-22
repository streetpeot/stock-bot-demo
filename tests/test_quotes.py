from dataclasses import fields
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from stockbot.quotes import (
    ClosePoint,
    Quote,
    QuoteUnavailableError,
    build_quote,
    get_quote,
)
from stockbot.symbols import Symbol

KST = ZoneInfo("Asia/Seoul")
SAMSUNG = Symbol(name="삼성전자", code="005930", ticker="005930.KS")

YESTERDAY = datetime(2026, 8, 21, 15, 30, tzinfo=KST)
TODAY = datetime(2026, 8, 22, 15, 30, tzinfo=KST)
NAIVE_YESTERDAY = datetime(2026, 8, 21, 15, 30)
NAIVE_TODAY = datetime(2026, 8, 22, 15, 30)

NAN = float("nan")
INF = float("inf")
NEG_INF = float("-inf")


def two_closes(previous: float, latest: float):
    return [ClosePoint(at=YESTERDAY, close=previous), ClosePoint(at=TODAY, close=latest)]


def test_rising_quote():
    quote = build_quote(SAMSUNG, two_closes(70000.0, 71400.0))
    assert quote.price == 71400.0
    assert quote.previous_close == 70000.0
    assert quote.change_rate == pytest.approx(2.0)
    assert quote.as_of == TODAY


def test_falling_quote():
    assert build_quote(SAMSUNG, two_closes(70000.0, 69300.0)).change_rate == pytest.approx(-1.0)


def test_flat_quote():
    assert build_quote(SAMSUNG, two_closes(70000.0, 70000.0)).change_rate == pytest.approx(0.0)


def test_uses_only_the_last_two_closes():
    closes = [ClosePoint(at=YESTERDAY, close=1.0)] + two_closes(70000.0, 71400.0)
    quote = build_quote(SAMSUNG, closes)
    assert quote.previous_close == 70000.0
    assert quote.price == 71400.0


def test_as_of_is_converted_to_kst():
    utc_moment = datetime(2026, 8, 22, 6, 30, tzinfo=timezone.utc)
    closes = [ClosePoint(at=YESTERDAY, close=70000.0), ClosePoint(at=utc_moment, close=71400.0)]
    as_of = build_quote(SAMSUNG, closes).as_of
    assert as_of.utcoffset() == timedelta(hours=9)
    assert (as_of.hour, as_of.minute) == (15, 30)


@pytest.mark.parametrize(
    "closes",
    [
        pytest.param([], id="empty"),
        pytest.param([ClosePoint(at=TODAY, close=70000.0)], id="only-one"),
        pytest.param(two_closes(0.0, 70000.0), id="previous-zero"),
        pytest.param(two_closes(-1.0, 70000.0), id="previous-negative"),
        pytest.param(two_closes(NAN, 70000.0), id="previous-nan"),
        pytest.param(two_closes(INF, 70000.0), id="previous-inf"),
        pytest.param(two_closes(NEG_INF, 70000.0), id="previous-neg-inf"),
        pytest.param(two_closes(70000.0, 0.0), id="latest-zero"),
        pytest.param(two_closes(70000.0, -1.0), id="latest-negative"),
        pytest.param(two_closes(70000.0, NAN), id="latest-nan"),
        pytest.param(two_closes(70000.0, INF), id="latest-inf"),
        pytest.param(two_closes(70000.0, NEG_INF), id="latest-neg-inf"),
    ],
)
def test_unusable_closes_raise(closes):
    with pytest.raises(QuoteUnavailableError):
        build_quote(SAMSUNG, closes)


@pytest.mark.parametrize(
    "previous_at,latest_at",
    [
        pytest.param(NAIVE_YESTERDAY, TODAY, id="previous-naive-only"),
        pytest.param(YESTERDAY, NAIVE_TODAY, id="latest-naive-only"),
        pytest.param(NAIVE_YESTERDAY, NAIVE_TODAY, id="both-naive"),
    ],
)
def test_naive_datetime_raises(previous_at, latest_at):
    closes = [
        ClosePoint(at=previous_at, close=70000.0),
        ClosePoint(at=latest_at, close=71400.0),
    ]
    with pytest.raises(QuoteUnavailableError):
        build_quote(SAMSUNG, closes)


def test_get_quote_passes_ticker_to_fetcher():
    seen = []

    def fetcher(ticker):
        seen.append(ticker)
        return two_closes(70000.0, 71400.0)

    quote = get_quote(SAMSUNG, fetcher)
    assert seen == ["005930.KS"]
    assert quote.symbol == SAMSUNG
    assert quote.price == 71400.0
    assert quote.previous_close == 70000.0
    assert quote.change_rate == pytest.approx(2.0)
    assert quote.as_of == TODAY


def test_get_quote_wraps_fetcher_errors():
    def fetcher(ticker):
        raise RuntimeError("network down")

    with pytest.raises(QuoteUnavailableError):
        get_quote(SAMSUNG, fetcher)


def test_get_quote_error_does_not_leak_internal_details():
    def fetcher(ticker):
        raise RuntimeError("network down while reading 005930.KS payload 71400")

    with pytest.raises(QuoteUnavailableError) as error:
        get_quote(SAMSUNG, fetcher)

    message = str(error.value)
    assert "network down" not in message
    assert "71400" not in message
    # 원인은 예외 체인으로만 보존하고 메시지에는 담지 않는다
    assert isinstance(error.value.__cause__, RuntimeError)


def test_quote_has_only_demo_start_fields():
    # 거래량·낙폭 등 demo-start 범위 밖 필드가 섞이지 않았는지 고정한다
    names = {field.name for field in fields(Quote)}
    assert names == {"symbol", "price", "previous_close", "change_rate", "as_of"}
    for forbidden in ("volume", "drawdown", "high", "low", "news", "chart"):
        assert forbidden not in names
