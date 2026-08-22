"""텔레그램 핸들러 조립과 폴링 실행."""
import asyncio
import logging
from typing import Callable, Dict, Sequence

from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from stockbot.config import MissingTokenError, load_telegram_token
from stockbot.formatter import (
    format_lookup_failure,
    format_quote,
    format_start_guide,
    format_unknown_symbol,
)
from stockbot.quotes import ClosePoint, QuoteUnavailableError, get_quote
from stockbot.symbols import Symbol, find_symbol, load_symbols, symbol_names
from stockbot.yahoo import fetch_recent_closes

logger = logging.getLogger(__name__)


def build_reply(
    text: str,
    table: Dict[str, Symbol],
    fetcher: Callable[[str], Sequence[ClosePoint]],
) -> str:
    symbol = find_symbol(text, table)
    if symbol is None:
        return format_unknown_symbol(text.strip(), symbol_names(table))

    try:
        quote = get_quote(symbol, fetcher)
    except QuoteUnavailableError:
        # 종목코드만 남긴다. 사용자 입력·토큰·내부 예외 문구는 기록하지 않는다.
        logger.warning("가격 조회 실패: %s", symbol.code)
        return format_lookup_failure(symbol)

    return format_quote(quote)


def make_message_handler(table, fetcher):
    async def handle_message(update, context) -> None:
        # 조회가 동기 블로킹이라 이벤트 루프 밖에서 실행한다
        reply = await asyncio.to_thread(build_reply, update.message.text, table, fetcher)
        await update.message.reply_text(reply)

    return handle_message


def make_start_handler(table):
    guide = format_start_guide(symbol_names(table))

    async def handle_start(update, context) -> None:
        await update.message.reply_text(guide)

    return handle_start


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    # httpx는 INFO에서 요청 URL을 남기며 URL 경로에 봇 토큰이 들어간다
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        token = load_telegram_token()
    except MissingTokenError as error:
        raise SystemExit(str(error))

    table = load_symbols()
    application = ApplicationBuilder().token(token).build()
    application.add_handler(CommandHandler("start", make_start_handler(table)))
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            make_message_handler(table, fetch_recent_closes),
        )
    )
    logger.info("봇 폴링을 시작합니다")
    application.run_polling()


if __name__ == "__main__":
    main()
