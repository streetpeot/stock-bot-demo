import asyncio
import logging
import re
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from telegram.ext import CommandHandler, MessageHandler, filters

import stockbot.bot as bot
from stockbot.bot import build_reply, main, make_message_handler, make_start_handler
from stockbot.config import MISSING_TOKEN_MESSAGE, MissingTokenError
from stockbot.formatter import format_lookup_failure
from stockbot.quotes import ClosePoint
from stockbot.symbols import find_symbol, load_symbols, symbol_names

KST = ZoneInfo("Asia/Seoul")
TABLE = load_symbols()
NAMES = symbol_names(TABLE)
SAMSUNG = find_symbol("삼성전자", TABLE)

PEAK_DAY = datetime(2026, 3, 2, 15, 30, tzinfo=KST)  # 최근 1년 안의 최고 종가
YESTERDAY = datetime(2026, 8, 21, 15, 30, tzinfo=KST)
TODAY = datetime(2026, 8, 22, 15, 30, tzinfo=KST)

CLOSES = [
    ClosePoint(at=PEAK_DAY, close=84000.0),
    ClosePoint(at=YESTERDAY, close=70000.0),
    ClosePoint(at=TODAY, close=71400.0),
]

EXPECTED_QUOTE = (
    "삼성전자 (005930)\n"
    "최근 확인 가격: 71,400원\n"
    "전일 대비: +2.0%\n"
    "최근 1년 최고 종가 대비: -15.0%\n"
    "\n"
    "가격 기준일: 2026-08-22 (KST)\n"
    "데이터 출처: Yahoo Finance"
)


def make_fetcher(seen=None, closes=None):
    def fetcher(ticker):
        if seen is not None:
            seen.append(ticker)
        return CLOSES if closes is None else closes

    return fetcher


def exploding_fetcher(ticker):
    raise RuntimeError("network down secret-detail")


def short_fetcher(ticker):
    return [ClosePoint(at=TODAY, close=71400.0)]  # 유효 종가 1개 -> QuoteUnavailableError


def fake_update(text):
    return SimpleNamespace(message=SimpleNamespace(text=text, reply_text=AsyncMock()))


# --- A. build_reply: 정상 종목 -----------------------------------------


def test_build_reply_for_known_symbol():
    seen = []
    reply = build_reply("삼성전자", TABLE, make_fetcher(seen))
    assert seen == ["005930.KS"]
    assert reply == EXPECTED_QUOTE


# --- B. build_reply: 별칭과 우선주 --------------------------------------


def test_build_reply_resolves_alias_to_official_symbol():
    seen = []
    reply = build_reply("네이버", TABLE, make_fetcher(seen))
    assert seen == ["035420.KS"]
    assert reply.startswith("NAVER (035420)\n")


def test_build_reply_for_preferred_stock_uses_its_own_ticker():
    seen = []
    reply = build_reply("삼성전자우", TABLE, make_fetcher(seen))
    assert seen == ["005935.KS"]
    assert reply.startswith("삼성전자우 (005935)\n")
    assert "005930" not in reply


# --- C. build_reply: 미등록 종목 ----------------------------------------


def test_build_reply_for_unknown_symbol_skips_fetch():
    seen = []
    reply = build_reply("  테슬라  ", TABLE, make_fetcher(seen))
    assert seen == []  # 조회를 시도하지 않는다
    assert reply == (
        "'테슬라'는 발표용 종목 목록에 없습니다.\n"
        "지원 종목: {}".format(", ".join(NAMES))
    )
    assert re.findall(r"\d+", reply) == []  # 가격·등락률·날짜를 만들어내지 않는다


# --- D. build_reply: 조회 실패 ------------------------------------------


@pytest.mark.parametrize(
    "fetcher",
    [
        pytest.param(exploding_fetcher, id="fetcher-raises"),
        pytest.param(short_fetcher, id="only-one-close"),
    ],
)
def test_build_reply_hides_internal_error_details(fetcher):
    reply = build_reply("삼성전자", TABLE, fetcher)
    assert reply == format_lookup_failure(SAMSUNG)
    for leaked in ("network down", "secret-detail", "유효한 종가", "가격 조회에 실패"):
        assert leaked not in reply


def test_lookup_failure_log_records_only_the_symbol_code(caplog):
    with caplog.at_level(logging.DEBUG, logger="stockbot.bot"):
        build_reply("삼성전자", TABLE, exploding_fetcher)
    assert "005930" in caplog.text
    for leaked in ("network down", "secret-detail", "삼성전자", "TELEGRAM_BOT_TOKEN"):
        assert leaked not in caplog.text


# --- E. make_message_handler --------------------------------------------


def test_message_handler_delegates_build_reply_to_thread(monkeypatch):
    recorded = {}

    async def fake_to_thread(func, *args, **kwargs):
        recorded["func"] = func
        recorded["args"] = args
        return func(*args, **kwargs)

    monkeypatch.setattr(bot.asyncio, "to_thread", fake_to_thread)
    fetcher = make_fetcher()
    update = fake_update("삼성전자")
    asyncio.run(make_message_handler(TABLE, fetcher)(update, None))

    assert recorded["func"] is bot.build_reply
    assert recorded["args"] == ("삼성전자", TABLE, fetcher)
    update.message.reply_text.assert_awaited_once_with(EXPECTED_QUOTE)


def test_message_handler_never_calls_fetcher_on_the_event_loop(monkeypatch):
    async def fake_to_thread(func, *args, **kwargs):
        return "sentinel"  # 일부러 실행하지 않는다

    monkeypatch.setattr(bot.asyncio, "to_thread", fake_to_thread)
    seen = []
    update = fake_update("삼성전자")
    asyncio.run(make_message_handler(TABLE, make_fetcher(seen))(update, None))

    assert seen == []  # to_thread를 우회해 직접 호출하지 않았다
    update.message.reply_text.assert_awaited_once_with("sentinel")


def test_message_handler_replies_once():
    update = fake_update("삼성전자")
    asyncio.run(make_message_handler(TABLE, make_fetcher())(update, None))
    update.message.reply_text.assert_awaited_once_with(EXPECTED_QUOTE)


# --- F. make_start_handler ----------------------------------------------


def test_start_handler_sends_guide_once():
    update = fake_update("/start")
    asyncio.run(make_start_handler(TABLE)(update, None))
    update.message.reply_text.assert_awaited_once()

    guide = update.message.reply_text.await_args.args[0]
    assert guide.startswith("국내 주식 시세 봇입니다.")
    assert "지원 종목: {}".format(", ".join(NAMES)) in guide
    assert guide.endswith("데이터 출처: Yahoo Finance")
    assert "/help" not in guide


# --- G. main: 애플리케이션 조립 ------------------------------------------


class FakeApplication:
    def __init__(self):
        self.handlers = []
        self.run_polling_calls = 0

    def add_handler(self, handler):
        self.handlers.append(handler)

    def run_polling(self, *args, **kwargs):
        self.run_polling_calls += 1


class FakeBuilder:
    latest = None

    def __init__(self):
        self.tokens = []
        self.build_calls = 0
        self.application = FakeApplication()
        FakeBuilder.latest = self

    def token(self, token):
        self.tokens.append(token)
        return self

    def build(self):
        self.build_calls += 1
        return self.application


class ForbiddenBuilder:
    def __init__(self):
        raise AssertionError("토큰이 없는데 ApplicationBuilder가 생성되었습니다")


@pytest.fixture
def wired_main(monkeypatch):
    FakeBuilder.latest = None
    monkeypatch.setattr(bot, "ApplicationBuilder", FakeBuilder)
    monkeypatch.setattr(bot, "load_telegram_token", lambda: "demo-token")
    monkeypatch.setattr(bot, "load_symbols", lambda: TABLE)
    return FakeBuilder


def test_main_builds_application_with_the_loaded_token(wired_main):
    main()
    assert wired_main.latest.tokens == ["demo-token"]
    assert wired_main.latest.build_calls == 1


def test_main_registers_start_command_and_text_message_handlers(wired_main):
    main()
    handlers = wired_main.latest.application.handlers
    assert len(handlers) == 2

    command_handler, message_handler = handlers
    assert isinstance(command_handler, CommandHandler)
    assert command_handler.commands == frozenset({"start"})
    assert "help" not in command_handler.commands

    assert isinstance(message_handler, MessageHandler)
    assert message_handler.filters.name == (filters.TEXT & ~filters.COMMAND).name


def test_main_runs_polling_exactly_once(wired_main):
    main()
    assert wired_main.latest.application.run_polling_calls == 1


def test_main_quiets_httpx_logger(wired_main):
    # httpx는 INFO에서 요청 URL을 남기고 URL 경로에 봇 토큰이 들어간다
    main()
    assert logging.getLogger("httpx").level == logging.WARNING


def test_main_never_logs_the_token(wired_main, caplog):
    with caplog.at_level(logging.DEBUG):
        main()
    assert "demo-token" not in caplog.text


# --- H. main: 토큰 누락 --------------------------------------------------


def test_main_exits_when_token_is_missing(monkeypatch, caplog):
    def missing_token():
        raise MissingTokenError(MISSING_TOKEN_MESSAGE)

    monkeypatch.setattr(bot, "load_telegram_token", missing_token)
    monkeypatch.setattr(bot, "ApplicationBuilder", ForbiddenBuilder)

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(SystemExit) as error:
            main()

    assert str(error.value) == MISSING_TOKEN_MESSAGE
    assert "demo-token" not in caplog.text


# --- I. 범위 고정 --------------------------------------------------------


def test_bot_module_has_no_out_of_scope_terms():
    import inspect

    source = inspect.getsource(bot)
    for term in ("help", "volume", "drawdown", "거래량", "낙폭", "뉴스", "차트",
                 "chat_id", "username", "effective_user"):
        assert term not in source, term


def test_public_api_is_limited_to_the_planned_functions():
    public = {
        name
        for name, value in vars(bot).items()
        if not name.startswith("_")
        and callable(value)
        and getattr(value, "__module__", None) == "stockbot.bot"
    }
    assert public == {"build_reply", "make_message_handler", "make_start_handler", "main"}
