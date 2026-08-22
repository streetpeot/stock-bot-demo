import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from stockbot.formatter import (
    SOURCE_LABEL,
    format_change_rate,
    format_lookup_failure,
    format_price,
    format_price_date,
    format_quote,
    format_start_guide,
    format_unknown_symbol,
)
from stockbot.quotes import Quote
from stockbot.symbols import Symbol

KST = ZoneInfo("Asia/Seoul")
SAMSUNG = Symbol(name="삼성전자", code="005930", ticker="005930.KS")
PREFERRED = Symbol(name="삼성전자우", code="005935", ticker="005935.KS")
MOMENT = datetime(2026, 8, 22, 15, 30, tzinfo=KST)
NAMES = ["삼성전자", "삼성전자우", "SK하이닉스", "NAVER", "카카오", "현대차", "셀트리온"]

FORBIDDEN_WORDS = [
    "현재가", "기준 시각", "거래량", "낙폭", "공시", "뉴스", "차트", "예약", "주문",
]


def quote_of(symbol, price, previous, rate, year_high, drawdown):
    return Quote(
        symbol=symbol,
        price=price,
        previous_close=previous,
        change_rate=rate,
        year_high_close=year_high,
        drawdown_rate=drawdown,
        as_of=MOMENT,
    )


SAMSUNG_QUOTE = quote_of(SAMSUNG, 71400.0, 70000.0, 2.0, 84000.0, -15.0)


def test_source_label_is_yahoo_finance():
    assert SOURCE_LABEL == "Yahoo Finance"


def test_format_price_uses_thousands_separator():
    assert format_price(71400.0) == "71,400원"
    assert format_price(1234567.0) == "1,234,567원"


def test_format_price_rounds_float_to_whole_won():
    assert format_price(71399.6) == "71,400원"
    assert format_price(71400.4) == "71,400원"


@pytest.mark.parametrize(
    "rate,expected",
    [(2.04, "+2.0%"), (-1.0, "-1.0%"), (0.0, "0.0%"), (0.04, "0.0%"), (-0.04, "0.0%")],
)
def test_format_change_rate(rate, expected):
    assert format_change_rate(rate) == expected


@pytest.mark.parametrize("rate", [0.0, 0.04, -0.04, -0.001, -0.0])
def test_format_change_rate_never_shows_negative_zero(rate):
    assert format_change_rate(rate) == "0.0%"


def test_format_price_date_shows_date_only_with_kst():
    assert format_price_date(MOMENT) == "2026-08-22 (KST)"


def test_format_price_date_has_no_clock_time():
    rendered = format_price_date(MOMENT)
    assert re.search(r"\d{1,2}:\d{2}", rendered) is None
    assert "15:30" not in rendered


@pytest.mark.parametrize(
    "utc_moment,expected",
    [
        # UTC로는 8/21이지만 KST로는 8/22 (자정 넘김)
        pytest.param(datetime(2026, 8, 21, 22, 0, tzinfo=timezone.utc),
                     "2026-08-22 (KST)", id="utc-previous-day"),
        # KST 23:59, 같은 날
        pytest.param(datetime(2026, 8, 22, 14, 59, tzinfo=timezone.utc),
                     "2026-08-22 (KST)", id="kst-same-day-edge"),
        # KST 00:00, 다음 날로 넘어감
        pytest.param(datetime(2026, 8, 22, 15, 0, tzinfo=timezone.utc),
                     "2026-08-23 (KST)", id="kst-next-day-edge"),
    ],
)
def test_format_price_date_converts_utc_to_seoul_date(utc_moment, expected):
    assert format_price_date(utc_moment) == expected


def test_format_price_date_rejects_naive_datetime():
    # naive를 OS 로컬 시간대로 추측 해석하면 발표 환경에 따라 날짜가 흔들린다
    with pytest.raises(ValueError):
        format_price_date(datetime(2026, 8, 22, 23, 0))


def test_format_quote_matches_required_layout():
    expected = (
        "삼성전자 (005930)\n"
        "최근 확인 가격: 71,400원\n"
        "전일 대비: +2.0%\n"
        "최근 1년 최고 종가 대비: -15.0%\n"
        "\n"
        "가격 기준일: 2026-08-22 (KST)\n"
        "데이터 출처: Yahoo Finance"
    )
    assert format_quote(SAMSUNG_QUOTE) == expected


def test_format_quote_shows_zero_when_the_price_is_at_the_year_high():
    # 최고 종가와 같으면 '-0.0%'가 아니라 '0.0%'로 표시한다
    message = format_quote(quote_of(SAMSUNG, 71400.0, 70000.0, 2.0, 71400.0, 0.0))
    assert "최근 1년 최고 종가 대비: 0.0%" in message
    assert "-0.0%" not in message


def test_format_quote_does_not_show_the_year_high_price_itself():
    # 추가하기로 한 것은 낙폭 한 줄뿐이다
    assert "84,000원" not in format_quote(SAMSUNG_QUOTE)


def test_format_quote_for_preferred_stock():
    message = format_quote(quote_of(PREFERRED, 59300.0, 59700.0, -0.67, 70000.0, -15.29))
    assert message.startswith("삼성전자우 (005935)\n")
    assert "005930" not in message  # 보통주 코드로 잘못 표시되면 안 된다
    assert "전일 대비: -0.7%" in message
    assert "최근 1년 최고 종가 대비: -15.3%" in message


def test_user_messages_avoid_forbidden_words():
    # 사용자에게 나가는 모든 메시지를 한 번에 검사한다
    messages = [
        format_quote(SAMSUNG_QUOTE),
        format_unknown_symbol("테슬라", NAMES),
        format_lookup_failure(SAMSUNG),
        format_start_guide(NAMES),
    ]
    for message in messages:
        for word in FORBIDDEN_WORDS:
            assert word not in message, (word, message)


def test_format_unknown_symbol_echoes_query_and_lists_symbols():
    expected = (
        "'테슬라'는 발표용 종목 목록에 없습니다.\n"
        "지원 종목: 삼성전자, 삼성전자우, SK하이닉스, NAVER, 카카오, 현대차, 셀트리온"
    )
    message = format_unknown_symbol("테슬라", NAMES)
    assert message == expected
    assert re.findall(r"\d+", message) == []  # 가격 관련 숫자를 만들어내지 않는다


def test_format_lookup_failure_invents_no_numbers():
    message = format_lookup_failure(SAMSUNG)
    expected = (
        "삼성전자 (005930) 가격을 지금 불러오지 못했습니다.\n"
        "잠시 후 다시 시도해 주세요.\n"
        "\n"
        "데이터 출처: Yahoo Finance"
    )
    assert message == expected
    assert re.findall(r"\d+", message) == ["005930"]


def test_format_start_guide_lists_symbols():
    guide = format_start_guide(NAMES)
    assert guide.startswith("국내 주식 시세 봇입니다.")
    assert "최근 확인 가격과 전일 대비 등락률" in guide
    assert "지원 종목: {}".format(", ".join(NAMES)) in guide
    assert guide.endswith("데이터 출처: Yahoo Finance")
    assert "/help" not in guide  # /help는 만들지 않는다
