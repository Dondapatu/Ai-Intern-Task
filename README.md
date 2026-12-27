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
- **Sentence Transformers** — local `all-MiniLM-L6-v2` embeddings (no API key required)
- **FastAPI + HTML/CSS/JS** — lightweight web UIs for both tasks
- **Groq LLM API (`httpx`)** — OpenAI-compatible tool calling & grounded generation (`openai/gpt-oss-120b`)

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
│   ├── sample_outputs/        # Direct MCP tool outputs + live Groq agent runs
│   ├── logs/                  # mcp_execution_logs.json
│   ├── tests/                 # Pytest unit tests for tools & guards
│   ├── requirements.txt
│   └── README.md
│
├── task-4-rag-assistant/
│   ├── main.py                # CLI runner (ingest, ask, retrieve-only, interactive)
│   ├── app.py                 # FastAPI backend for Task 4 UI
│   ├── document_loader.py     # Loads .txt/.md docs with metadata
│   ├── chunking.py            # RecursiveCharacterTextSplitter (700 / 50)
│   ├── embeddings.py          # Local sentence-transformers embeddings (all-MiniLM-L6-v2)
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
   Set your key inside `.env`:
   - `GROQ_API_KEY=your_groq_api_key_here`
   - `GROQ_MODEL=openai/gpt-oss-120b`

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

## Testing

Run each suite from its own task folder (no API key needed):

```bash
cd task-2-mcp-tool-integration
pytest -v        # 14 tests: SQL, file, and calculator tools and their guards

cd ../task-4-rag-assistant
pytest -v        # 4 tests: document loading, chunking, and refusal logic
```

To regenerate the saved sample outputs, run `python run_samples.py` in either task folder. Task 2's script calls the MCP tools directly and needs no key. Task 4's script needs `GROQ_API_KEY` for written answers.

## Sample Inputs & Outputs

These examples are taken from the saved output files.

**Task 2 — natural-language question answered through MCP tools** (`sample_outputs/mcp_agent_sample_outputs.json`)

| | |
| --- | --- |
| Input | *Show all open high priority maintenance complaints and calculate the downtime cost for 5 hours at 2000 INR per hour.* |
| Tools the LLM chose | `sql_query`, then `downtime_cost` |
| Output | Complaints 1 (EQ-102, motor overheating) and 3 (EQ-103, sensor T5 not displaying); total downtime cost ₹10,000 |

**Task 2 — blocked unsafe input** (`sample_outputs/mcp_sample_outputs.json`)

| | |
| --- | --- |
| Input | `sql_query("DROP TABLE maintenance_complaints")` |
| Output | `Blocked: only read-only SELECT queries are allowed.` |

**Task 4 — question the documents can answer** (`sample_outputs/rag_sample_outputs.json`)

| | |
| --- | --- |
| Input | *What checks are performed during the quarterly preventive maintenance?* |
| Output | 500 V megohmmeter insulation-resistance testing on Induction Motor M2 (EQ-102) and CNC Spindle Drive S1 (EQ-105); thermographic imaging of electrical distribution panels to locate hot lugs (preventive_schedule.txt) |

**Task 4 — question outside the documents**

| | |
| --- | --- |
| Input | *Who invented the telephone?* |
| Output | `Sufficient information is not available in the maintenance knowledge base to answer this question.` |

## Documentation
- [Assumptions](documentation/assumptions.md)
- [Trade-offs](documentation/tradeoffs.md)
- [Production Improvements](documentation/production_improvements.md)
- [Architecture Diagrams](documentation/architecture.md)
