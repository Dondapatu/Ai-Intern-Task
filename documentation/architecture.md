# Architecture Documentation

This document diagrams the exact runtime architecture of both implemented tasks.

## Task 2 — MCP Server + Tool Integration

```mermaid
flowchart LR
    U[User CLI / HTML+CSS UI] --> API[FastAPI app.py or CLI client.py]
    API --> CLIENT[MCP ClientSession]
    CLIENT <-->|stdio JSON-RPC| SERVER[MCPServer server.py]
    CLIENT <-->|Schemas + tool_calls| LLM[LLM Provider: Gemini / OpenAI / Groq / Ollama]
    SERVER --> SQL[sql_tool.py — Read-only SQLite]
    SERVER --> FILE[file_tool.py — Sandboxed sample_files/]
    SERVER --> CALC[calculator_tool.py — AST Math + Downtime]
    SQL --> DB[(database/sample.db)]
    FILE --> FILES[(sample_files/*.txt)]
    API --> LOGS[(logs/mcp_execution_logs.json)]
```

### Key Protocol Sequence
1. **Handshake:** `client.py` spawns `server.py` over `stdio` and runs `session.initialize()`.
2. **Discovery:** `client.py` calls `session.list_tools()` to retrieve tool names, descriptions, and JSON input schemas dynamically (zero hardcoding in the client).
3. **Selection:** The client converts MCP tool schemas to OpenAI-compatible function schemas and sends them with the user prompt to the LLM.
4. **Execution:** Whenever the LLM emits `tool_calls`, the client forwards each call to `server.py` via `session.call_tool(name, arguments)`.
5. **Synthesis:** Tool outputs are fed back into the conversation so the LLM generates a grounded final answer, and the full trace is written to `logs/mcp_execution_logs.json`.

---

## Task 4 — Retrieval-Based AI Assistant (RAG)

```mermaid
flowchart TB
    subgraph S1["Stage 1 — Document Ingestion"]
        D["documents/*.txt"] --> L["document_loader.py (Metadata)"]
        L --> C["chunking.py (500 chars / 50 overlap)"]
        C --> E1["embeddings.py (all-MiniLM-L6-v2)"]
        E1 --> VDB[("ChromaDB Persistent Store (cosine)")]
    end

    subgraph S2["Stage 2 — Question Answering"]
        Q["User Question (CLI / UI)"] --> E2["embeddings.py (Same Model)"]
        E2 --> R["retriever.py (Top-K + Min Similarity)"]
        VDB --> R
        R --> G{"best_similarity >= threshold?"}
        G -->|No| REF["Refusal: Insufficient info in KB"]
        G -->|Yes| LLM["llm_handler.py (Strict Grounding Prompt)"]
        LLM --> ANS["Grounded Answer + Citations"]
        REF --> LOG["logs/retrieval_logs.json"]
        ANS --> LOG
    end
```

### Why Two Stages?
- **Stage 1 (Ingestion)** runs only when documents are added or changed. Embeddings are persisted in ChromaDB so queries never re-process raw manuals.
- **Stage 2 (Retrieval + Generation)** embeds only the user's question, compares vectors by cosine similarity, gates low-relevance queries early, and passes only the Top-K retrieved chunks to the LLM.
