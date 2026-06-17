/* =========================================================================
   Huddle - frontend logic
   ========================================================================= */

const els = {
  input:      document.getElementById("transcript-input"),
  viewWrap:   document.getElementById("transcript-view-wrap"),
  sampleRow:  document.getElementById("sample-row"),
  analyzeBtn: document.getElementById("analyze-btn"),
  editBtn:    document.getElementById("edit-btn"),
  charcount:  document.getElementById("charcount"),
  results:    document.getElementById("results"),
  badge:      document.getElementById("provider-badge"),
};

let currentTranscript = "";

/* ---- Provider badge ---------------------------------------------------- */
fetch("/health")
  .then((r) => r.json())
  .then((d) => {
    els.badge.textContent = d.demo_mode ? "demo mode" : "live · agents on";
  })
  .catch(() => (els.badge.textContent = "offline"));

/* ---- Samples ----------------------------------------------------------- */
fetch("/api/samples")
  .then((r) => r.json())
  .then((samples) => {
    Object.entries(samples).forEach(([key, s]) => {
      const b = document.createElement("button");
      b.className = "chip-btn";
      b.textContent = s.label;
      b.onclick = () => {
        showEditor();
        els.input.value = s.text;
        updateCharcount();
      };
      els.sampleRow.appendChild(b);
    });
  });

/* ---- Char count -------------------------------------------------------- */
function updateCharcount() {
  els.charcount.textContent = `${els.input.value.length} characters`;
}
els.input.addEventListener("input", updateCharcount);

/* ---- Toggle editor / read-only transcript ------------------------------ */
function showEditor() {
  els.input.style.display = "";
  els.viewWrap.style.display = "none";
  els.editBtn.style.display = "none";
}

function showTranscriptView(text) {
  currentTranscript = text;
  els.viewWrap.innerHTML = "";
  const view = document.createElement("div");
  view.className = "transcript-view";
  text.split("\n").forEach((line, i) => {
    const div = document.createElement("div");
    div.className = "tline";
    div.dataset.idx = i;
    div.textContent = line || "\u00a0";
    view.appendChild(div);
  });
  els.viewWrap.appendChild(view);
  els.input.style.display = "none";
  els.viewWrap.style.display = "";
  els.editBtn.style.display = "";
}

els.editBtn.onclick = showEditor;

/* ---- Source grounding -------------------------------------------------- */
function normalize(s) {
  return (s || "").toLowerCase().replace(/\s+/g, " ").trim();
}

function groundTo(quote) {
  const lines = els.viewWrap.querySelectorAll(".tline");
  lines.forEach((l) => l.classList.remove("is-grounded"));
  if (!quote) return;
  const q = normalize(quote);
  let target = null;
  lines.forEach((l) => {
    if (!target && normalize(l.textContent).includes(q)) target = l;
  });
  // Fallback: match on a distinctive fragment if the full quote isn't a substring.
  if (!target && q.length > 12) {
    const frag = q.slice(0, Math.floor(q.length * 0.6));
    lines.forEach((l) => {
      if (!target && normalize(l.textContent).includes(frag)) target = l;
    });
  }
  if (target) {
    target.classList.add("is-grounded");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

/* ---- Analyze ----------------------------------------------------------- */
els.analyzeBtn.onclick = async () => {
  const text = els.input.style.display === "none" ? currentTranscript : els.input.value.trim();
  if (text.length < 30) {
    renderError("Paste a bit more conversation — at least a few lines.");
    return;
  }

  els.analyzeBtn.disabled = true;
  els.analyzeBtn.textContent = "Analyzing…";
  els.results.innerHTML = `
    <div class="loading">
      <div class="spinner"></div>
      <div>Analyst agent reading the conversation, Editor agent drafting the recap…</div>
    </div>`;

  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation: text }),
    });
    const data = await res.json();
    if (!res.ok) {
      renderError(data.error || "Something went wrong.");
    } else {
      showTranscriptView(text);
      renderResults(data);
    }
  } catch (e) {
    renderError("Couldn't reach the server. Is the app running?");
  } finally {
    els.analyzeBtn.disabled = false;
    els.analyzeBtn.textContent = "Analyze";
  }
};

function renderError(msg) {
  els.results.innerHTML = `<div class="error-box">${escapeHtml(msg)}</div>`;
}

/* ---- Render results ---------------------------------------------------- */
function renderResults(d) {
  const ai = d.action_items || [];
  const dec = d.decisions || [];
  const oq = d.open_questions || [];
  const le = d.loose_ends || [];

  const gapsHtml = (d.gaps_flagged && d.gaps_flagged.length)
    ? `<div class="gaps">
         <h3>⚠ Before this moves — resolve these</h3>
         <ul>${d.gaps_flagged.map((g) => `<li>${escapeHtml(g)}</li>`).join("")}</ul>
       </div>`
    : "";

  els.results.innerHTML = `
    <div class="summary">
      <p>${escapeHtml(d.summary || "")}</p>
      <div class="counts">
        <span class="count"><b>${ai.length}</b> action items</span>
        <span class="count"><b>${dec.length}</b> decisions</span>
        <span class="count"><b>${oq.length}</b> open questions</span>
        <span class="count count--signal"><b>${le.length}</b> loose ends</span>
      </div>
    </div>
    ${gapsHtml}
    <div class="tabs" id="tabs">
      <button class="tab is-active" data-tab="actions">Actions <span class="badge">${ai.length}</span></button>
      <button class="tab" data-tab="decisions">Decisions <span class="badge">${dec.length}</span></button>
      <button class="tab" data-tab="questions">Open Qs <span class="badge">${oq.length}</span></button>
      <button class="tab" data-tab="loose">Loose ends <span class="badge">${le.length}</span></button>
      <button class="tab" data-tab="followup">Follow-up</button>
    </div>
    <div class="tabpanel is-active" data-panel="actions">${renderActions(ai)}</div>
    <div class="tabpanel" data-panel="decisions">${renderDecisions(dec)}</div>
    <div class="tabpanel" data-panel="questions">${renderQuestions(oq)}</div>
    <div class="tabpanel" data-panel="loose">${renderLoose(le)}</div>
    <div class="tabpanel" data-panel="followup">${renderFollowup(d.follow_up_message)}</div>
  `;

  wireTabs();
  wireGrounding();
  wireCopy();
}

function renderActions(items) {
  if (!items.length) return `<p class="empty-note">No action items detected.</p>`;
  return items.map((it) => {
    const owner = it.owner
      ? `<span class="tag tag--owner"><span class="k">owner</span>${escapeHtml(it.owner)}</span>`
      : `<span class="tag tag--unassigned"><span class="k">owner</span>unassigned</span>`;
    const due = it.due
      ? `<span class="tag tag--due"><span class="k">due</span>${escapeHtml(it.due)}</span>`
      : `<span class="tag tag--nodate"><span class="k">due</span>not set</span>`;
    const p = (it.priority || "medium").toLowerCase();
    return `
      <div class="item" data-quote="${escapeAttr(it.source_quote)}">
        <p class="item__title">${escapeHtml(it.task)}</p>
        <div class="item__meta">
          ${owner}${due}
          <span class="tag tag--p-${p}"><span class="k">priority</span>${p}</span>
        </div>
      </div>`;
  }).join("");
}

function renderDecisions(items) {
  if (!items.length) return `<p class="empty-note">No decisions were settled in this conversation.</p>`;
  return items.map((it) => `
    <div class="item item--decision" data-quote="${escapeAttr(it.source_quote)}">
      <p class="item__title">${escapeHtml(it.decision)}</p>
    </div>`).join("");
}

function renderQuestions(items) {
  if (!items.length) return `<p class="empty-note">No unresolved questions detected.</p>`;
  return items.map((it) => `
    <div class="item" data-quote="${escapeAttr(it.source_quote)}">
      <p class="item__title">${escapeHtml(it.question)}</p>
    </div>`).join("");
}

function renderLoose(items) {
  if (!items.length) return `<p class="empty-note">Nothing slipping through the cracks. Rare, but it happens.</p>`;
  return items.map((it) => `
    <div class="item item--loose" data-quote="${escapeAttr(it.source_quote)}">
      <p class="item__title">${escapeHtml(it.item)}</p>
      <p class="item__risk">${escapeHtml(it.risk)}</p>
    </div>`).join("");
}

function renderFollowup(msg) {
  if (!msg) return `<p class="empty-note">No follow-up draft available.</p>`;
  return `
    <div class="followup">
      <div class="followup__bar">
        <span>Ready to send</span>
        <button class="copy-btn" id="copy-followup">Copy</button>
      </div>
      <div class="followup__body" id="followup-body">${escapeHtml(msg)}</div>
    </div>`;
}

/* ---- Wiring ------------------------------------------------------------ */
function wireTabs() {
  const tabs = els.results.querySelectorAll(".tab");
  tabs.forEach((t) => {
    t.onclick = () => {
      tabs.forEach((x) => x.classList.remove("is-active"));
      t.classList.add("is-active");
      els.results.querySelectorAll(".tabpanel").forEach((p) => {
        p.classList.toggle("is-active", p.dataset.panel === t.dataset.tab);
      });
    };
  });
}

function wireGrounding() {
  els.results.querySelectorAll(".item").forEach((item) => {
    item.onclick = () => groundTo(item.dataset.quote);
  });
}

function wireCopy() {
  const btn = document.getElementById("copy-followup");
  if (!btn) return;
  btn.onclick = () => {
    const text = document.getElementById("followup-body").textContent;
    navigator.clipboard.writeText(text).then(() => {
      btn.textContent = "Copied ✓";
      setTimeout(() => (btn.textContent = "Copy"), 1600);
    });
  };
}

/* ---- Escaping ---------------------------------------------------------- */
function escapeHtml(s) {
  return (s || "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function escapeAttr(s) {
  return escapeHtml(s).replace(/\n/g, " ");
}

updateCharcount();

/* ===== Mode switch + Team memory ======================================== */
const analyzeView = document.getElementById("analyze-view");
const memoryView = document.getElementById("memory-view");
const modeBtns = document.querySelectorAll(".mode-btn");
let memoryLoaded = false;

modeBtns.forEach((b) => {
  b.onclick = () => {
    modeBtns.forEach((x) => x.classList.remove("is-active"));
    b.classList.add("is-active");
    const memory = b.dataset.mode === "memory";
    analyzeView.style.display = memory ? "none" : "";
    memoryView.style.display = memory ? "" : "none";
    if (memory && !memoryLoaded) loadMemoryList();
  };
});

const SUGGESTIONS = [
  "What did we decide about the refund API?",
  "Every open action for Sam",
  "What's at risk before the v2 launch?",
  "Which decisions depend on something still unanswered?",
];
const suggestWrap = document.getElementById("ask-suggest");
SUGGESTIONS.forEach((q) => {
  const c = document.createElement("button");
  c.className = "suggest-chip";
  c.textContent = q;
  c.onclick = () => { document.getElementById("memory-q").value = q; runAsk(); };
  suggestWrap.appendChild(c);
});

document.getElementById("ask-btn").onclick = runAsk;
document.getElementById("memory-q").addEventListener("keydown", (e) => { if (e.key === "Enter") runAsk(); });

let lastSources = [];
async function runAsk() {
  const q = document.getElementById("memory-q").value.trim();
  if (q.length < 3) return;
  const ans = document.getElementById("memory-answer");
  ans.innerHTML = `<div class="loading"><div class="spinner"></div><div>Searching your team's memory…</div></div>`;
  try {
    const res = await fetch("/api/memory/query", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: q }),
    });
    const data = await res.json();
    if (!res.ok) { ans.innerHTML = `<div class="error-box">${escapeHtml(data.error || "Query failed.")}</div>`; return; }
    lastSources = (data.sources || []).map((s) => s.id);
    const srcHtml = (data.sources || []).length
      ? `<div class="sources"><h4>From these meetings</h4>${data.sources.map((s) => `<div class="src"><b>[${s.n}]</b> ${escapeHtml(s.title)}</div>`).join("")}</div>`
      : "";
    ans.innerHTML = `<div class="answer-card">
        <p class="ans-label">Answer</p>
        <div class="answer-text">${citeHighlight(escapeHtml(data.answer || ""))}</div>
        ${srcHtml}
      </div>`;
    if (memoryLoaded) renderMemoryList(); // re-mark which cards were used
  } catch (e) {
    ans.innerHTML = `<div class="error-box">Couldn't reach the server.</div>`;
  }
}

function citeHighlight(text) {
  return text.replace(/\[(\d+)\]/g, '<span class="cite">[$1]</span>');
}

let memoryData = [];
async function loadMemoryList() {
  const list = document.getElementById("memory-list");
  list.innerHTML = `<div class="loading"><div class="spinner"></div><div>Loading memory…</div></div>`;
  try {
    const res = await fetch("/api/memory/list");
    const data = await res.json();
    memoryData = data.conversations || [];
    memoryLoaded = true;
    renderMemoryList();
  } catch (e) {
    list.innerHTML = `<div class="error-box">Couldn't load memory.</div>`;
  }
}

function renderMemoryList() {
  const list = document.getElementById("memory-list");
  document.getElementById("mem-count").textContent = memoryData.length ? `· ${memoryData.length}` : "";
  if (!memoryData.length) { list.innerHTML = `<p class="empty-note">No conversations remembered yet. Analyze one and it shows up here.</p>`; return; }
  list.innerHTML = memoryData.map((m) => {
    const isSrc = lastSources.includes(m.id);
    const c = m.counts;
    return `<div class="mem-card ${isSrc ? "is-source" : ""}">
      <div class="mem-card__top">
        <span class="mem-card__title">${escapeHtml(m.title)}</span>
        <span class="mem-card__time">${timeAgo(m.ts)}</span>
      </div>
      <div class="mem-card__sum">${escapeHtml(m.summary)}</div>
      <div class="mem-card__counts">
        <span class="mini-count">${c.actions} actions</span>
        <span class="mini-count">${c.decisions} decisions</span>
        <span class="mini-count">${c.open_questions} open Qs</span>
        <span class="mini-count sig">${c.loose_ends} loose ends</span>
      </div>
    </div>`;
  }).join("");
}

function timeAgo(ts) {
  const s = Math.floor(Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + "m ago";
  if (s < 86400) return Math.floor(s / 3600) + "h ago";
  return Math.floor(s / 86400) + "d ago";
}
