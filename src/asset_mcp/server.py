"""MCP server that lets an AI assistant query a fixed-asset inventory.

Tools are read-only, take validated arguments, use parameterized SQL and cap
result sizes. The demo data is fictional and generated from a fixed seed.
"""
from datetime import date

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from asset_mcp import db
from asset_mcp.depreciation import USEFUL_LIFE_YEARS

mcp = MCPServer("asset-inventory")
_DB = None


def _con():
    global _DB
    if _DB is None:
        _DB = db.ensure_db()
    return db.connect(_DB)


def _life(con, category: str) -> int:
    row = con.execute("SELECT vida_util_anos FROM categorias WHERE categoria = ?", (category,)).fetchone()
    return row[0] if row else USEFUL_LIFE_YEARS.get(category, 10)


@mcp.tool()
def portfolio_summary(ref_date: str | None = None) -> dict:
    """Totals for assets still owned: count, acquisition cost, book value and how many are fully depreciated.

    ref_date: ISO date (YYYY-MM-DD) used to compute depreciation. Defaults to the demo reference date.
    """
    try:
        ref = db.parse_ref(ref_date)
    except ValueError:
        raise ToolError("ref_date must be an ISO date, e.g. 2026-11-27")
    with _con() as con:
        rows = con.execute(
            "SELECT a.*, c.vida_util_anos FROM ativos a JOIN categorias c USING (categoria) "
            "WHERE a.status <> 'Baixado' AND a.data_aquisicao <= ?", (ref.isoformat(),)).fetchall()
    assets = [db.with_book_value(r, r["vida_util_anos"], ref) for r in rows]
    cost = sum(a["valor_aquisicao"] for a in assets)
    book = sum(a["book_value"] for a in assets)
    return {
        "reference_date": ref.isoformat(),
        "assets_in_use": len(assets),
        "acquisition_value": round(cost, 2),
        "book_value": round(book, 2),
        "percent_depreciated": round(100 * (1 - book / cost), 1) if cost else 0.0,
        "fully_depreciated_in_use": sum(1 for a in assets if a["book_value"] == 0),
    }


@mcp.tool()
def search_assets(text: str = "", department: str = "", category: str = "", status: str = "", limit: int = 20) -> list[dict]:
    """Search assets by description text and/or exact department, category or status (Ativo, Manutenção, Baixado).

    Returns at most 100 rows, each with its straight-line book value.
    """
    where, params = [], []
    if text:
        where.append("a.descricao LIKE ?")
        params.append(f"%{text}%")
    for col, val in (("setor", department), ("categoria", category), ("status", status)):
        if val:
            where.append(f"a.{col} = ?")
            params.append(val)
    sql = "SELECT a.*, c.vida_util_anos FROM ativos a JOIN categorias c USING (categoria)"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY a.plaqueta LIMIT ?"
    params.append(db.clamp_limit(limit))
    with _con() as con:
        rows = con.execute(sql, params).fetchall()
    return [db.with_book_value(r, r["vida_util_anos"], db.REF_DATE) for r in rows]


@mcp.tool()
def get_asset(tag: str) -> dict:
    """Full record of one asset by its tag number (plaqueta), including book value."""
    with _con() as con:
        row = con.execute(
            "SELECT a.*, c.vida_util_anos FROM ativos a JOIN categorias c USING (categoria) WHERE a.plaqueta = ?",
            (tag,)).fetchone()
    if row is None:
        raise ToolError(f"No asset with tag {tag!r}.")
    return db.with_book_value(row, row["vida_util_anos"], db.REF_DATE)


@mcp.tool()
def fully_depreciated(department: str = "", limit: int = 20) -> list[dict]:
    """Assets still in use whose book value is zero, most expensive first. Optional department filter."""
    sql = ("SELECT a.*, c.vida_util_anos FROM ativos a JOIN categorias c USING (categoria) "
           "WHERE a.status <> 'Baixado'")
    params: list = []
    if department:
        sql += " AND a.setor = ?"
        params.append(department)
    with _con() as con:
        rows = con.execute(sql + " ORDER BY a.valor_aquisicao DESC", params).fetchall()
    out = [db.with_book_value(r, r["vida_util_anos"], db.REF_DATE) for r in rows]
    return [a for a in out if a["book_value"] == 0][: db.clamp_limit(limit)]


@mcp.tool()
def write_offs_by_year() -> list[dict]:
    """Number and acquisition value of write-offs (baixas) per year, with the most common reason."""
    with _con() as con:
        rows = con.execute(
            "SELECT substr(data_baixa, 1, 4) AS year, motivo_baixa AS reason, COUNT(*) AS n, "
            "SUM(valor_aquisicao) AS value FROM ativos WHERE status = 'Baixado' GROUP BY year, reason").fetchall()
    years: dict[str, dict] = {}
    for r in rows:
        y = years.setdefault(r["year"], {"year": r["year"], "count": 0, "acquisition_value": 0.0, "reasons": {}})
        y["count"] += r["n"]
        y["acquisition_value"] = round(y["acquisition_value"] + r["value"], 2)
        y["reasons"][r["reason"]] = r["n"]
    return [years[k] for k in sorted(years)]


@mcp.resource("assets://categories")
def categories() -> str:
    """Asset categories with their useful life in years (Receita Federal rates)."""
    return "\n".join(f"{c}: {y} years" for c, y in USEFUL_LIFE_YEARS.items())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
