"""사용자에게 보낼 한국어 메시지 생성. 조회나 계산을 하지 않는다."""
from datetime import datetime
from typing import Sequence

from stockbot.quotes import KST, Quote
from stockbot.symbols import Symbol

SOURCE_LABEL = "Yahoo Finance"


def format_price(price: float) -> str:
    return "{:,}원".format(int(round(price)))


def format_change_rate(rate: float) -> str:
    rounded = round(rate, 1)
    if rounded > 0:
        return "+{:.1f}%".format(rounded)
    if rounded == 0:  # round(-0.04, 1)은 -0.0이라 그대로 두면 '-0.0%'가 된다
        return "0.0%"
    return "{:.1f}%".format(rounded)


def format_price_date(moment: datetime) -> str:
    # naive는 OS 로컬 시간대로 해석돼 날짜가 흔들리므로 추측하지 않고 거부한다
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("가격 기준일에는 timezone-aware datetime이 필요합니다")
    # 일봉 인덱스 시각은 실제 체결 시각이 아니므로 날짜까지만 표시한다
    return moment.astimezone(KST).strftime("%Y-%m-%d") + " (KST)"


def format_quote(quote: Quote) -> str:
    return "\n".join(
        [
            "{} ({})".format(quote.symbol.name, quote.symbol.code),
            "최근 확인 가격: {}".format(format_price(quote.price)),
            "전일 대비: {}".format(format_change_rate(quote.change_rate)),
            "최근 1년 최고 종가 대비: {}".format(format_change_rate(quote.drawdown_rate)),
            "",
            "가격 기준일: {}".format(format_price_date(quote.as_of)),
            "데이터 출처: {}".format(SOURCE_LABEL),
        ]
    )


def format_unknown_symbol(query: str, available: Sequence[str]) -> str:
    return "\n".join(
        [
            "'{}'는 발표용 종목 목록에 없습니다.".format(query),
            "지원 종목: {}".format(", ".join(available)),
        ]
    )


def format_lookup_failure(symbol: Symbol) -> str:
    return "\n".join(
        [
            "{} ({}) 가격을 지금 불러오지 못했습니다.".format(symbol.name, symbol.code),
            "잠시 후 다시 시도해 주세요.",
            "",
            "데이터 출처: {}".format(SOURCE_LABEL),
        ]
    )


def format_start_guide(available: Sequence[str]) -> str:
    return "\n".join(
        [
            "국내 주식 시세 봇입니다.",
            "종목명을 보내면 최근 확인 가격과 전일 대비 등락률을 알려드립니다.",
            "",
            "지원 종목: {}".format(", ".join(available)),
            "데이터 출처: {}".format(SOURCE_LABEL),
        ]
    )
