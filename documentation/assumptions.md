# Assumptions

This document captures the key assumptions made while implementing **Task 2 (MCP Server + Tool Integration)** and **Task 4 (Retrieval-Based AI Assistant / RAG)**.

## Task 2 — MCP Server + Tool Integration
1. **Local SQLite database represents the plant database.** The server operates on a predefined, seeded SQLite file (`database/sample.db`) containing `equipment`, `maintenance_complaints`, and `downtime_logs`.
2. **Read-only SQL access is sufficient.** The assessment asks to retrieve maintenance data via an SQL query tool; modifying or dropping records is intentionally disallowed.
3. **File reads are limited to approved documentation.** Only plain-text files (`.txt`, `.md`, `.csv`, `.json`, up to 100 KB) inside `sample_files/` are readable.
4. **Calculator handles numeric maintenance math only.** Expression evaluation is restricted to standard arithmetic operators via Python's AST rather than arbitrary code execution.
5. **Local `stdio` transport is used for MCP.** Because both client and server run locally on the developer's machine for evaluation, `stdio` removes network/TLS setup overhead while preserving the full MCP JSON-RPC protocol (`initialize`, `tools/list`, `tools/call`).
6. **Tool selection relies on LLM tool-calling support.** The configured LLM provider (Gemini, OpenAI, Groq, or Ollama) chooses which tool to call based on each tool's name, description, and JSON schema exposed by the MCP server. Direct tool execution also works without an API key so evaluators can verify MCP communication independently.

## Task 4 — Retrieval-Based AI Assistant (RAG Basics)
1. **Self-created maintenance documents are the source of truth.** The four `.txt` files inside `documents/` cover conveyor/motor maintenance, safety/LOTO procedures, symptom troubleshooting, and preventive schedules.
2. **Document updates trigger re-ingestion.** ChromaDB persists embeddings under `vector_db/`; if files in `documents/` change, running ingestion (`python main.py --ingest` or the UI button) refreshes the index.
3. **Same embedding model is used for indexing and querying.** Changing `LOCAL_EMBEDDING_MODEL` or `EMBEDDING_PROVIDER` requires rebuilding the ChromaDB collection so vector dimensions and semantic spaces stay aligned.
4. **Similarity threshold acts as an initial out-of-domain filter.** Queries with best cosine similarity below `min_similarity` (default `0.35`) are treated as unsupported and refused without asking the LLM to speculate.
5. **Knowledge base scope is intentionally narrow.** Questions outside industrial plant maintenance (e.g., general trivia like *"Who invented the telephone?"*) should return an explicit insufficient-information response rather than hallucinated facts.
