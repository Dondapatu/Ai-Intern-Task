const statusPill = document.getElementById("status-pill");
const agentForm = document.getElementById("agent-form");
const agentQuery = document.getElementById("agent-query");
const agentOutput = document.getElementById("agent-output");
const toolSelect = document.getElementById("tool-select");
const dynamicFields = document.getElementById("dynamic-fields");
const toolQuickTests = document.getElementById("tool-quick-tests");
const directForm = document.getElementById("direct-form");
const directOutput = document.getElementById("direct-output");
const toolsAccordion = document.getElementById("tools-accordion");
const logsAccordion = document.getElementById("logs-accordion");

let toolsLoaded = false;

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

// Lightweight markdown renderer for clean Groq responses (tables, bold, bullets)
function renderMarkdown(md) {
  const lines = esc(md).split("\n");
  let html = "";
  let inList = false;
  let inTable = false;

  const fmt = (s) =>
    s
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();

    // Markdown table
    if (line.startsWith("|") && line.endsWith("|")) {
      const cells = line.slice(1, -1).split("|").map((c) => c.trim());
      if (cells.every((c) => /^[-:\s]+$/.test(c))) continue;
      if (!inTable) {
        if (inList) { html += "</ul>"; inList = false; }
        html += '<div class="table-wrap"><table><thead><tr>' + cells.map((c) => `<th>${fmt(c)}</th>`).join("") + "</tr></thead><tbody>";
        inTable = true;
      } else {
        html += "<tr>" + cells.map((c) => `<td>${fmt(c)}</td>`).join("") + "</tr>";
      }
      continue;
    }
    if (inTable) { html += "</tbody></table></div>"; inTable = false; }

    // Bullet list
    if (/^[-*]\s+/.test(line)) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${fmt(line.replace(/^[-*]\s+/, ""))}</li>`;
      continue;
    }
    if (inList) { html += "</ul>"; inList = false; }

    if (!line) continue;
    html += `<p>${fmt(line)}</p>`;
  }

  if (inList) html += "</ul>";
  if (inTable) html += "</tbody></table></div>";
  return html;
}

function renderTable(columns, rows) {
  if (!rows || !rows.length) return '<p class="muted">No matching rows found.</p>';
  const cols = columns && columns.length ? columns : Object.keys(rows[0]);
  return `
    <div class="table-wrap">
      <table>
        <thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
        <tbody>
          ${rows.map((r) => `<tr>${cols.map((c) => `<td>${esc(r[c])}</td>`).join("")}</tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// Tabs
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`panel-${btn.dataset.tab}`).classList.add("active");
  });
});

// Ask AI suggestion chips
document.querySelectorAll(".chip[data-q]").forEach((btn) => {
  btn.addEventListener("click", () => {
    agentQuery.value = btn.dataset.q;
    agentQuery.focus();
  });
});

// Dynamic friendly form fields for Direct Tool Testing
const TOOL_CONFIGS = {
  sql_query: {
    render: () => `
      <div>
        <label for="f-query">SQL Query (SELECT only)</label>
        <textarea id="f-query" rows="2">SELECT complaint_id, equipment_id, issue_description, priority, status FROM maintenance_complaints WHERE priority = 'High'</textarea>
      </div>`,
    getArgs: () => ({ query: document.getElementById("f-query").value.trim() }),
    presets: [
      { label: "High priority", apply: () => (document.getElementById("f-query").value = "SELECT complaint_id, equipment_id, issue_description, priority, status FROM maintenance_complaints WHERE priority = 'High'") },
      { label: "All equipment", apply: () => (document.getElementById("f-query").value = "SELECT * FROM equipment") },
      { label: "Try DROP (blocked)", danger: true, apply: () => (document.getElementById("f-query").value = "DROP TABLE maintenance_complaints") },
    ],
  },
  read_file: {
    render: () => `
      <div>
        <label for="f-file">File Name (inside sample_files/)</label>
        <input id="f-file" type="text" value="maintenance.txt" />
      </div>`,
    getArgs: () => ({ file_path: document.getElementById("f-file").value.trim() }),
    presets: [
      { label: "maintenance.txt", apply: () => (document.getElementById("f-file").value = "maintenance.txt") },
      { label: "inspection_checklist.txt", apply: () => (document.getElementById("f-file").value = "inspection_checklist.txt") },
      { label: "Try ../../.env (blocked)", danger: true, apply: () => (document.getElementById("f-file").value = "../../.env") },
    ],
  },
  downtime_cost: {
    render: () => `
      <div class="row-3">
        <div><label for="f-hours">Hours</label><input id="f-hours" type="number" step="0.5" value="5" /></div>
        <div><label for="f-rate">Cost per Hour</label><input id="f-rate" type="number" step="100" value="2000" /></div>
        <div><label for="f-curr">Currency</label><input id="f-curr" type="text" value="INR" /></div>
      </div>`,
    getArgs: () => ({
      hours: Number(document.getElementById("f-hours").value),
      cost_per_hour: Number(document.getElementById("f-rate").value),
      currency: document.getElementById("f-curr").value.trim() || "INR",
    }),
    presets: [
      { label: "5h @ 2000", apply: () => { document.getElementById("f-hours").value = 5; document.getElementById("f-rate").value = 2000; } },
      { label: "Try -3h (blocked)", danger: true, apply: () => { document.getElementById("f-hours").value = -3; document.getElementById("f-rate").value = 1500; } },
    ],
  },
  calculator: {
    render: () => `
      <div>
        <label for="f-expr">Math Expression</label>
        <input id="f-expr" type="text" value="(5 * 2000) + (3.5 * 1500)" />
      </div>`,
    getArgs: () => ({ expression: document.getElementById("f-expr").value.trim() }),
    presets: [
      { label: "Total downtime", apply: () => (document.getElementById("f-expr").value = "(5 * 2000) + (3.5 * 1500) + (2 * 1200)") },
      { label: "Try divide by 0", danger: true, apply: () => (document.getElementById("f-expr").value = "10 / 0") },
      { label: "Try code injection", danger: true, apply: () => (document.getElementById("f-expr").value = "__import__('os').listdir('.')") },
    ],
  },
  database_schema: {
    render: () => `<p class="muted">No input needed — shows all allowed SQLite tables and columns.</p>`,
    getArgs: () => ({}),
    presets: [],
  },
  list_files: {
    render: () => `<p class="muted">No input needed — lists all approved readable files in <code>sample_files/</code>.</p>`,
    getArgs: () => ({}),
    presets: [],
  },
};

function renderToolForm() {
  const cfg = TOOL_CONFIGS[toolSelect.value];
  dynamicFields.innerHTML = cfg.render();
  toolQuickTests.innerHTML = "";
  cfg.presets.forEach((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `chip ${p.danger ? "danger" : ""}`;
    b.textContent = p.label;
    b.addEventListener("click", p.apply);
    toolQuickTests.appendChild(b);
  });
  directOutput.classList.add("hidden");
}

function renderDirectResult(toolName, res) {
  if (res.ok === false) {
    return `<div class="result-err">Blocked / Error: ${esc(res.error)}</div>`;
  }
  if (toolName === "sql_query") {
    return `
      <div class="muted">${res.row_count} row(s) returned from read-only SQLite</div>
      ${renderTable(res.columns, res.rows)}
    `;
  }
  if (toolName === "read_file") {
    return `
      <div class="muted">File: <code>${esc(res.file_path)}</code> (${res.size_bytes} bytes)</div>
      <div class="answer"><pre class="file-view">${esc(res.content)}</pre></div>
    `;
  }
  if (toolName === "downtime_cost") {
    return `
      <div class="result-ok">
        <div class="muted">Total Downtime Cost</div>
        <div class="big-number">${esc(res.currency)} ${Number(res.total_cost).toLocaleString()}</div>
        <div>Formula: <code>${esc(res.formula)}</code></div>
      </div>
    `;
  }
  if (toolName === "calculator") {
    return `
      <div class="result-ok">
        <div class="muted">${esc(res.expression)}</div>
        <div class="big-number">${esc(res.result)}</div>
      </div>
    `;
  }
  if (toolName === "list_files") {
    const rows = (res.files || []).map((f) => ({ file_name: f.name, size_bytes: f.size_bytes }));
    return renderTable(["file_name", "size_bytes"], rows);
  }
  if (toolName === "database_schema") {
    return Object.entries(res.schema || {})
      .map(([table, cols]) => `<strong>${esc(table)}</strong>${renderTable(["column", "type", "nullable"], cols)}`)
      .join("");
  }
  return `<pre class="json">${esc(JSON.stringify(res, null, 2))}</pre>`;
}

// Handlers
toolSelect.addEventListener("change", renderToolForm);

agentForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("run-agent-btn");
  btn.disabled = true;
  btn.textContent = "Thinking...";
  agentOutput.classList.remove("hidden");
  agentOutput.innerHTML = '<div class="loading">Asking Groq and running MCP tools...</div>';

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: agentQuery.value.trim() }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      agentOutput.innerHTML = `<div class="result-err">${esc(data.error || data.detail || "Request failed")}</div>`;
      return;
    }

    const calls = data.tool_calls || [];
    const traceHtml = calls.length
      ? `<details class="trace-details">
           <summary>Used ${calls.length} MCP tool(s): ${esc(calls.map((c) => c.tool_name).join(", "))}</summary>
           <pre class="json">${esc(JSON.stringify(calls, null, 2))}</pre>
         </details>`
      : "";

    agentOutput.innerHTML = `<div class="answer">${renderMarkdown(data.answer)}</div>${traceHtml}`;
    if (logsAccordion.open) loadLogs();
  } catch (err) {
    agentOutput.innerHTML = `<div class="result-err">${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask";
  }
});

directForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("run-tool-btn");
  const toolName = toolSelect.value;
  const args = TOOL_CONFIGS[toolName].getArgs();

  btn.disabled = true;
  btn.textContent = "Running...";
  directOutput.classList.remove("hidden");
  directOutput.innerHTML = '<div class="loading">Calling MCP server over stdio...</div>';

  try {
    const res = await fetch("/api/call-tool", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tool_name: toolName, arguments: args }),
    });
    const data = await res.json();
    if (!res.ok) {
      directOutput.innerHTML = `<div class="result-err">${esc(data.detail || "Tool call failed")}</div>`;
      return;
    }
    directOutput.innerHTML = `
      ${renderDirectResult(toolName, data.result || data)}
      <details class="trace-details">
        <summary>View raw MCP JSON response</summary>
        <pre class="json">${esc(JSON.stringify(data, null, 2))}</pre>
      </details>
    `;
    if (logsAccordion.open) loadLogs();
  } catch (err) {
    directOutput.innerHTML = `<div class="result-err">${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Tool";
  }
});

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    if (data.llm.configured) {
      statusPill.textContent = `Groq · ${data.llm.model}`;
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

async function loadToolsOnce() {
  if (toolsLoaded) return;
  const list = document.getElementById("tools-list");
  list.innerHTML = '<div class="loading">Loading tools from server.py...</div>';
  try {
    const res = await fetch("/api/tools");
    const data = await res.json();
    document.getElementById("tools-count").textContent = `(${data.tool_count})`;
    list.innerHTML = (data.tools || [])
      .map(
        (t) => `
        <div class="mini-row">
          <div>
            <code>${esc(t.name)}</code>
            <span class="muted"> — ${esc((t.description || "").split("\n")[0])}</span>
          </div>
        </div>`
      )
      .join("");
    toolsLoaded = true;
  } catch (err) {
    list.innerHTML = `<div class="result-err">${esc(err.message)}</div>`;
  }
}

async function loadLogs() {
  const list = document.getElementById("logs-list");
  list.innerHTML = '<div class="loading">Loading logs...</div>';
  try {
    const res = await fetch("/api/logs?limit=8");
    const data = await res.json();
    const logs = data.logs || [];
    if (!logs.length) {
      list.innerHTML = '<p class="muted">No executions logged yet.</p>';
      return;
    }
    list.innerHTML = logs
      .map((entry) => {
        const label =
          entry.mode === "llm_agent"
            ? `Ask AI: ${(entry.query || "").slice(0, 55)}`
            : `Tool: ${entry.tool_name}`;
        const ok = entry.mode === "llm_agent" ? entry.ok : entry.result?.ok !== false && !entry.is_error;
        return `
          <div class="mini-row">
            <span>${esc(label)}</span>
            <span class="badge-sm ${ok ? "badge-ok" : "badge-err"}">${ok ? "OK" : "BLOCKED"}</span>
          </div>`;
      })
      .join("");
  } catch {
    list.innerHTML = '<p class="muted">Unable to load logs.</p>';
  }
}

toolsAccordion.addEventListener("toggle", () => {
  if (toolsAccordion.open) loadToolsOnce();
});
logsAccordion.addEventListener("toggle", () => {
  if (logsAccordion.open) loadLogs();
});

renderToolForm();
loadStatus();
