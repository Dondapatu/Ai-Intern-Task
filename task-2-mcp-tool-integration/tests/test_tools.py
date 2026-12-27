"""Unit tests for OpsFlo Task 2 MCP tool implementations and security guards."""

from __future__ import annotations

import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent.parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from database.init_db import init_database  # noqa: E402
from tools.calculator_tool import calculate, calculate_downtime_cost  # noqa: E402
from tools.file_tool import list_allowed_files, read_maintenance_file  # noqa: E402
from tools.sql_tool import get_database_schema, run_sql_query  # noqa: E402


def setup_module() -> None:
    init_database(reset=True)


def test_sql_select_high_priority() -> None:
    result = run_sql_query("SELECT complaint_id, equipment_id, priority FROM maintenance_complaints WHERE priority = 'High'")
    assert result["ok"] is True
    assert result["row_count"] >= 1
    assert all(row["priority"] == "High" for row in result["rows"])


def test_sql_blocks_drop_table() -> None:
    result = run_sql_query("DROP TABLE maintenance_complaints")
    assert result["ok"] is False
    assert "Blocked" in result["error"]


def test_sql_blocks_multi_statement() -> None:
    result = run_sql_query("SELECT * FROM equipment; DELETE FROM equipment")
    assert result["ok"] is False
    assert "multiple" in result["error"].lower() or "blocked" in result["error"].lower()


def test_sql_blocks_unknown_table() -> None:
    result = run_sql_query("SELECT * FROM sqlite_master")
    assert result["ok"] is False
    assert "not allowed" in result["error"].lower()


def test_database_schema_returns_allowed_tables() -> None:
    schema = get_database_schema()
    assert set(schema["allowed_tables"]) == {"equipment", "maintenance_complaints", "downtime_logs"}


def test_read_allowed_file() -> None:
    result = read_maintenance_file("maintenance.txt")
    assert result["ok"] is True
    assert "Industrial Conveyor Belt" in result["content"]


def test_read_file_blocks_path_traversal() -> None:
    result = read_maintenance_file("../../.env")
    assert result["ok"] is False
    assert "Blocked" in result["error"]


def test_read_file_blocks_absolute_path() -> None:
    result = read_maintenance_file("C:/Windows/System32/drivers/etc/hosts")
    assert result["ok"] is False
    assert "Blocked" in result["error"]


def test_list_allowed_files() -> None:
    result = list_allowed_files()
    names = {item["name"] for item in result["files"]}
    assert "maintenance.txt" in names
    assert "inspection_checklist.txt" in names


def test_calculator_valid_expression() -> None:
    result = calculate("(5 * 2000) + (3.5 * 1500)")
    assert result["ok"] is True
    assert result["result"] == 15250


def test_calculator_blocks_code_injection() -> None:
    result = calculate("__import__('os').system('echo hacked')")
    assert result["ok"] is False


def test_calculator_blocks_division_by_zero() -> None:
    result = calculate("10 / 0")
    assert result["ok"] is False
    assert "zero" in result["error"].lower()


def test_downtime_cost_valid() -> None:
    result = calculate_downtime_cost(5, 2000, "INR")
    assert result["ok"] is True
    assert result["total_cost"] == 10000.0


def test_downtime_cost_rejects_negative() -> None:
    result = calculate_downtime_cost(-2, 2000)
    assert result["ok"] is False
    assert "negative" in result["error"].lower()
