"""OpsFlo Task 2 — MCP Server exposing SQL, File Reading, and Calculator tools.

Run directly over stdio (launched automatically by client.py):
    python server.py

What MCP provides here:
- Standard tool discovery (tools/list) with JSON input schemas.
- Standard tool invocation (tools/call) with typed validation.
- Clean separation between the LLM client and sensitive local resources
  (database, filesystem, arithmetic execution).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure sibling imports work regardless of the caller's working directory.
TASK_DIR = Path(__file__).resolve().parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from database.init_db import init_database  # noqa: E402
from tools.calculator_tool import calculate, calculate_downtime_cost  # noqa: E402
from tools.file_tool import list_allowed_files, read_maintenance_file  # noqa: E402
from tools.sql_tool import get_database_schema, run_sql_query  # noqa: E402

# Ensure sample.db exists before serving any SQL queries.
init_database()

mcp = MCPServer("OpsFlo Maintenance Tools")


@mcp.tool()
def sql_query(query: str) -> str:
    """Execute a read-only SELECT query on the industrial maintenance SQLite database.

    Available tables:
    - equipment (equipment_id, name, category, location, status, last_serviced)
      Values: category in ('Electrical', 'Mechanical', 'Sensor'); status in ('Operational', 'Warning', 'Faulty', 'Maintenance')
    - maintenance_complaints (complaint_id, equipment_id, issue_description, issue_category, priority, status, reported_date, reported_by)
      Values: issue_category in ('Electrical', 'Mechanical', 'Sensor'); priority in ('Low', 'Medium', 'High'); status in ('Open', 'In Progress', 'Resolved')
    - downtime_logs (log_id, equipment_id, downtime_hours, cost_per_hour, reason, log_date)

    SQLite string comparisons are case-sensitive: prefer LOWER(col) = 'value' or COLLATE NOCASE when filtering text.
    Only single SELECT queries are permitted. Write/DDL operations are blocked.
    """
    result = run_sql_query(query=query)
    return json.dumps(result, indent=2)


@mcp.tool()
def database_schema() -> str:
    """Return the allowed SQLite table names and column definitions."""
    return json.dumps(get_database_schema(), indent=2)


@mcp.tool()
def read_file(file_path: str) -> str:
    """Read an approved maintenance document from sample_files/.

    Example filenames: 'maintenance.txt', 'inspection_checklist.txt'.
    Path traversal outside sample_files/ is strictly blocked.
    """
    result = read_maintenance_file(file_path=file_path)
    return json.dumps(result, indent=2)


@mcp.tool()
def list_files() -> str:
    """List all approved maintenance files inside sample_files/."""
    return json.dumps(list_allowed_files(), indent=2)


@mcp.tool()
def calculator(expression: str) -> str:
    """Safely evaluate a mathematical expression (e.g. '5 * 2000 + 1500').

    Supports +, -, *, /, //, %, ** and parentheses. Uses AST validation (no eval).
    """
    result = calculate(expression=expression)
    return json.dumps(result, indent=2)


@mcp.tool()
def downtime_cost(hours: float, cost_per_hour: float, currency: str = "INR") -> str:
    """Calculate total equipment downtime cost given downtime hours and hourly cost."""
    result = calculate_downtime_cost(hours=hours, cost_per_hour=cost_per_hour, currency=currency)
    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
