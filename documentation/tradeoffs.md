# Design Trade-offs

This document records the practical engineering trade-offs considered for **Task 2** and **Task 4**.

| Decision | Alternative Considered | Why Chosen | Trade-off |
| --- | --- | --- | --- |
| **SQLite (Task 2)** | PostgreSQL / MySQL | Zero-config local file (`sample.db`), supports strict read-only URI mode (`?mode=ro`). | Not suitable for concurrent multi-writer production workloads. |
| **MCP `stdio` transport (Task 2)** | HTTP / SSE transport | Simplest official MCP transport for local evaluation; client spawns server cleanly with no port management. | Spawns a local subprocess per session; remote/multi-user deployments need Streamable HTTP + auth. |
| **Official `mcp` Python SDK 2.x (`MCPServer`)** | Hand-rolled JSON-RPC server | Automatically validates schemas and implements the real MCP spec (`tools/list`, `tools/call`). | Minor dependency footprint (`mcp>=2.0.0`). |
| **AST-based calculator (Task 2)** | Python `eval()` | Eliminates remote code execution risk while supporting full arithmetic expressions. | Doesn't support advanced symbolic math or custom functions unless explicitly added. |
| **OpenAI-compatible `httpx` client (Both)** | Separate provider SDKs (`openai`, `google-genai`, `groq`) | One small, readable client supports Gemini, OpenAI, Groq, and local Ollama without SDK version conflicts. | Slightly less sugar than vendor-specific SDK helpers. |
| **ChromaDB local persistence (Task 4)** | Pinecone / Qdrant / Weaviate | Runs completely locally with no cloud account or API key required; supports cosine distance & metadata filtering. | Single-node local storage; enterprise scale requires distributed vector storage. |
| **`all-MiniLM-L6-v2` local embeddings (Task 4)** | OpenAI `text-embedding-3-small` | Free, fast, private, and works without an API key; pluggable provider lets users switch to OpenAI/Gemini via `.env`. | Lower retrieval quality on highly specialized jargon compared to larger paid embedding models. |
| **`chunk_size=500`, `chunk_overlap=50` (Task 4)** | Fixed huge chunks or tiny 150-char chunks | Keeps complete troubleshooting steps intact while avoiding noisy, diluted embeddings. | Needs tuning if PDFs with large tables or dense technical manuals are added later. |
| **Lightweight FastAPI + HTML/CSS UI (Both)** | CLI-only or React/Next.js SPA | Keeps dependencies minimal and delivers a clean demo UI for interviews while preserving full CLI parity. | No build-step SPA state management or auth layer (intentionally out of scope). |
