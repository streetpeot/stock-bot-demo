"""가격 모델, 종가 유효성 검증, 전일 대비 등락률 계산. 네트워크에 접근하지 않는다."""
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Sequence
from zoneinfo import ZoneInfo

from stockbot.symbols import Symbol

KST = ZoneInfo("Asia/Seoul")


class QuoteUnavailableError(Exception):
    """신뢰할 수 있는 가격을 만들 수 없을 때 발생한다."""


@dataclass(frozen=True)
class ClosePoint:
    at: datetime
    close: float


@dataclass(frozen=True)
class Quote:
    symbol: Symbol
    price: float
    previous_close: float
    change_rate: float
    as_of: datetime


def _require_usable(point: ClosePoint, label: str) -> None:
    if not math.isfinite(point.close):
        raise QuoteUnavailableError("{} 종가가 유한한 숫자가 아닙니다".format(label))
    if point.close <= 0:
        raise QuoteUnavailableError("{} 종가가 0보다 크지 않습니다".format(label))
    if point.at.tzinfo is None or point.at.utcoffset() is None:
        raise QuoteUnavailableError("{} 기준 시각에 시간대 정보가 없습니다".format(label))


def build_quote(symbol: Symbol, closes: Sequence[ClosePoint]) -> Quote:
    if len(closes) < 2:
        raise QuoteUnavailableError("유효한 종가가 2개 미만입니다")

    previous, latest = closes[-2], closes[-1]
    _require_usable(previous, "직전")
    _require_usable(latest, "최근")

    change_rate = (latest.close - previous.close) / previous.close * 100
    return Quote(
        symbol=symbol,
        price=latest.close,
        previous_close=previous.close,
        change_rate=change_rate,
        as_of=latest.at.astimezone(KST),
    )


def get_quote(symbol: Symbol, fetcher: Callable[[str], Sequence[ClosePoint]]) -> Quote:
    try:
        closes = fetcher(symbol.ticker)
    except QuoteUnavailableError:
        raise
    except Exception as error:  # 조회 실패는 모두 하나의 예외로 좁힌다
        raise QuoteUnavailableError("가격 조회에 실패했습니다") from error
    return build_quote(symbol, closes)
