import json

import pytest
from mcp import Client

from asset_mcp import db, server
from asset_mcp.generate_data import generate_inventory, write_db


@pytest.fixture(scope="module")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "inv.db"
    write_db(generate_inventory(n=300, seed=1), path)
    return path


@pytest.fixture
async def client(db_path, monkeypatch):
    monkeypatch.setattr(server, "_DB", db_path)
    async with Client(server.mcp) as c:
        yield c


def data(result):
    sc = result.structured_content
    if sc is not None:
        return sc.get("result", sc)
    return json.loads(result.content[0].text)


@pytest.mark.anyio
async def test_lists_expected_tools(client):
    names = {t.name for t in (await client.list_tools()).tools}
    assert {"portfolio_summary", "search_assets", "get_asset", "fully_depreciated", "write_offs_by_year"} <= names


@pytest.mark.anyio
async def test_summary_is_consistent(client):
    s = data(await client.call_tool("portfolio_summary", {}))
    assert s["assets_in_use"] > 0
    assert 0 <= s["book_value"] <= s["acquisition_value"]


@pytest.mark.anyio
async def test_bad_date_is_a_tool_error(client):
    r = await client.call_tool("portfolio_summary", {"ref_date": "not-a-date"})
    assert r.is_error


@pytest.mark.anyio
async def test_search_caps_limit_and_filters(client):
    rows = data(await client.call_tool("search_assets", {"category": "Informática", "limit": 10_000}))
    assert 0 < len(rows) <= db.MAX_LIMIT
    assert all(r["categoria"] == "Informática" for r in rows)


@pytest.mark.anyio
async def test_sql_injection_text_is_harmless(client):
    rows = data(await client.call_tool("search_assets", {"text": "'; DROP TABLE ativos; --"}))
    assert rows == []
    assert data(await client.call_tool("portfolio_summary", {}))["assets_in_use"] > 0


@pytest.mark.anyio
async def test_get_asset_and_missing(client):
    first = data(await client.call_tool("search_assets", {"limit": 1}))[0]
    got = data(await client.call_tool("get_asset", {"tag": first["plaqueta"]}))
    assert got["plaqueta"] == first["plaqueta"] and "book_value" in got
    assert (await client.call_tool("get_asset", {"tag": "nope"})).is_error


@pytest.mark.anyio
async def test_fully_depreciated_have_zero_book_value(client):
    rows = data(await client.call_tool("fully_depreciated", {"limit": 5}))
    assert all(r["book_value"] == 0 and r["status"] != "Baixado" for r in rows)


@pytest.mark.anyio
async def test_write_offs_group_by_year(client):
    years = data(await client.call_tool("write_offs_by_year", {}))
    assert years and all(y["count"] == sum(y["reasons"].values()) for y in years)


def test_connection_is_read_only(db_path):
    con = db.connect(db_path)
    with pytest.raises(Exception):
        con.execute("DELETE FROM ativos")
