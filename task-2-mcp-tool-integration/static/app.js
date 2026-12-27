const llmBadge = document.getElementById("llm-badge");
const llmHelper = document.getElementById("llm-helper-text");
const toolsList = document.getElementById("tools-list");
const toolSelect = document.getElementById("tool-select");
const toolArgs = document.getElementById("tool-args");
const directForm = document.getElementById("direct-form");
const directOutput = document.getElementById("direct-output");
const agentForm = document.getElementById("agent-form");
const agentQuery = document.getElementById("agent-query");
const agentOutput = document.getElementById("agent-output");
const logsList = document.getElementById("logs-list");

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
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

// Direct tool presets
document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    toolSelect.value = btn.dataset.tool;
    try {
      const pretty = JSON.stringify(JSON.parse(btn.dataset.args), null, 2);
      toolArgs.value = pretty;
    } catch {
      toolArgs.value = btn.dataset.args;
    }
  });
});

// Agent presets
document.querySelectorAll(".agent-preset").forEach((btn) => {
  btn.addEventListener("click", () => {
    agentQuery.value = btn.dataset.q;
  });
});

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    const llm = data.llm;
    if (llm.configured) {
      llmBadge.textContent = `LLM: ${llm.provider} (${llm.model})`;
      llmBadge.className = "badge badge-ok";
    } else {
      llmBadge.textContent = "LLM not configured (Direct MCP ready)";
      llmBadge.className = "badge badge-warn";
    }
    llmHelper.textContent = llm.message;
  } catch {
    llmBadge.textContent = "Status unavailable";
    llmBadge.className = "badge badge-warn";
  }
}

async function loadTools() {
  toolsList.innerHTML = '<div class="empty-state">Discovering tools via MCP stdio...</div>';
  try {
    const res = await fetch("/api/tools");
    const data = await res.json();
    if (!res.ok || !data.tools) {
      throw new Error(data.detail || "Failed to load tools");
    }

    toolSelect.innerHTML = "";
    toolsList.innerHTML = "";

    data.tools.forEach((tool) => {
      const opt = document.createElement("option");
      opt.value = tool.name;
      opt.textContent = tool.name;
      toolSelect.appendChild(opt);

      const card = document.createElement("div");
      card.className = "tool-item";
      card.innerHTML = `
        <div class="tool-name">${escapeHtml(tool.name)}</div>
        <div class="tool-desc">${escapeHtml(tool.description.trim())}</div>
        <details>
          <summary>View JSON Input Schema</summary>
          <pre class="json-view">${escapeHtml(JSON.stringify(tool.inputSchema, null, 2))}</pre>
        </details>
      `;
      toolsList.appendChild(card);
    });
  } catch (err) {
    toolsList.innerHTML = `<div class="empty-state" style="color:#991b1b;">${escapeHtml(err.message)}</div>`;
  }
}

async function loadLogs() {
  try {
    const res = await fetch("/api/logs?limit=10");
    const data = await res.json();
    const logs = data.logs || [];
    if (!logs.length) {
      logsList.innerHTML = '<div class="empty-state">No executions logged yet.</div>';
      return;
    }

    logsList.innerHTML = logs
      .map((entry) => {
        const label = entry.mode === "llm_agent"
          ? `LLM Agent (${entry.tool_calls?.length || 0} tool call(s))`
          : `Direct Tool: ${entry.tool_name}`;
        const ok = entry.mode === "llm_agent" ? entry.ok : entry.result?.ok !== false && !entry.is_error;
        const badge = ok ? '<span class="output-status status-ok">OK</span>' : '<span class="output-status status-error">BLOCKED / ERROR</span>';
        return `
          <div class="log-entry">
            <div class="log-meta">
              <strong>${escapeHtml(label)}</strong>
              <span>${badge} <small>${escapeHtml(entry.timestamp || "")}</small></span>
            </div>
            <details>
              <summary>Inspect payload</summary>
              <pre class="json-view">${escapeHtml(JSON.stringify(entry, null, 2))}</pre>
            </details>
          </div>
        `;
      })
      .join("");
  } catch {
    logsList.innerHTML = '<div class="empty-state">Unable to load logs.</div>';
  }
}

directForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("run-tool-btn");
  let parsedArgs;
  try {
    parsedArgs = JSON.parse(toolArgs.value || "{}");
  } catch (err) {
    directOutput.classList.remove("hidden");
    directOutput.innerHTML = `<span class="output-status status-error">INVALID JSON</span><div>${escapeHtml(err.message)}</div>`;
    return;
  }

  btn.disabled = true;
  btn.textContent = "Running via MCP...";
  directOutput.classList.remove("hidden");
  directOutput.innerHTML = "Connecting to <code>server.py</code> over stdio...";

  try {
    const res = await fetch("/api/call-tool", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tool_name: toolSelect.value, arguments: parsedArgs }),
    });
    const data = await res.json();
    const ok = res.ok && data.result?.ok !== false && !data.is_error;
    directOutput.innerHTML = `
      <span class="output-status ${ok ? "status-ok" : "status-error"}">${ok ? "MCP CALL SUCCEEDED" : "BLOCKED / ERROR"}</span>
      <pre class="json-view">${escapeHtml(JSON.stringify(data, null, 2))}</pre>
    `;
    loadLogs();
  } catch (err) {
    directOutput.innerHTML = `<span class="output-status status-error">ERROR</span><div>${escapeHtml(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Call MCP Tool";
  }
});

agentForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("run-agent-btn");
  btn.disabled = true;
  btn.textContent = "Thinking & calling tools...";
  agentOutput.classList.remove("hidden");
  agentOutput.innerHTML = "Running MCP + LLM tool-calling loop...";

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: agentQuery.value.trim() }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      agentOutput.innerHTML = `
        <span class="output-status status-error">LLM UNAVAILABLE / ERROR</span>
        <div class="answer-text">${escapeHtml(data.error || data.detail || "Request failed")}</div>
      `;
      return;
    }

    const callsHtml = (data.tool_calls || []).length
      ? `<details open><summary>MCP Tool Calls (${data.tool_calls.length})</summary><pre class="json-view">${escapeHtml(JSON.stringify(data.tool_calls, null, 2))}</pre></details>`
      : `<div class="helper">No MCP tools were required for this response.</div>`;

    agentOutput.innerHTML = `
      <span class="output-status status-ok">AGENT RESPONSE (${escapeHtml(data.provider)} / ${escapeHtml(data.model)})</span>
      <div class="answer-text">${escapeHtml(data.answer)}</div>
      ${callsHtml}
    `;
    loadLogs();
  } catch (err) {
    agentOutput.innerHTML = `<span class="output-status status-error">ERROR</span><div>${escapeHtml(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Agent via MCP";
  }
});

document.getElementById("refresh-tools-btn").addEventListener("click", loadTools);
document.getElementById("refresh-logs-btn").addEventListener("click", loadLogs);

loadStatus();
loadTools();
loadLogs();
