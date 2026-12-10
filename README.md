# Asset Inventory MCP Server

[![tests](https://github.com/Leocpsantos/asset-mcp-server/actions/workflows/tests.yml/badge.svg)](https://github.com/Leocpsantos/asset-mcp-server/actions/workflows/tests.yml)

A [Model Context Protocol](https://modelcontextprotocol.io) server that lets an AI assistant (Claude Desktop, Claude Code, any MCP client) answer questions about a fixed-asset inventory in plain language: "How much of the IT equipment is fully depreciated?", "Which write-offs happened in 2025 and why?"

It is the second step of my [asset dashboard project](https://github.com/Leocpsantos/gestao-patrimonial-ia): the dashboard shows the numbers, this server lets an assistant query them. I worked as an asset manager, so the data model and depreciation rules come from real routines.

## Tools

| Tool | What it does |
|---|---|
| `portfolio_summary` | Assets in use, acquisition value, book value, % depreciated, fully depreciated count |
| `search_assets` | Filter by description text, department, category or status (max 100 rows) |
| `get_asset` | One asset by tag number, with straight-line book value |
| `fully_depreciated` | Assets still in use with zero book value, most expensive first |
| `write_offs_by_year` | Write-offs per year with a breakdown by reason |

Resource: `assets://categories` (useful life per category, Receita Federal rates).

## Design decisions

- **Read-only by construction:** the SQLite file is opened with `mode=ro`, so a bug or a prompt-injected request cannot change data. A test checks this.
- **Parameterized SQL only:** user text never reaches the query string. A test sends `'; DROP TABLE ativos; --` as a search.
- **Bounded output:** results are capped at 100 rows so a single call cannot flood the model's context.
- **Clear errors:** bad dates or unknown tags raise `ToolError` with a message the model can act on.
- **Fictional data:** 1,500 generated assets with a fixed seed, created on first run. Point `ASSET_DB` at your own SQLite file with the same schema to use real data.

## Run it

```bash
git clone https://github.com/Leocpsantos/asset-mcp-server.git
cd asset-mcp-server
pip install -e ".[dev]"
python -m pytest -q
asset-mcp          # starts the server over stdio
```

### Use it in Claude Desktop / Claude Code

```json
{
  "mcpServers": {
    "asset-inventory": { "command": "asset-mcp" }
  }
}
```

For Claude Code: `claude mcp add asset-inventory -- asset-mcp`.

## Limits

- Depreciation is straight-line with zero residual value; no revaluation or impairment.
- Demo data only; there is no authentication because the server runs locally over stdio.

## Stack

Python 3.12 · MCP Python SDK · SQLite · pandas · pytest · GitHub Actions
