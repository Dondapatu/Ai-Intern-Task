# Task 4 — Retrieval-Based AI Assistant (RAG Basics)

A grounded industrial maintenance Q&A assistant built with **document loading**, **LangChain chunking**, **dense embeddings**, **persistent ChromaDB vector storage**, **Top-K similarity retrieval with threshold gating**, **strict LLM grounding**, **retrieval logging**, and a clean **HTML/CSS/JS web UI**.

## Knowledge Base (`documents/`)
Four distinct maintenance documents cover separate operational topics so retrieval relevance is clearly demonstrable:
1. `maintenance_manual.txt` — Conveyor belt & induction motor maintenance
2. `machine_safety.txt` — Lockout/Tagout (LOTO), PPE, and emergency escalation
3. `troubleshooting.txt` — Symptom-based root causes and corrective actions
4. `preventive_schedule.txt` — Daily, weekly, monthly, 150-hour, and quarterly checks

## Pipeline Configuration & Choices
- **Chunking (`chunking.py`):** `RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)` preserves paragraph/step boundaries while keeping chunks focused enough for precise Top-K retrieval.
- **Embeddings (`embeddings.py`):** Defaults to local `sentence-transformers/all-MiniLM-L6-v2` (no API key required, private, consistent across ingestion and querying). Switch to OpenAI or Gemini via `EMBEDDING_PROVIDER` in `.env`.
- **Vector Database (`vector_store.py`):** Persistent **ChromaDB** collection (`maintenance_documents`) using cosine distance (`hnsw:space: cosine`), giving interpretable similarity scores (`1 - distance`).
- **Grounding & Refusal (`retriever.py` + `llm_handler.py`):**
  1. Queries below `min_similarity` (default `0.35`, tuned from sample evaluation where in-domain scores were `0.52–0.84` and out-of-domain scores were `0.11–0.30`) are refused immediately with *"Sufficient information is not available in the maintenance knowledge base to answer this question."*
  2. Relevant chunks are passed with strict system instructions telling the LLM to answer **only** from the retrieved context and cite source filenames.
- **Audit Logging (`logs/retrieval_logs.json`):** Every query records timestamp, question, retrieved chunk IDs/sources/text/scores, relevance flag, and final answer.

## Setup

```bash
cd task-4-rag-assistant
pip install -r requirements.txt
```

Optionally copy `.env.example` to `.env` and add `GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, or `LLM_PROVIDER=ollama` to enable LLM answer synthesis. Ingestion and semantic retrieval work locally without an API key.

## Run via CLI

```bash
# 1. Stage 1 — Ingest, chunk, embed, and store documents into ChromaDB
python main.py --ingest

# 2. Check index statistics
python main.py --stats

# 3. Stage 2 — Ask an in-domain question (shows retrieved chunks + score + answer)
python main.py --ask "What should I do if the conveyor belt starts vibrating?"

# 4. Test out-of-domain refusal
python main.py --ask "Who invented the telephone?"

# 5. Inspect retrieval only (skip LLM call)
python main.py --retrieve-only "What safety steps are required before repairs?"

# 6. Interactive mode
python main.py
```

## Run the Web UI (FastAPI + HTML/CSS/JS)

```bash
uvicorn app:app --reload --port 8004
```
Open `http://localhost:8004` to re-index documents with custom chunk settings, test in-domain and out-of-domain queries, visualize similarity score bars for every retrieved chunk, and inspect retrieval logs.

## Sample Inputs & Outputs
- Test questions (in-domain + out-of-domain): `sample_inputs/test_questions.json`
- Captured retrieval outputs: `sample_outputs/rag_sample_outputs.json`
