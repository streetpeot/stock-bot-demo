"""Yahoo Finance 어댑터. 프로젝트에서 yfinance를 import하는 유일한 모듈이다."""
from datetime import datetime
from typing import Callable, List, Optional

import pandas as pd
import yfinance as yf

from stockbot.quotes import KST, ClosePoint

# 설·추석 연휴에도 유효 거래일 2개를 확보하려고 한 달치를 받는다
HISTORY_PERIOD = "1mo"
HISTORY_INTERVAL = "1d"


def _normalize_timestamp(stamp) -> datetime:
    timestamp = pd.Timestamp(stamp)
    if timestamp.tzinfo is None:
        # 한국 주식 일봉이므로 시간대 정보가 없으면 현지 날짜로 보고 KST로 붙인다
        timestamp = timestamp.tz_localize(KST)
    return timestamp.to_pydatetime()


def closes_from_history(frame) -> List[ClosePoint]:
    if frame is None or frame.empty or "Close" not in frame.columns:
        return []

    points: List[ClosePoint] = []
    for stamp, close in zip(frame.index, frame["Close"]):
        if pd.isna(close):  # 휴장·결측 행은 버린다
            continue
        points.append(ClosePoint(at=_normalize_timestamp(stamp), close=float(close)))
    return points


def fetch_recent_closes(
    ticker: str, ticker_factory: Optional[Callable[[str], object]] = None
) -> List[ClosePoint]:
    factory = ticker_factory or yf.Ticker
    frame = factory(ticker).history(
        period=HISTORY_PERIOD,
        interval=HISTORY_INTERVAL,
        auto_adjust=False,  # 화면에는 보정값이 아니라 실제 종가를 표시한다
    )
    return closes_from_history(frame)
