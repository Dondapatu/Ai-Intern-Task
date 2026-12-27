# OpsFlo AI Developer Intern Assignment

This repository contains my implementation of the **OpsFlo AI Developer Technical Assessment**, fulfilling the mandatory selection structure of **one task from Group 1** and **one task from Group 2**.

## Selected Tasks
- **Group 1 — Task 2:** MCP Server + Tool Integration (`task-2-mcp-tool-integration/`)
- **Group 2 — Task 4:** Retrieval-Based AI Assistant / RAG Basics (`task-4-rag-assistant/`)

Both tasks include:
- Clean, modular Python backends & CLI runners
- A neat, responsive **HTML/CSS/JS web UI** served via FastAPI for easy interactive demos
- Security guards, input validation, and structured JSON audit logs
- Real sample inputs, captured outputs, and automated tests

## Technologies Used
- **Python 3.10+** (tested on Python 3.12.9)
- **Model Context Protocol (MCP)** — official Python `mcp` SDK 2.x (`MCPServer` + `stdio` client)
- **SQLite** — read-only maintenance database (`mode=ro`)
- **LangChain Text Splitters** — `RecursiveCharacterTextSplitter`
- **ChromaDB** — persistent local vector database (cosine distance)
- **Sentence Transformers** — local `all-MiniLM-L6-v2` embeddings (with optional OpenAI/Gemini support)
- **FastAPI + HTML/CSS/JS** — lightweight web UIs for both tasks
- **Provider-agnostic LLM integration (`httpx`)** — supports **Gemini**, **OpenAI**, **Groq**, or local **Ollama**

## Repository Structure

```text
opsflo-ai-developer-assignment/
├── task-2-mcp-tool-integration/
│   ├── server.py              # MCPServer exposing SQL, File, and Calculator tools
│   ├── client.py              # MCP stdio client + dynamic discovery + LLM loop
│   ├── llm_handler.py         # OpenAI-compatible tool-calling client
│   ├── app.py                 # FastAPI backend for Task 2 UI
│   ├── tools/                 # sql_tool.py, file_tool.py, calculator_tool.py
│   ├── database/              # init_db.py + sample.db
│   ├── sample_files/          # Approved maintenance documents
│   ├── templates/ & static/   # HTML/CSS/JS studio UI
│   ├── sample_inputs/         # Normal & security edge-case payloads
│   ├── sample_outputs/        # Captured MCP execution outputs
│   ├── tests/                 # Pytest unit tests for tools & guards
│   ├── requirements.txt
│   └── README.md
│
├── task-4-rag-assistant/
│   ├── main.py                # CLI runner (ingest, ask, retrieve-only, interactive)
│   ├── app.py                 # FastAPI backend for Task 4 UI
│   ├── document_loader.py     # Loads .txt/.md docs with metadata
│   ├── chunking.py            # RecursiveCharacterTextSplitter (500 / 50)
│   ├── embeddings.py          # Local / OpenAI / Gemini embedding providers
│   ├── vector_store.py        # Persistent ChromaDB collection manager
│   ├── retriever.py           # Top-K similarity search + relevance threshold
│   ├── llm_handler.py         # Strict grounding prompt + refusal logic
│   ├── documents/             # 4 distinct maintenance knowledge base files
│   ├── logs/                  # retrieval_logs.json
│   ├── templates/ & static/   # HTML/CSS/JS RAG UI
│   ├── sample_inputs/         # In-domain & out-of-domain test questions
│   ├── sample_outputs/        # Captured retrieval & refusal logs
│   ├── requirements.txt
│   └── README.md
│
├── documentation/
│   ├── assumptions.md
│   ├── tradeoffs.md
│   ├── production_improvements.md
│   └── architecture.md        # Mermaid diagrams for both tasks
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Quick Setup

1. **Clone the repository and create a virtual environment:**
   ```bash
   git clone <your-repo-url>
   cd opsflo-ai-developer-assignment
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables (optional for direct MCP / retrieval tests, required for LLM synthesis):**
   ```bash
   cp .env.example .env
   ```
   Set **one** of:
   - `GEMINI_API_KEY` (Google Gemini)
   - `OPENAI_API_KEY` (OpenAI)
   - `GROQ_API_KEY` (Groq)
   - `LLM_PROVIDER=ollama` (local Ollama server)

   Never commit `.env` files to GitHub.

## How to Run

### Task 2 — MCP Server + Tool Integration
See [task-2-mcp-tool-integration/README.md](task-2-mcp-tool-integration/README.md) for the full MCP explanation, CLI commands, and web UI:
```bash
cd task-2-mcp-tool-integration
python database/init_db.py
python client.py --list-tools
uvicorn app:app --reload --port 8002
# Open http://localhost:8002
```

### Task 4 — Retrieval-Based AI Assistant (RAG)
See [task-4-rag-assistant/README.md](task-4-rag-assistant/README.md) for ingestion, retrieval, and UI commands:
```bash
cd task-4-rag-assistant
python main.py --ingest
python main.py --ask "What should I do if the conveyor belt starts vibrating?"
uvicorn app:app --reload --port 8004
# Open http://localhost:8004
```

## Documentation
- [Assumptions](documentation/assumptions.md)
- [Trade-offs](documentation/tradeoffs.md)
- [Production Improvements](documentation/production_improvements.md)
- [Architecture Diagrams](documentation/architecture.md)
