"""가격 모델, 종가 유효성 검증, 등락률·낙폭 계산. 네트워크에 접근하지 않는다."""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Optional, Sequence
from zoneinfo import ZoneInfo

from stockbot.symbols import Symbol

KST = ZoneInfo("Asia/Seoul")
# "최근 1년"은 최근 확인 종가의 기준 시각에서 365일 전까지로 정의한다
YEAR_WINDOW = timedelta(days=365)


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
    year_high_close: float
    drawdown_rate: float
    as_of: datetime


def _unusable_reason(point: ClosePoint) -> Optional[str]:
    if not math.isfinite(point.close):
        return "종가가 유한한 숫자가 아닙니다"
    if point.close <= 0:
        return "종가가 0보다 크지 않습니다"
    if point.at.tzinfo is None or point.at.utcoffset() is None:
        return "기준 시각에 시간대 정보가 없습니다"
    return None


def _require_usable(point: ClosePoint, label: str) -> None:
    reason = _unusable_reason(point)
    if reason is not None:
        raise QuoteUnavailableError("{} {}".format(label, reason))


def _year_high_close(closes: Sequence[ClosePoint], latest: ClosePoint) -> float:
    # latest는 이미 검증됐고 창 안에 있으므로 후보는 항상 1개 이상이다
    window_start = latest.at - YEAR_WINDOW
    return max(
        point.close
        for point in closes
        if _unusable_reason(point) is None and point.at >= window_start
    )


def build_quote(symbol: Symbol, closes: Sequence[ClosePoint]) -> Quote:
    if len(closes) < 2:
        raise QuoteUnavailableError("유효한 종가가 2개 미만입니다")

    previous, latest = closes[-2], closes[-1]
    _require_usable(previous, "직전")
    _require_usable(latest, "최근")

    change_rate = (latest.close - previous.close) / previous.close * 100
    year_high_close = _year_high_close(closes, latest)
    drawdown_rate = (latest.close - year_high_close) / year_high_close * 100
    return Quote(
        symbol=symbol,
        price=latest.close,
        previous_close=previous.close,
        change_rate=change_rate,
        year_high_close=year_high_close,
        drawdown_rate=drawdown_rate,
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
