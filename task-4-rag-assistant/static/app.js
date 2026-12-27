const indexBadge = document.getElementById("index-badge");
const llmBadge = document.getElementById("llm-badge");
const llmHelper = document.getElementById("llm-helper");
const sourcesList = document.getElementById("sources-list");
const ingestStatus = document.getElementById("ingest-status");
const ragOutput = document.getElementById("rag-output");
const logsList = document.getElementById("logs-list");

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("rag-query").value = btn.dataset.q;
  });
});

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    const idx = data.index;
    if (idx.indexed) {
      indexBadge.textContent = `ChromaDB: ${idx.chunk_count} chunks`;
      indexBadge.className = "badge badge-ok";
      sourcesList.innerHTML = idx.sources.map((s) => `<li><code>${escapeHtml(s)}</code></li>`).join("");
    } else {
      indexBadge.textContent = "ChromaDB: not indexed";
      indexBadge.className = "badge badge-warn";
      sourcesList.innerHTML = "<li>Run ingestion to index documents.</li>";
    }

    const llm = data.llm;
    if (llm.configured) {
      llmBadge.textContent = `LLM: ${llm.provider} (${llm.model})`;
      llmBadge.className = "badge badge-ok";
    } else {
      llmBadge.textContent = "LLM not set (Retrieval ready)";
      llmBadge.className = "badge badge-warn";
    }
    llmHelper.textContent = `${llm.message} Embeddings: ${data.embeddings.provider} (${data.embeddings.model}).`;
  } catch {
    indexBadge.textContent = "Status unavailable";
    indexBadge.className = "badge badge-warn";
  }
}

async function loadLogs() {
  try {
    const res = await fetch("/api/logs?limit=10");
    const data = await res.json();
    const logs = data.logs || [];
    if (!logs.length) {
      logsList.innerHTML = '<div class="empty-state">No queries logged yet.</div>';
      return;
    }
    logsList.innerHTML = logs
      .map((entry) => {
        const pill = entry.generation?.refused
          ? '<span class="status-pill status-warn">REFUSED (LOW SIMILARITY)</span>'
          : '<span class="status-pill status-ok">ANSWERED / RETRIEVED</span>';
        return `
          <div class="log-entry">
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
              <strong>${escapeHtml(entry.query)}</strong>
              <span>${pill} <small>best=${entry.best_similarity}</small></span>
            </div>
            <details>
              <summary>Inspect retrieved chunks &amp; metadata</summary>
              <pre class="json-view">${escapeHtml(JSON.stringify(entry, null, 2))}</pre>
            </details>
          </div>
        `;
      })
      .join("");
  } catch {
    logsList.innerHTML = '<div class="empty-state">Failed to load logs.</div>';
  }
}

document.getElementById("ingest-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("ingest-btn");
  btn.disabled = true;
  btn.textContent = "Embedding & indexing...";
  ingestStatus.textContent = "Loading documents, splitting chunks, and storing embeddings in ChromaDB...";
  try {
    const res = await fetch("/api/ingest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chunk_size: Number(document.getElementById("chunk-size").value),
        chunk_overlap: Number(document.getElementById("chunk-overlap").value),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ingestion failed");
    ingestStatus.innerHTML = `Indexed <strong>${data.chunks_indexed}</strong> chunks from <strong>${data.documents_loaded}</strong> documents.`;
    loadStatus();
  } catch (err) {
    ingestStatus.innerHTML = `<span style="color:#991b1b;">${escapeHtml(err.message)}</span>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Ingest / Re-Index Documents";
  }
});

document.getElementById("ask-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("ask-btn");
  btn.disabled = true;
  btn.textContent = "Retrieving & answering...";
  ragOutput.classList.remove("hidden");
  ragOutput.innerHTML = "Searching ChromaDB for matching chunks...";

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: document.getElementById("rag-query").value.trim(),
        top_k: Number(document.getElementById("top-k").value),
        min_similarity: Number(document.getElementById("min-sim").value),
        retrieve_only: document.getElementById("retrieve-only").checked,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Query failed");

    const gen = data.generation || {};
    const statusClass = gen.refused ? "status-warn" : "status-ok";
    const statusLabel = gen.refused
      ? "INSUFFICIENT CONTEXT — REFUSED"
      : `GROUNDED RESULT (${gen.provider})`;

    const answerHtml = gen.answer
      ? `<div class="answer-card">${escapeHtml(gen.answer)}</div>`
      : `<div class="helper">Retrieve-only mode: skipped LLM generation.</div>`;

    const chunksHtml = (data.retrieved_chunks || [])
      .map((c) => {
        const pct = Math.round(c.similarity_score * 100);
        return `
          <div class="chunk-card">
            <div class="chunk-head">
              <span>#${c.rank} · <code>${escapeHtml(c.source)}</code> (${escapeHtml(c.doc_type)})</span>
              <span>similarity=${c.similarity_score} ${c.above_threshold ? "✓" : "(below threshold)"}</span>
            </div>
            <div class="score-bar"><div class="score-fill ${c.above_threshold ? "" : "low"}" style="width:${pct}%"></div></div>
            <p class="chunk-text">${escapeHtml(c.text)}</p>
          </div>
        `;
      })
      .join("");

    ragOutput.innerHTML = `
      <span class="status-pill ${statusClass}">${escapeHtml(statusLabel)}</span>
      ${answerHtml}
      <strong>Retrieved Chunks (${data.retrieved_chunks.length}, best=${data.best_similarity})</strong>
      ${chunksHtml}
    `;
    loadLogs();
  } catch (err) {
    ragOutput.innerHTML = `<span class="status-pill status-error">ERROR</span><div>${escapeHtml(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Search & Answer";
  }
});

document.getElementById("refresh-logs-btn").addEventListener("click", loadLogs);

loadStatus();
loadLogs();
