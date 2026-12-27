# Task 2 — MCP Server + Tool Integration

This project implements a complete **Model Context Protocol (MCP)** server, dynamic MCP client, LLM tool-calling loop, security guards, automated tests, and a clean HTML/CSS/JS web UI.

## Understanding MCP (Key Concepts)

Think of **MCP** like **USB-C for AI tools** — a standardized protocol separating an AI application (the **client**) from local data/actions (the **server**):

1. **MCP Server (`server.py`):** Uses the official Python `mcp` SDK 2.x (`MCPServer`) to register tools (`sql_query`, `database_schema`, `read_file`, `list_files`, `calculator`, `downtime_cost`). Each tool automatically gets a name, description, and JSON input schema from Python type hints and docstrings.
2. **Transport (`stdio`):** `client.py` launches `server.py` as a subprocess and communicates over standard input/output using JSON-RPC messages — no open network port required locally.
3. **MCP Client (`client.py`):** Runs `session.initialize()`, then calls `session.list_tools()` to **discover** tool names and JSON schemas dynamically at runtime (they are never hardcoded in the client).
4. **LLM Integration (`llm_handler.py`):** MCP itself does *not* decide which tool to call. Our client converts MCP schemas into OpenAI-compatible function schemas and sends them to the LLM. When the LLM responds with `tool_calls`, our client forwards them to `server.py` via `session.call_tool(name, args)`, returns the tool output to the LLM, and presents the final grounded answer.
5. **Security Boundary:** Because the server executes local operations, *every* tool enforces strict guards even if the LLM (or user) submits unsafe inputs.

## Exposed Tools & Security Guards

| Tool | Purpose | Security & Validation |
| --- | --- | --- |
| `sql_query(query)` | Run `SELECT` queries on `sample.db` | Read-only URI (`?mode=ro`), single statement only, blocks `DROP`/`DELETE`/`INSERT`/`UPDATE`/`PRAGMA`, allowlisted tables (`equipment`, `maintenance_complaints`, `downtime_logs`), max 50 rows. |
| `database_schema()` | Inspect allowed tables & columns | Exposes only allowlisted tables. |
| `read_file(file_path)` | Read docs inside `sample_files/` | `Path.resolve()` + `relative_to()` blocks path traversal (`../../.env`) and absolute paths; allowlisted extensions (`.txt`, `.md`, `.csv`, `.json`); max 100 KB. |
| `list_files()` | List approved readable files | Lists only allowed extensions in `sample_files/`. |
| `calculator(expression)` | Evaluate math expressions | Python `ast` allowlist only (no `eval()`), rejects code injection, division by zero, and huge exponents. |
| `downtime_cost(hours, cost_per_hour, currency)` | Compute downtime cost | Rejects negative or non-numeric inputs. |

## Setup

```bash
cd task-2-mcp-tool-integration
pip install -r requirements.txt
python database/init_db.py
```

Copy `.env.example` to `.env` (or use the root `.env`) and set **one** LLM key (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, or `LLM_PROVIDER=ollama`) for natural-language agent mode. Direct MCP tool testing works even without an API key.

## Run via CLI

```bash
# 1. Discover tools live from server.py over MCP stdio
python client.py --list-tools

# 2. Invoke individual tools over MCP (normal & blocked examples)
python client.py --call sql_query --args "{\"query\": \"SELECT * FROM maintenance_complaints WHERE priority = 'High'\"}"
python client.py --call read_file --args "{\"file_path\": \"maintenance.txt\"}"
python client.py --call downtime_cost --args "{\"hours\": 5, \"cost_per_hour\": 2000, \"currency\": \"INR\"}"
python client.py --call sql_query --args "{\"query\": \"DROP TABLE maintenance_complaints\"}"
python client.py --call read_file --args "{\"file_path\": \"../../.env\"}"

# 3. Natural-language query via LLM + MCP (requires .env key)
python client.py --ask "Show all open high priority maintenance complaints."

# 4. Interactive chat mode
python client.py
```

## Run the Web UI (FastAPI + HTML/CSS/JS)

```bash
uvicorn app:app --reload --port 8002
```
Open `http://localhost:8002` to inspect discovered MCP tool schemas, run preset normal/security-blocked tool tests, ask the LLM agent questions, and inspect `logs/mcp_execution_logs.json`.

## Testing & Samples
- Unit tests: `pytest -v`
- Sample inputs: `sample_inputs/test_queries.json`
- Captured MCP execution outputs: `sample_outputs/mcp_sample_outputs.json`
