"""발표용 종목 매핑 조회."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_SYMBOLS_PATH = Path(__file__).resolve().parent.parent / "data" / "symbols.json"


@dataclass(frozen=True)
class Symbol:
    name: str
    code: str
    ticker: str


def normalize_query(text: str) -> str:
    return "".join(text.split()).upper()


def load_symbols(path: Path = DEFAULT_SYMBOLS_PATH) -> Dict[str, Symbol]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    table: Dict[str, Symbol] = {}
    for entry in raw["symbols"]:
        symbol = Symbol(name=entry["name"], code=entry["code"], ticker=entry["ticker"])
        for key in [entry["name"]] + list(entry.get("aliases", [])):
            normalized = normalize_query(key)
            if normalized in table:
                raise ValueError("중복된 종목 조회 키: " + key)
            table[normalized] = symbol
    return table


def find_symbol(text: str, table: Dict[str, Symbol]) -> Optional[Symbol]:
    return table.get(normalize_query(text))


def symbol_names(table: Dict[str, Symbol]) -> List[str]:
    names: List[str] = []
    for symbol in table.values():
        if symbol.name not in names:
            names.append(symbol.name)
    return names
