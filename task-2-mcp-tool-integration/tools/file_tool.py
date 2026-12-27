"""Sandboxed file reading tool for the OpsFlo MCP Server.

Security guards enforced here:
1. Restricts all reads to the approved sample_files/ directory.
2. Uses Path.resolve() + relative_to() to block path traversal (e.g. ../../.env).
3. Restricts readable extensions to plain-text files (.txt, .md, .csv, .json).
4. Enforces a maximum file size limit (100 KB).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ALLOWED_DIR = (Path(__file__).resolve().parent.parent / "sample_files").resolve()
ALLOWED_EXTENSIONS = frozenset({".txt", ".md", ".csv", ".json"})
MAX_BYTES = 100 * 1024  # 100 KB


def _resolve_safe_path(filename: str, base_dir: Path = ALLOWED_DIR) -> tuple[bool, Path | str]:
    """Resolve filename strictly inside base_dir, blocking traversal attempts."""
    if not filename or not filename.strip():
        return False, "File path cannot be empty."

    cleaned = filename.strip().replace("\\", "/")
    # Reject absolute paths upfront (e.g. C:/Windows/... or /etc/passwd)
    if Path(cleaned).is_absolute():
        return False, f"Blocked: absolute path '{filename}' is not allowed."

    base = base_dir.resolve()
    candidate = (base / cleaned).resolve()

    try:
        candidate.relative_to(base)
    except ValueError:
        return False, f"Blocked: path traversal detected for '{filename}'. Access is limited to sample_files/."

    if candidate.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False, (
            f"Blocked: file extension '{candidate.suffix}' is not allowed. "
            f"Allowed extensions: {sorted(ALLOWED_EXTENSIONS)}."
        )

    if not candidate.exists() or not candidate.is_file():
        available = [p.name for p in sorted(base.iterdir()) if p.is_file()] if base.exists() else []
        return False, f"File '{filename}' not found in sample_files/. Available files: {available}."

    return True, candidate


def list_allowed_files(base_dir: Path = ALLOWED_DIR) -> dict[str, Any]:
    """List approved files available inside sample_files/."""
    base = base_dir.resolve()
    if not base.exists():
        return {"ok": True, "directory": "sample_files", "files": []}

    files = [
        {"name": p.name, "size_bytes": p.stat().st_size}
        for p in sorted(base.iterdir())
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS
    ]
    return {"ok": True, "directory": "sample_files", "files": files}


def read_maintenance_file(file_path: str, base_dir: Path = ALLOWED_DIR) -> dict[str, Any]:
    """Read an approved text file from sample_files/ safely."""
    is_safe, target_or_error = _resolve_safe_path(file_path, base_dir=base_dir)
    if not is_safe:
        return {"ok": False, "file_path": file_path, "error": str(target_or_error)}

    target = Path(target_or_error)
    size = target.stat().st_size
    if size > MAX_BYTES:
        return {
            "ok": False,
            "file_path": file_path,
            "error": f"Blocked: file size ({size} bytes) exceeds limit ({MAX_BYTES} bytes).",
        }

    content = target.read_text(encoding="utf-8")
    return {
        "ok": True,
        "file_path": target.name,
        "size_bytes": size,
        "content": content,
    }
