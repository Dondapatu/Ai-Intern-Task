"""Safe calculator tool for the OpsFlo MCP Server.

Supports both:
1. Safe arithmetic expression evaluation via Python's AST (never raw eval()).
2. Dedicated maintenance downtime cost calculation with strict validation.
"""

from __future__ import annotations

import ast
import operator
from typing import Any, Callable

# Explicitly allowlisted arithmetic operators only.
_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
MAX_EXPRESSION_LENGTH = 120
MAX_EXPONENT = 100


def _eval_node(node: ast.AST) -> float:
    """Recursively evaluate an AST node containing only safe numeric arithmetic."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)

    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))

    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ZeroDivisionError("Division by zero is not allowed.")
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ValueError(f"Exponent {right} exceeds safe limit ({MAX_EXPONENT}).")
        return _BINARY_OPS[type(node.op)](left, right)

    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def calculate(expression: str) -> dict[str, Any]:
    """Safely evaluate a mathematical expression (e.g. '5 * 2000 + 500')."""
    if not expression or not expression.strip():
        return {"ok": False, "error": "Expression cannot be empty."}

    expr = expression.strip()
    if len(expr) > MAX_EXPRESSION_LENGTH:
        return {"ok": False, "error": f"Expression exceeds max length ({MAX_EXPRESSION_LENGTH})."}

    try:
        parsed = ast.parse(expr, mode="eval")
        value = _eval_node(parsed)
        # Format clean integer results without trailing .0 when exact.
        result: int | float = int(value) if value.is_integer() else round(value, 6)
        return {"ok": True, "expression": expr, "result": result}
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as exc:
        return {"ok": False, "expression": expr, "error": str(exc)}


def calculate_downtime_cost(hours: float, cost_per_hour: float, currency: str = "INR") -> dict[str, Any]:
    """Calculate maintenance downtime cost with validation for negative/invalid values."""
    if not isinstance(hours, (int, float)) or isinstance(hours, bool):
        return {"ok": False, "error": "hours must be a numeric value."}
    if not isinstance(cost_per_hour, (int, float)) or isinstance(cost_per_hour, bool):
        return {"ok": False, "error": "cost_per_hour must be a numeric value."}
    if hours < 0:
        return {"ok": False, "error": "hours cannot be negative."}
    if cost_per_hour < 0:
        return {"ok": False, "error": "cost_per_hour cannot be negative."}

    total = round(float(hours) * float(cost_per_hour), 2)
    return {
        "ok": True,
        "hours": float(hours),
        "cost_per_hour": float(cost_per_hour),
        "currency": currency.strip().upper() or "INR",
        "total_cost": total,
        "formula": f"{hours} * {cost_per_hour} = {total}",
    }
