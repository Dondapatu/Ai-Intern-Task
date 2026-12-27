# Task 4 — Retrieval-Based AI Assistant (RAG Basics)

A grounded industrial maintenance Q&A assistant built with **document loading**, **LangChain chunking**, **dense embeddings**, **persistent ChromaDB vector storage**, **Top-K similarity retrieval with threshold gating**, **strict LLM grounding**, **retrieval logging**, and a clean **HTML/CSS/JS web UI**.

## What Is RAG?

**Retrieval-Augmented Generation (RAG)** looks up relevant text first, then asks a language model to answer using only that text. This assistant works in two stages:

1. **Ingestion:** split the documents into chunks, turn each chunk into a vector (an embedding), and store the vectors.
2. **Question answering:** embed the question with the same model, find the closest chunks, and send only those chunks to the LLM with the question.

Answers can cite their source files, the knowledge base can be updated without retraining a model, and questions the documents do not cover can be refused.

## Knowledge Base (`documents/`)
Four distinct maintenance documents cover separate operational topics so retrieval relevance is clearly demonstrable:
1. `maintenance_manual.txt` — Conveyor belt & induction motor maintenance
2. `machine_safety.txt` — Lockout/Tagout (LOTO), PPE, and emergency escalation
3. `troubleshooting.txt` — Symptom-based root causes and corrective actions
4. `preventive_schedule.txt` — Daily, weekly, monthly, 150-hour, and quarterly checks

## Pipeline Configuration & Choices
- **Chunking (`chunking.py`):** `RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=50)` produces 15 chunks. At the earlier size of 500, the pre-repair safety list was split before step 5 and the quarterly checks ranked fifth, outside the Top-3. At 700 both sections stay whole and are retrieved.
- **Embeddings (`embeddings.py`):** Uses local `sentence-transformers/all-MiniLM-L6-v2`. It is small enough to run on a CPU, needs no API key, keeps the documents on the machine, and produces 384-dimension vectors suited to short passages like these. The same model embeds documents and questions, so their vectors are comparable.
- **Vector Database (`vector_store.py`):** Persistent **ChromaDB** collection (`maintenance_documents`) using cosine distance (`hnsw:space: cosine`), giving interpretable similarity scores (`1 - distance`). ChromaDB was chosen because it runs inside the Python process with no server or account, saves the index to disk, and stores source metadata beside each vector for citations.
- **Grounding & Refusal (`retriever.py` + `llm_handler.py`):**
  1. Queries below `min_similarity` (default `0.35`, tuned from sample evaluation where in-domain best scores were `0.45–0.82` and out-of-domain best scores were `0.11–0.26`) are refused immediately with *"Sufficient information is not available in the maintenance knowledge base to answer this question."*
  2. Relevant chunks are passed with strict system instructions telling the LLM to answer **only** from the retrieved context, cite source filenames, and leave out any step it cannot cite.
- **Audit Logging (`logs/retrieval_logs.json`):** Every query records timestamp, question, retrieved chunk IDs/sources/text/scores, relevance flag, and final answer.

## Setup

```bash
cd task-4-rag-assistant
pip install -r requirements.txt
```

Optionally copy `.env.example` to `.env` and add `GROQ_API_KEY` to enable LLM answer synthesis. Ingestion and semantic retrieval work locally without an API key.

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

## Testing

```bash
pytest -v                # 4 tests: loading, chunking, whole-section chunks, refusal (no API key needed)
python run_samples.py    # runs all 10 sample questions and overwrites the saved outputs (needs GROQ_API_KEY)
```

If the index is missing, `run_samples.py` builds it first. After changing the chunk size or any document, run `python main.py --ingest` before testing.

## Sample Inputs & Outputs
- Test questions (in-domain + out-of-domain): `sample_inputs/test_questions.json`
- Captured live outputs: `sample_outputs/rag_sample_outputs.json` (8 in-domain questions answered by Groq, 2 out-of-domain questions refused by the similarity threshold)

| Question | Best similarity | Result |
| --- | --- | --- |
| What safety steps must I follow before repairing any equipment? | 0.4512 | All 5 mandatory steps (machine_safety.txt) |
| What checks are performed during the quarterly preventive maintenance? | 0.5644 | Both quarterly checks (preventive_schedule.txt) |
| Who invented the telephone? | 0.1101 | Refused without calling the LLM |

## Limitations
- The chunk size and threshold were tuned on a small set of questions over four short documents. Both need re-checking if the knowledge base grows.
- Only the Top-3 chunks reach the LLM. In both the safety-steps and quarterly-checks examples, the key section ranks third, so a differently worded question can still miss it.
- Grounding relies on prompt instructions. The LLM can still add a short explanation of its own or cite the wrong file, so check safety-critical answers against the source document.
