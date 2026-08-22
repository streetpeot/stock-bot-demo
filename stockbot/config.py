"""텔레그램 봇 토큰 로딩. 토큰 값을 로그나 예외 메시지에 담지 않는다.

이 모듈은 print/logging/logger를 쓰지 않는다. 토큰이 흘러나갈 경로를 만들지 않기 위해서다.
"""
import os
from pathlib import Path
from typing import Mapping, Optional

from dotenv import load_dotenv

TOKEN_ENV_NAME = "TELEGRAM_BOT_TOKEN"
DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

MISSING_TOKEN_MESSAGE = "TELEGRAM_BOT_TOKEN이 설정되지 않았습니다. .env 파일을 확인하세요."


class MissingTokenError(RuntimeError):
    """.env에 토큰이 없을 때 발생한다."""


def load_telegram_token(env: Optional[Mapping[str, str]] = None) -> str:
    if env is None:
        # 실행 위치에 좌우되지 않도록 프로젝트 루트의 .env 경로를 명시한다.
        # override=False라서 이미 설정된 셸 환경변수를 .env가 덮어쓰지 않는다.
        load_dotenv(dotenv_path=DEFAULT_ENV_PATH, override=False)
        env = os.environ

    token = (env.get(TOKEN_ENV_NAME) or "").strip()
    if not token:
        # 값이나 Mapping을 메시지에 넣지 않는다
        raise MissingTokenError(MISSING_TOKEN_MESSAGE)
    return token
