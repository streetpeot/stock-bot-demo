import json
import re

import pytest

from stockbot.symbols import (
    Symbol,
    find_symbol,
    load_symbols,
    normalize_query,
    symbol_names,
)

EXPECTED_NAMES = [
    "삼성전자", "삼성전자우", "SK하이닉스", "NAVER", "카카오", "현대차", "셀트리온",
]


@pytest.fixture
def table():
    return load_symbols()


def test_normalize_query_strips_spaces_and_uppercases():
    assert normalize_query("  sk 하이닉스 ") == "SK하이닉스"


def test_finds_samsung_electronics(table):
    symbol = find_symbol("삼성전자", table)
    assert symbol == Symbol(name="삼성전자", code="005930", ticker="005930.KS")


def test_preferred_stock_is_a_separate_symbol(table):
    preferred = find_symbol("삼성전자우", table)
    assert preferred.code == "005935"
    assert preferred.ticker == "005935.KS"
    assert preferred.code != find_symbol("삼성전자", table).code


def test_alias_resolves_to_official_symbol(table):
    assert find_symbol("네이버", table).code == "035420"
    assert find_symbol("하이닉스", table).code == "000660"
    assert find_symbol(" sk 하이닉스 ", table).code == "000660"


@pytest.mark.parametrize("query", ["NAVER", "naver", "Naver", " nAvEr "])
def test_english_name_is_case_insensitive(query, table):
    symbol = find_symbol(query, table)
    assert symbol == Symbol(name="NAVER", code="035420", ticker="035420.KS")


def test_unknown_symbol_returns_none(table):
    assert find_symbol("테슬라", table) is None


def test_ambiguous_alias_is_not_registered(table):
    # '삼성'은 삼성전자/삼성전자우 등 여러 종목을 가리킬 수 있어 등록하지 않는다
    assert find_symbol("삼성", table) is None


def test_every_symbol_has_six_digit_code_and_matching_ticker(table):
    for symbol in set(table.values()):
        assert re.fullmatch(r"\d{6}", symbol.code), symbol
        assert symbol.ticker == symbol.code + ".KS", symbol


def test_symbol_names_lists_seven_demo_symbols_in_file_order(table):
    assert symbol_names(table) == EXPECTED_NAMES


DUPLICATE_NAME = [
    {"name": "카카오", "code": "035720", "ticker": "035720.KS", "aliases": []},
    {"name": "카카오", "code": "999999", "ticker": "999999.KS", "aliases": []},
]

DUPLICATE_ALIAS = [
    {"name": "카카오", "code": "035720", "ticker": "035720.KS", "aliases": ["카카오톡"]},
    {"name": "카카오뱅크", "code": "323410", "ticker": "323410.KS", "aliases": ["카카오톡"]},
]


@pytest.mark.parametrize(
    "entries",
    [
        pytest.param(DUPLICATE_NAME, id="duplicate-name"),
        pytest.param(DUPLICATE_ALIAS, id="duplicate-alias"),
    ],
)
def test_duplicate_key_raises_value_error(entries, tmp_path):
    path = tmp_path / "symbols.json"
    path.write_text(json.dumps({"symbols": entries}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_symbols(path)
