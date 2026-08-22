from pathlib import Path

import pytest

import stockbot.config as config
from stockbot.config import (
    DEFAULT_ENV_PATH,
    MISSING_TOKEN_MESSAGE,
    TOKEN_ENV_NAME,
    MissingTokenError,
    load_telegram_token,
)


def exploding_load_dotenv(*args, **kwargs):
    raise AssertionError("env를 명시했는데 load_dotenv가 호출되었습니다")


def write_env_file(directory: Path, line: str) -> Path:
    path = directory / ".env"
    path.write_text(line + "\n", encoding="utf-8")
    return path


# --- 상수 ---------------------------------------------------------------


def test_token_env_name_constant():
    assert TOKEN_ENV_NAME == "TELEGRAM_BOT_TOKEN"


def test_default_env_path_is_project_root_dotenv():
    assert DEFAULT_ENV_PATH.name == ".env"
    assert DEFAULT_ENV_PATH.parent == Path(config.__file__).resolve().parent.parent


def test_missing_token_message_is_exact():
    assert MISSING_TOKEN_MESSAGE == (
        "TELEGRAM_BOT_TOKEN이 설정되지 않았습니다. .env 파일을 확인하세요."
    )


# --- 명시적 Mapping -----------------------------------------------------


def test_returns_token_from_mapping():
    assert load_telegram_token({TOKEN_ENV_NAME: "demo-token"}) == "demo-token"


def test_strips_surrounding_whitespace_and_newline():
    assert load_telegram_token({TOKEN_ENV_NAME: "  mapping-token \n"}) == "mapping-token"


@pytest.mark.parametrize(
    "env",
    [
        pytest.param({}, id="key-missing"),
        pytest.param({TOKEN_ENV_NAME: ""}, id="empty-string"),
        pytest.param({TOKEN_ENV_NAME: "   \n\t "}, id="whitespace-only"),
    ],
)
def test_missing_or_blank_token_raises(env):
    with pytest.raises(MissingTokenError) as error:
        load_telegram_token(env)
    assert str(error.value) == MISSING_TOKEN_MESSAGE


def test_error_message_does_not_leak_other_values():
    env = {TOKEN_ENV_NAME: "   ", "OTHER_SECRET": "must-not-appear"}
    with pytest.raises(MissingTokenError) as error:
        load_telegram_token(env)
    message = str(error.value)
    assert "must-not-appear" not in message
    assert "OTHER_SECRET" not in message
    assert str(env) not in message


# --- Mapping 격리 -------------------------------------------------------


def test_mapping_does_not_call_load_dotenv(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", exploding_load_dotenv)
    assert load_telegram_token({TOKEN_ENV_NAME: "mapping-token"}) == "mapping-token"


def test_mapping_ignores_os_environ(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", exploding_load_dotenv)
    monkeypatch.setenv(TOKEN_ENV_NAME, "shell-token")
    assert load_telegram_token({TOKEN_ENV_NAME: "mapping-token"}) == "mapping-token"


# --- 운영 경로 (env=None, 임시 .env만 사용) -----------------------------


def test_loads_token_from_env_file(monkeypatch, tmp_path):
    path = write_env_file(tmp_path, "TELEGRAM_BOT_TOKEN=file-token")
    monkeypatch.setattr(config, "DEFAULT_ENV_PATH", path)
    monkeypatch.delenv(TOKEN_ENV_NAME, raising=False)
    assert load_telegram_token() == "file-token"


def test_env_file_value_is_stripped(monkeypatch, tmp_path):
    path = write_env_file(tmp_path, 'TELEGRAM_BOT_TOKEN="  file-token  "')
    monkeypatch.setattr(config, "DEFAULT_ENV_PATH", path)
    monkeypatch.delenv(TOKEN_ENV_NAME, raising=False)
    assert load_telegram_token() == "file-token"


def test_shell_environment_wins_over_env_file(monkeypatch, tmp_path):
    # override=False이므로 이미 설정된 셸 환경변수를 .env가 덮어쓰지 않는다
    path = write_env_file(tmp_path, "TELEGRAM_BOT_TOKEN=file-token")
    monkeypatch.setattr(config, "DEFAULT_ENV_PATH", path)
    monkeypatch.setenv(TOKEN_ENV_NAME, "shell-token")
    assert load_telegram_token() == "shell-token"


def test_missing_file_and_no_shell_variable_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DEFAULT_ENV_PATH", tmp_path / "absent.env")
    monkeypatch.delenv(TOKEN_ENV_NAME, raising=False)
    with pytest.raises(MissingTokenError) as error:
        load_telegram_token()
    assert str(error.value) == MISSING_TOKEN_MESSAGE
