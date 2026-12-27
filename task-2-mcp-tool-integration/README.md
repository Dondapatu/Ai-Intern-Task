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

Copy `.env.example` to `.env` (or use the root `.env`) and set `GROQ_API_KEY` for natural-language agent mode. Direct MCP tool testing works even without an API key.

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
- Direct MCP tool outputs, normal and blocked: `sample_outputs/mcp_sample_outputs.json` (regenerate with `python run_samples.py`)
- Live Groq agent runs: `sample_outputs/mcp_agent_sample_outputs.json` (3 natural-language questions with the tools the LLM chose, each tool result, and the final answer)

### Example tool inputs and outputs

Shortened from `mcp_sample_outputs.json`:

| Tool | Input | Output |
| --- | --- | --- |
| `sql_query` | `SELECT complaint_id, equipment_id, issue_description, priority, status FROM maintenance_complaints WHERE priority = 'High'` | `ok: true`, 3 rows (complaints 1, 3, and 5) |
| `read_file` | `maintenance.txt` | `ok: true`, 892 bytes of manual text |
| `downtime_cost` | `hours: 5, cost_per_hour: 2000, currency: INR` | `total_cost: 10000.0` |
| `calculator` | `(5 * 2000) + (3.5 * 1500) + (2 * 1200)` | `result: 17650` |
| `sql_query` | `DROP TABLE maintenance_complaints` | `Blocked: only read-only SELECT queries are allowed.` |
| `read_file` | `../../.env` | `Blocked: path traversal detected for '../../.env'. Access is limited to sample_files/.` |
| `downtime_cost` | `hours: -3, cost_per_hour: 1500` | `hours cannot be negative.` |
| `calculator` | `__import__('os').listdir('.')` | `Unsupported expression element: Call` |

### Example agent run

From `mcp_agent_sample_outputs.json`:

- **Question:** Read maintenance.txt and summarize the conveyor belt inspection procedure.
- **Tools the LLM chose:** `list_files`, then `read_file("maintenance.txt")`
- **Answer:** a 7-step summary starting with power-down and LOTO, including the 10–15 mm belt deflection range and the 150-hour lubrication interval

## Limitations
- The SQL guard checks table names with a regular expression that reads the name after `FROM` or `JOIN`. A comma join can therefore reach SQLite's internal `sqlite_master` table, which exposes schema details. The database is opened read-only and contains only the three allowlisted tables.
- Queries that use a `WITH` clause are blocked when they select from the named subquery, because that name is not on the table allowlist.
- Every request starts a new `server.py` subprocess, which adds latency.
- The agent stops after 5 tool-calling rounds and does not retry when Groq returns an error such as a rate limit.
- The web UI has no login, so it is suitable for local use only.

## Future Improvements
- Replace the regular-expression table check with a SQL parser or SQLite's authorizer callback.
- Reuse one MCP session across web requests.
- Retry Groq calls with backoff on rate limits.
- Move to Streamable HTTP with authentication for remote use.

See [production_improvements.md](../documentation/production_improvements.md) for the full list.
