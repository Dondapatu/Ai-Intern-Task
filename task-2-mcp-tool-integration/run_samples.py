"""Run Task 2 sample inputs through the live MCP stdio client and capture outputs."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from client import _extract_tool_output, connect_mcp_session  # noqa: E402


async def main() -> None:
    inputs_path = TASK_DIR / "sample_inputs" / "test_queries.json"
    output_path = TASK_DIR / "sample_outputs" / "mcp_sample_outputs.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cases = json.loads(inputs_path.read_text(encoding="utf-8"))
    results: dict[str, list[dict]] = {"normal_cases": [], "edge_and_security_cases": []}

    async with connect_mcp_session() as session:
        tools_resp = await session.list_tools()
        discovered_names = [t.name for t in tools_resp.tools]

        for group in ("normal_cases", "edge_and_security_cases"):
            for case in cases[group]:
                raw = await session.call_tool(case["tool_name"], arguments=case["arguments"])
                parsed = _extract_tool_output(raw)
                results[group].append(
                    {
                        "id": case["id"],
                        "tool_name": case["tool_name"],
                        "arguments": case["arguments"],
                        "output": parsed,
                    }
                )

    payload = {"discovered_tools": discovered_names, "results": results}
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {len(results['normal_cases']) + len(results['edge_and_security_cases'])} MCP sample outputs to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
