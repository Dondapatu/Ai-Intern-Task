# Production Improvements

Both tasks are intentionally scoped as clean, understandable assessment prototypes. Moving them into a real industrial plant environment would require the following upgrades.

## Task 2 — MCP Server + Tool Integration
1. **Transport & Authentication:** Migrate from local `stdio` to Streamable HTTP with OAuth 2.1 / mTLS, API keys, and per-user Role-Based Access Control (RBAC).
2. **Database Hardening:** Move from SQLite to PostgreSQL with a dedicated read-only DB role, statement timeouts, query cost limits, and parameterized query templates instead of LLM-generated raw SQL.
3. **Structured Observability:** Emit OpenTelemetry traces, structured audit logs (user ID, tool name, arguments, latency, blocked-attempt alerts), and Prometheus metrics.
4. **Rate Limiting & Circuit Breakers:** Cap tool invocations per session/user and protect downstream DB/file services with timeouts and retries.
5. **Expanded File Tool:** Integrate object storage (S3/GCS) with signed URLs and malware/PII scanning instead of local disk reads.
6. **Persistent MCP Sessions:** Reuse pooled server connections rather than spawning a fresh subprocess per request in the web UI.

## Task 4 — Retrieval-Based AI Assistant (RAG)
1. **Hybrid Retrieval & Reranking:** Combine dense vector search with BM25 lexical search (for exact equipment IDs like `EQ-102` or `ISO VG 220`) followed by a cross-encoder reranker.
2. **Document Parsing & Versioning:** Support PDF/DOCX tables and scanned manuals (OCR), track document versions/hashes, and delete stale chunks when manuals are updated.
3. **Automated RAG Evaluation:** Run continuous evals (RAGAS / golden Q&A sets) measuring context recall, faithfulness, answer relevance, and refusal accuracy on out-of-domain queries.
4. **Strict Citation Verification:** Post-check generated claims against retrieved chunk IDs so unsupported statements are caught even if the LLM slips.
5. **Security & Access Control:** Enforce metadata-level ACLs so technicians only retrieve manuals for equipment and plants they are authorized to access.
6. **Caching & Async Scaling:** Cache frequent query embeddings and move vector indexing to background worker queues with a managed vector DB or `pgvector`.
