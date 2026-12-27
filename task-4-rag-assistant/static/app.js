const statusPill = document.getElementById("status-pill");
const kbSummary = document.getElementById("kb-summary");
const sourcesList = document.getElementById("sources-list");
const ingestStatus = document.getElementById("ingest-status");
const askForm = document.getElementById("ask-form");
const ragQuery = document.getElementById("rag-query");
const ragOutput = document.getElementById("rag-output");
const logsAccordion = document.getElementById("logs-accordion");

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderMarkdown(md) {
  const lines = esc(md).split("\n");
  let html = "";
  let listTag = null;

  const fmt = (s) =>
    s
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");

  const closeList = () => {
    if (listTag) {
      html += `</${listTag}>`;
      listTag = null;
    }
  };

  for (const raw of lines) {
    const line = raw.trim();
    if (/^\d+\.\s+/.test(line)) {
      if (listTag !== "ol") { closeList(); html += "<ol>"; listTag = "ol"; }
      html += `<li>${fmt(line.replace(/^\d+\.\s+/, ""))}</li>`;
      continue;
    }
    if (/^[-*]\s+/.test(line)) {
      if (listTag !== "ul") { closeList(); html += "<ul>"; listTag = "ul"; }
      html += `<li>${fmt(line.replace(/^[-*]\s+/, ""))}</li>`;
      continue;
    }
    closeList();
    if (!line) continue;
    html += `<p>${fmt(line)}</p>`;
  }
  closeList();
  return html;
}

document.querySelectorAll(".chip[data-q]").forEach((btn) => {
  btn.addEventListener("click", () => {
    ragQuery.value = btn.dataset.q;
    ragQuery.focus();
  });
});

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    const idx = data.index || {};
    const llm = data.llm || {};

    if (idx.indexed) {
      kbSummary.textContent = `(${idx.sources.length} docs · ${idx.chunk_count} chunks)`;
      sourcesList.innerHTML = idx.sources.map((s) => `<span class="doc-tag">${esc(s)}</span>`).join("");
    } else {
      kbSummary.textContent = "(not indexed yet)";
      sourcesList.innerHTML = '<span class="muted">Click Re-Index Documents to populate ChromaDB.</span>';
    }

    if (llm.configured) {
      statusPill.textContent = `Groq · ${llm.model}`;
      statusPill.className = "status-pill ok";
    } else {
      statusPill.textContent = "API key missing";
      statusPill.className = "status-pill warn";
    }
  } catch {
    statusPill.textContent = "Offline";
    statusPill.className = "status-pill warn";
  }
}

async function loadLogs() {
  const list = document.getElementById("logs-list");
  list.innerHTML = '<div class="loading">Loading retrieval logs...</div>';
  try {
    const res = await fetch("/api/logs?limit=8");
    const data = await res.json();
    const logs = data.logs || [];
    if (!logs.length) {
      list.innerHTML = '<p class="muted">No queries logged yet.</p>';
      return;
    }
    list.innerHTML = logs
      .map((entry) => {
        const refused = Boolean(entry.generation?.refused);
        const topSource = entry.retrieved_chunks?.[0]?.source || "-";
        return `
          <div class="mini-row">
            <span>${esc((entry.query || "").slice(0, 62))} <span class="muted">(${esc(topSource)} · ${entry.best_similarity})</span></span>
            <span class="badge-sm ${refused ? "badge-warn" : "badge-ok"}">${refused ? "REFUSED" : "GROUNDED"}</span>
          </div>`;
      })
      .join("");
  } catch {
    list.innerHTML = '<p class="muted">Unable to load logs.</p>';
  }
}

document.getElementById("ingest-btn").addEventListener("click", async () => {
  const btn = document.getElementById("ingest-btn");
  btn.disabled = true;
  btn.textContent = "Indexing...";
  ingestStatus.textContent = "Chunking and embedding documents into ChromaDB...";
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
    ingestStatus.textContent = `Indexed ${data.chunks_indexed} chunks from ${data.documents_loaded} documents.`;
    loadStatus();
  } catch (err) {
    ingestStatus.textContent = `Error: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Re-Index Documents";
  }
});

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("ask-btn");
  btn.disabled = true;
  btn.textContent = "Searching...";
  ragOutput.classList.remove("hidden");
  ragOutput.innerHTML = '<div class="loading">Retrieving matching chunks and generating grounded answer...</div>';

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: ragQuery.value.trim(),
        top_k: Number(document.getElementById("top-k").value),
        min_similarity: Number(document.getElementById("min-sim").value),
        retrieve_only: document.getElementById("retrieve-only").checked,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      ragOutput.innerHTML = `<div class="result-err">${esc(data.detail || "Query failed")}</div>`;
      return;
    }

    const gen = data.generation || {};
    let answerHtml = "";
    if (gen.refused) {
      answerHtml = `<div class="result-warn">${esc(gen.answer || "Insufficient context — question refused.")}</div>`;
    } else if (gen.answer) {
      answerHtml = `<div class="answer">${renderMarkdown(gen.answer)}</div>`;
    } else {
      answerHtml = `<p class="muted">Retrieve-only mode: skipped Groq answer generation.</p>`;
    }

    const chunksHtml = (data.retrieved_chunks || [])
      .map((c) => {
        const pct = Math.round(c.similarity_score * 100);
        return `
          <div class="chunk-card">
            <div class="chunk-top">
              <span><strong>#${c.rank}</strong> <code>${esc(c.source)}</code></span>
              <span class="badge-sm ${c.above_threshold ? "badge-ok" : "badge-warn"}">similarity ${c.similarity_score}</span>
            </div>
            <div class="score-bar"><div class="score-fill ${c.above_threshold ? "" : "low"}" style="width:${pct}%"></div></div>
            <p class="chunk-text">${esc(c.text)}</p>
          </div>`;
      })
      .join("");

    ragOutput.innerHTML = `
      ${answerHtml}
      <div class="chunks-section">
        <div class="chunks-header">Sources Retrieved (${data.retrieved_chunks.length} · best ${data.best_similarity})</div>
        ${chunksHtml}
      </div>
    `;
    if (logsAccordion.open) loadLogs();
  } catch (err) {
    ragOutput.innerHTML = `<div class="result-err">${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask";
  }
});

logsAccordion.addEventListener("toggle", () => {
  if (logsAccordion.open) loadLogs();
});

loadStatus();
