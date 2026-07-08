/* ─────────────────────────────────────────────────────────────────────────
   LLM Code Analysis — Frontend Dashboard Logic
   ───────────────────────────────────────────────────────────────────────── */

// ── CodeMirror setup ─────────────────────────────────────────────────────
let editor;
let analysisResult = null;
let reportId = null;

document.addEventListener("DOMContentLoaded", () => {
    const ta = document.getElementById("code-editor");
    editor = CodeMirror.fromTextArea(ta, {
        mode: "python",
        theme: "dracula",
        lineNumbers: true,
        indentUnit: 4,
        tabSize: 4,
        indentWithTabs: false,
        lineWrapping: true,
        extraKeys: { Tab: (cm) => cm.replaceSelection("    ") }
    });
    editor.on("change", () => {
        const n = editor.getValue().length;
        document.getElementById("char-count").textContent = `${n.toLocaleString()} chars`;
    });

    // Drag & drop
    const drop = document.getElementById("drop-zone");
    drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("drag-over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("drag-over"));
    drop.addEventListener("drop", e => {
        e.preventDefault(); drop.classList.remove("drag-over");
        const file = e.dataTransfer.files[0];
        if (file) readFile(file);
    });
});

// ── Tab Switching ─────────────────────────────────────────────────────────
function switchTab(tab) {
    ["paste", "upload"].forEach(t => {
        document.getElementById(`pane-${t}`).classList.toggle("active", t === tab);
        document.getElementById(`tab-${t}`).classList.toggle("active", t === tab);
    });
}

// ── File Handling ─────────────────────────────────────────────────────────
function handleFileSelect(input) {
    if (input.files[0]) readFile(input.files[0]);
}

function readFile(file) {
    const reader = new FileReader();
    reader.onload = e => {
        document.getElementById("file-info").style.display = "block";
        document.getElementById("file-info").textContent = `✅ ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
        editor.setValue(e.target.result);
        switchTab("paste");
    };
    reader.readAsText(file);
}

function clearEditor() { editor.setValue(""); }

// ── Load Sample Code ──────────────────────────────────────────────────────
async function loadSample() {
    try {
        const res = await fetch("/api/sample");
        const data = await res.json();
        editor.setValue(data.code);
        switchTab("paste");
    } catch {
        editor.setValue("# Could not load sample code");
    }
}

// ── Progress animation ────────────────────────────────────────────────────
const STEPS = ["step-parse", "step-static", "step-defect", "step-llm", "step-report"];
let stepTimer = null;

function startProgress() {
    const section = document.getElementById("progress-section");
    section.style.display = "block";
    document.getElementById("analyze-btn").disabled = true;
    let idx = 0;
    STEPS.forEach(s => document.getElementById(s).className = "progress-step");
    setProgress(5, "Starting analysis...");

    stepTimer = setInterval(() => {
        if (idx < STEPS.length) {
            if (idx > 0) document.getElementById(STEPS[idx - 1]).classList.add("done");
            document.getElementById(STEPS[idx]).classList.add("active");
            const labels = ["Parsing AST, CFG & PDG...", "Running static rules...", "Predicting defects...", "Querying LLM...", "Building report..."];
            setProgress((idx + 1) / STEPS.length * 85 + 5, labels[idx]);
            idx++;
        }
    }, 800);
}

function finishProgress() {
    clearInterval(stepTimer);
    STEPS.forEach(s => { document.getElementById(s).classList.add("done"); document.getElementById(s).classList.remove("active"); });
    setProgress(100, "Analysis complete! ✅");
    document.getElementById("analyze-btn").disabled = false;
    setTimeout(() => { document.getElementById("progress-section").style.display = "none"; }, 1500);
}

function setProgress(pct, label) {
    document.getElementById("main-progress").style.width = pct + "%";
    document.getElementById("progress-label").textContent = label;
}

// ── Main Analysis ─────────────────────────────────────────────────────────
async function startAnalysis() {
    const code = editor.getValue().trim();
    if (!code) { alert("Please paste or upload Python code first."); return; }

    startProgress();
    document.getElementById("results-panel").style.display = "none";

    const fd = new FormData();
    fd.append("code", code);
    fd.append("filename", "user_code.py");

    try {
        const res = await fetch("/analyze", { method: "POST", body: fd });
        const data = await res.json();
        if (data.error) { alert("Analysis error: " + data.error); finishProgress(); return; }

        analysisResult = data;
        reportId = data.report_id;
        finishProgress();
        renderResults(data);
    } catch (e) {
        alert("Network error: " + e.message);
        finishProgress();
    }
}

// ── Result Rendering ──────────────────────────────────────────────────────
function renderResults(d) {
    const panel = document.getElementById("results-panel");
    panel.style.display = "block";
    panel.scrollIntoView({ behavior: "smooth", block: "start" });

    renderStatsBar(d);
    renderIssues(d.static_findings || []);
    renderDefect(d.defect_prediction, d.fn_predictions || []);
    renderSmells(d.smells || []);
    renderRefactoring(d.refactoring || []);
    renderMetrics(d.ast_data || {});
    renderLLM(d.llm_findings || []);
    renderASTCanvas(d.ast_tree);
}

function renderStatsBar(d) {
    const pred = d.defect_prediction || {};
    const sum = d.static_summary || {};
    const ast = (d.ast_data || {}).summary || {};
    const bar = document.getElementById("stats-bar");
    const rColor = pred.risk_color || "#22c55e";
    bar.innerHTML = `
    <div class="stat-item"><div class="sv" style="color:#3b82f6">${ast.total_lines || 0}</div><div class="sl">LINES OF CODE</div></div>
    <div class="stat-item"><div class="sv" style="color:#ef4444">${sum.errors || 0}</div><div class="sl">ERRORS</div></div>
    <div class="stat-item"><div class="sv" style="color:#f59e0b">${sum.warnings || 0}</div><div class="sl">WARNINGS</div></div>
    <div class="stat-item"><div class="sv" style="color:#a855f7">${(d.smells || []).length}</div><div class="sl">CODE SMELLS</div></div>
    <div class="stat-item"><div class="sv" style="color:${rColor}">${pred.risk_level || "N/A"}</div><div class="sl">DEFECT RISK</div></div>
    <div class="stat-item"><div class="sv" style="color:#06b6d4">${ast.num_functions || 0}</div><div class="sl">FUNCTIONS</div></div>
    <div class="stat-item"><div class="sv" style="color:#818cf8">${ast.num_classes || 0}</div><div class="sl">CLASSES</div></div>
  `;
}

function renderIssues(findings) {
    const el = document.getElementById("tab-issues");
    if (!findings.length) { el.innerHTML = emptyState("🛡", "No static issues found — great code!"); return; }
    el.innerHTML = `<h3 style="margin-bottom:1rem;color:var(--text-muted)">Static Analysis Findings (${findings.length})</h3>` +
        findings.map(f => `
      <div class="finding-card ${f.severity}">
        <div class="finding-top">
          <span class="badge ${f.severity}">${f.severity}</span>
          <span class="line-badge">L${f.line}</span>
          <span class="rule-code">${f.rule_id}</span>
        </div>
        <div class="finding-msg">${escHtml(f.message)}</div>
        ${f.suggestion ? `<div class="finding-sug">${escHtml(f.suggestion)}</div>` : ""}
      </div>`).join("");
}

function renderDefect(pred, fnPreds) {
    if (!pred) { document.getElementById("tab-defect").innerHTML = emptyState("🎯", "No prediction data."); return; }
    const pct = Math.round((pred.probability || 0) * 100);
    const color = pred.risk_color || "#22c55e";
    const factors = (pred.top_risk_factors || []).map(f =>
        `<div class="finding-card WARNING"><div class="finding-top"><span class="badge WARNING">⚠</span><strong>${escHtml(f.factor)}</strong></div>
    <div class="finding-msg">Value: <b>${f.value}</b> &nbsp;|&nbsp; Threshold: ${f.threshold}</div></div>`
    ).join("");

    const fnCards = fnPreds.map(fp =>
        `<div class="fn-card" style="border-left-color:${fp.risk_color || '#22c55e'}">
      <div style="font-weight:600;font-size:0.875rem">${escHtml(fp.function_name)}</div>
      <div style="color:var(--text-muted);font-size:0.8rem">L${fp.line_start}–${fp.line_end}</div>
      <div style="font-size:1.25rem;font-weight:700;color:${fp.risk_color || '#22c55e'};margin-top:0.4rem">${Math.round((fp.probability || 0) * 100)}% <span class="badge ${fp.risk_level}">${fp.risk_level}</span></div>
    </div>`
    ).join("");

    document.getElementById("tab-defect").innerHTML = `
    <div class="risk-gauge">
      <div class="risk-number" style="color:${color}">${pct}%</div>
      <div style="color:var(--text-muted);margin-top:0.25rem">Defect Probability</div>
      <div class="risk-bar-wrap"><div class="risk-fill" id="risk-fill" style="width:0%;background:${color}"></div></div>
      <span class="badge ${pred.risk_level}" style="font-size:1rem;padding:0.35rem 1rem">${pred.risk_level} RISK</span>
    </div>
    ${factors ? `<h4 style="margin-bottom:0.75rem;color:var(--text-muted)">Contributing Risk Factors</h4>${factors}` : ""}
    ${fnCards ? `<h4 style="margin:1.5rem 0 0.75rem;color:var(--text-muted)">Per-Function Risk</h4><div class="fn-grid">${fnCards}</div>` : ""}
  `;
    setTimeout(() => { const el = document.getElementById("risk-fill"); if (el) el.style.width = pct + "%"; }, 200);
}

function renderSmells(smells) {
    const el = document.getElementById("tab-smells");
    if (!smells.length) { el.innerHTML = emptyState("👃", "No code smells detected — clean architecture!"); return; }
    el.innerHTML = `<h3 style="margin-bottom:1rem;color:var(--text-muted)">Code Smells (${smells.length})</h3>` +
        smells.map(s => `
      <div class="smell-card">
        <h4>👃 ${escHtml(s.name)} <span class="badge ${s.severity}">${s.severity}</span></h4>
        <div class="smell-desc">${escHtml(s.description)}</div>
        ${s.element ? `<div style="margin-top:0.4rem;font-size:0.78rem;color:var(--text-dim)">Element: <code style="color:var(--cyan)">${escHtml(s.element)}</code> · Line ${s.line}</div>` : ""}
      </div>`).join("");
}

function renderRefactoring(suggestions) {
    const el = document.getElementById("tab-refactor");
    if (!suggestions.length) { el.innerHTML = emptyState("🔧", "No refactoring suggestions generated."); return; }
    el.innerHTML = `<h3 style="margin-bottom:1rem;color:var(--text-muted)">Refactoring Suggestions (${suggestions.length})</h3>` +
        suggestions.map(s => `
      <div class="refactor-card">
        <h4>🔧 ${escHtml(s.refactoring_name)} <span class="badge ${s.risk_level}">${s.risk_level} risk</span> <small style="color:var(--text-dim)">[${s.source}]</small></h4>
        <p style="font-size:0.875rem;color:var(--text-muted);margin-top:0.25rem">${escHtml(s.explanation)}</p>
        ${s.refactored_code ? `<div class="code-block">${escHtml(s.refactored_code)}</div>` : ""}
      </div>`).join("");
}

function renderMetrics(astData) {
    const sum = astData.summary || {};
    const fns = astData.functions || [];
    const rows = (key, label, arr) => `<tr><td>${label}</td><td class="metric-val">${arr[key] ?? 0}</td></tr>`;

    const summaryRows = [
        ["total_lines", "Total Lines"], ["sloc", "Source Lines"], ["comment_lines", "Comment Lines"],
        ["comment_ratio", "Comment Ratio"], ["num_functions", "Functions"], ["num_classes", "Classes"], ["num_imports", "Imports"]
    ].map(([k, l]) => `<tr><td>${l}</td><td class="metric-val">${sum[k] ?? 0}</td></tr>`).join("");

    const fnRows = fns.slice(0, 15).map(f =>
        `<tr><td><code style="color:var(--cyan)">${escHtml(f.name)}</code></td>
    <td class="metric-val">${f.length}</td>
    <td class="metric-val">${f.num_args}</td>
    <td class="metric-val">${f.max_nesting}</td>
    <td>${f.docstring ? "✅" : "❌"}</td></tr>`
    ).join("");

    document.getElementById("tab-metrics").innerHTML = `
    <div class="metrics-grid">
      <div>
        <h4 style="margin-bottom:1rem;color:var(--text-muted)">File Summary</h4>
        <table class="metrics-table"><thead><tr><th>Metric</th><th>Value</th></tr></thead><tbody>${summaryRows}</tbody></table>
      </div>
      <div>
        <h4 style="margin-bottom:1rem;color:var(--text-muted)">Functions</h4>
        <table class="metrics-table"><thead><tr><th>Name</th><th>Lines</th><th>Args</th><th>Nesting</th><th>Doc</th></tr></thead>
        <tbody>${fnRows || '<tr><td colspan="5" style="color:var(--text-dim)">No functions found</td></tr>'}</tbody></table>
      </div>
    </div>`;
}

function renderLLM(findings) {
    const el = document.getElementById("tab-llm");
    if (!findings.length) { el.innerHTML = emptyState("🤖", "No LLM findings."); return; }
    el.innerHTML = `<h3 style="margin-bottom:1rem;color:var(--text-muted)">LLM Analysis — ${findings.length} Finding(s)</h3>` +
        findings.map(f => `
      <div class="finding-card ${f.severity || 'INFO'}">
        <div class="finding-top">
          <span class="badge ${f.severity || 'INFO'}">${f.severity || 'INFO'}</span>
          ${f.line ? `<span class="line-badge">L${f.line}</span>` : ""}
          <span class="rule-code">${f.rule_id || ''}</span>
          ${f.confidence !== undefined ? `<span style="color:var(--text-dim);font-size:0.75rem">confidence: ${(f.confidence * 100).toFixed(0)}%</span>` : ""}
        </div>
        <div class="finding-msg">${escHtml(f.message)}</div>
        ${f.suggestion ? `<div class="finding-sug">${escHtml(f.suggestion)}</div>` : ""}
      </div>`).join("");
}

function renderASTCanvas(tree) {
    if (!tree) return;
    const canvas = document.getElementById("ast-canvas");
    const ctx = canvas.getContext("2d");
    canvas.width = canvas.offsetWidth; canvas.height = 500;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const MAX_NODES = 80;
    let nodeCount = 0;

    function layoutTree(node, x, y, spread, depth) {
        if (!node || nodeCount > MAX_NODES) return;
        nodeCount++;
        const name = (node.name || "").split("\n")[0].substring(0, 20);
        const children = node.children || [];
        const childX = [];
        const step = spread / Math.max(children.length, 1);
        let cx = x - spread / 2 + step / 2;
        for (const ch of children) {
            childX.push(cx);
            ctx.strokeStyle = "rgba(79,70,229,0.4)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.lineTo(cx, y + 70);
            ctx.stroke();
            layoutTree(ch, cx, y + 70, step * 0.8, depth + 1);
            cx += step;
        }
        // node bubble
        const r = 22;
        ctx.fillStyle = depth === 0 ? "#4f46e5" : depth === 1 ? "#0891b2" : "#1e293b";
        ctx.strokeStyle = depth === 0 ? "#818cf8" : "#334155";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#e2e8f0";
        ctx.font = "9px Inter";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(name.length > 10 ? name.substring(0, 9) + "…" : name, x, y);
    }
    layoutTree(tree, canvas.width / 2, 30, canvas.width * 0.85, 0);
}

// ── Tab control ───────────────────────────────────────────────────────────
function showTab(tabId) {
    document.querySelectorAll(".rtab-pane").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".rtab").forEach(b => b.classList.remove("active"));
    document.getElementById(tabId).classList.add("active");
    // match button
    const map = { "tab-issues": "rtab-issues", "tab-defect": "rtab-defect", "tab-smells": "rtab-smells", "tab-refactor": "rtab-refactor", "tab-metrics": "rtab-metrics", "tab-llm": "rtab-llm", "tab-ast": "rtab-ast" };
    if (map[tabId]) document.getElementById(map[tabId]).classList.add("active");
}

// ── Utilities ─────────────────────────────────────────────────────────────
function escHtml(str) {
    if (!str) return "";
    return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function emptyState(icon, msg) {
    return `<div class="empty-state"><div class="ei">${icon}</div><p>${msg}</p></div>`;
}

function downloadReport() {
    if (!reportId) { alert("Run an analysis first."); return; }
    window.open(`/report/${reportId}`, "_blank");
}
