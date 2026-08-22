from dataclasses import fields
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from stockbot.quotes import ClosePoint
from stockbot.yahoo import (
    HISTORY_INTERVAL,
    HISTORY_PERIOD,
    closes_from_history,
    fetch_recent_closes,
)

KST = ZoneInfo("Asia/Seoul")


def index_of(*stamps, tz=None):
    return pd.DatetimeIndex([pd.Timestamp(s, tz=tz) for s in stamps])


def seoul_index(*stamps):
    return index_of(*stamps, tz="Asia/Seoul")


def frame_with(index, closes):
    return pd.DataFrame({"Open": [1.0] * len(closes), "Close": closes}, index=index)


class FakeTicker:
    """조회 객체 대체품. 호출 인자를 기록한다. 네트워크에 접속하지 않는다."""

    calls = []

    def __init__(self, ticker):
        self.ticker = ticker

    def history(self, **kwargs):
        FakeTicker.calls.append((self.ticker, kwargs))
        return frame_with(
            seoul_index("2026-08-21 15:30", "2026-08-22 15:30"), [70000.0, 71400.0]
        )


def test_history_request_uses_one_year_of_daily_bars():
    # 최근 1년 최고 종가를 같은 조회 결과로 계산하므로 1년치가 필요하다
    assert (HISTORY_PERIOD, HISTORY_INTERVAL) == ("1y", "1d")


def test_converts_rows_in_order():
    frame = frame_with(
        seoul_index("2026-08-20 15:30", "2026-08-21 15:30", "2026-08-22 15:30"),
        [69000.0, 70000.0, 71400.0],
    )
    result = closes_from_history(frame)
    assert [point.close for point in result] == [69000.0, 70000.0, 71400.0]
    assert [point.at.day for point in result] == [20, 21, 22]


def test_close_values_are_converted_to_float():
    frame = frame_with(seoul_index("2026-08-21 15:30", "2026-08-22 15:30"), [70000, 71400])
    for point in closes_from_history(frame):
        assert isinstance(point.close, float)


def test_seoul_index_keeps_timezone():
    frame = frame_with(seoul_index("2026-08-22 15:30"), [71400.0])
    point = closes_from_history(frame)[0]
    assert point.at.utcoffset() == timedelta(hours=9)
    assert point.at == datetime(2026, 8, 22, 15, 30, tzinfo=KST)


def test_naive_index_is_localized_to_seoul():
    # 시간대 정보가 없으면 한국 주식 일봉의 현지 날짜로 간주한다
    frame = frame_with(index_of("2026-08-22 15:30"), [71400.0])
    point = closes_from_history(frame)[0]
    assert point.at.utcoffset() == timedelta(hours=9)
    assert point.at == datetime(2026, 8, 22, 15, 30, tzinfo=KST)


def test_utc_index_keeps_timezone_and_instant():
    # 이 단계에서는 KST로 바꾸지 않는다. 표시용 변환은 quotes.build_quote의 책임.
    frame = frame_with(index_of("2026-08-22 06:30", tz="UTC"), [71400.0])
    point = closes_from_history(frame)[0]
    assert point.at.utcoffset() == timedelta(0)
    assert point.at == datetime(2026, 8, 22, 6, 30, tzinfo=timezone.utc)


def test_drops_rows_with_missing_close():
    frame = frame_with(
        seoul_index("2026-08-20 15:30", "2026-08-21 15:30", "2026-08-22 15:30"),
        [70000.0, float("nan"), 71400.0],
    )
    assert [point.close for point in closes_from_history(frame)] == [70000.0, 71400.0]


def test_drops_rows_with_none_close():
    index = seoul_index("2026-08-20 15:30", "2026-08-21 15:30", "2026-08-22 15:30")
    frame = pd.DataFrame(
        {"Close": pd.Series([70000.0, None, 71400.0], index=index, dtype=object)},
        index=index,
    )
    assert [point.close for point in closes_from_history(frame)] == [70000.0, 71400.0]


def test_long_holiday_still_yields_two_valid_closes():
    # 조회 구간 안에 연휴로 결측이 길게 이어져도 유효 종가 2개가 순서대로 남는다
    stamps = ["2026-09-{:02d} 15:30".format(day) for day in range(14, 24)]
    closes = [70000.0] + [float("nan")] * 8 + [71400.0]
    result = closes_from_history(frame_with(seoul_index(*stamps), closes))
    assert [point.close for point in result] == [70000.0, 71400.0]
    assert [point.at.day for point in result] == [14, 23]


def test_single_valid_close_returns_one_point():
    # 2개 미만 판단은 quotes.build_quote의 책임이므로 어댑터는 예외를 던지지 않는다
    frame = frame_with(
        seoul_index("2026-08-21 15:30", "2026-08-22 15:30"), [float("nan"), 71400.0]
    )
    result = closes_from_history(frame)
    assert [point.close for point in result] == [71400.0]


def test_none_frame_returns_empty_list():
    assert closes_from_history(None) == []


def test_empty_frame_returns_empty_list():
    assert closes_from_history(pd.DataFrame()) == []


def test_frame_without_close_column_returns_empty_list():
    frame = pd.DataFrame({"Open": [1.0]}, index=seoul_index("2026-08-22 15:30"))
    assert closes_from_history(frame) == []


def test_volume_column_is_ignored():
    index = seoul_index("2026-08-21 15:30", "2026-08-22 15:30")
    frame = pd.DataFrame(
        {"Close": [70000.0, 71400.0], "Volume": [12345678, 87654321]}, index=index
    )
    result = closes_from_history(frame)
    assert [point.close for point in result] == [70000.0, 71400.0]
    assert {field.name for field in fields(ClosePoint)} == {"at", "close"}
    for point in result:
        assert not hasattr(point, "volume")


def test_fetch_recent_closes_uses_injected_ticker_factory():
    FakeTicker.calls = []
    result = fetch_recent_closes("005930.KS", ticker_factory=FakeTicker)
    assert [point.close for point in result] == [70000.0, 71400.0]
    assert FakeTicker.calls == [
        (
            "005930.KS",
            {"period": "1y", "interval": "1d", "auto_adjust": False},
        )
    ]
