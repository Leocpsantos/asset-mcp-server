"""Read-only access to the inventory SQLite database."""
import os
import sqlite3
from datetime import date
from pathlib import Path

from asset_mcp.depreciation import book_value
from asset_mcp.generate_data import REF_DATE, generate_inventory, write_db

DEFAULT_DB = Path(os.environ.get("ASSET_DB", Path.home() / ".asset-mcp" / "inventory.db"))
MAX_LIMIT = 100


def ensure_db(path: Path = DEFAULT_DB) -> Path:
    """Creates the seeded demo inventory the first time the server runs."""
    if not Path(path).exists():
        write_db(generate_inventory(), Path(path))
    return Path(path)


def connect(path: Path) -> sqlite3.Connection:
    """Opens the database read-only: the server can never change the data."""
    con = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def clamp_limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_LIMIT))


def parse_ref(ref_date: str | None) -> date:
    return date.fromisoformat(ref_date) if ref_date else REF_DATE


def with_book_value(row: sqlite3.Row, life_years: int, ref: date) -> dict:
    d = dict(row)
    acquired = date.fromisoformat(d["data_aquisicao"])
    d["useful_life_years"] = life_years
    d["book_value"] = book_value(d["valor_aquisicao"], acquired, life_years, ref)
    return d
