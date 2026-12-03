import { createFactory } from "./factory3d.js";
import { createResults3D } from "./results3d.js";

// ------------------------------------------------------------------ helpers
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (v, d = 0) => (v == null ? "n/a" : (v * 100).toFixed(d) + "%");
const fmt = (n) => Number(n || 0).toLocaleString("en-IN");
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || `Request failed (${r.status})`);
  return j;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("on"), 3200); }
const FAMILY = { warehouse: "Warehouse", circuit: "Circuit", gauge: "Gauges", logic: "Logic board", bar_chart: "Chart", grid_path: "Maze", shapes_spatial: "Shapes" };
const INDUSTRY = {
  warehouse: ["Logistics", "Count stock on racks, ₹ value, restocking", "📦"],
  circuit: ["Electrical", "Resistor circuits: totals, current, series / parallel", "⚡"],
  gauge: ["Factory & plant", "Read pressure / temperature dials, spot danger zones", "⏲"],
  logic: ["Electronics", "Logic gates on a board: what is the output?", "🔌"],
  bar_chart: ["Business", "Read sales and usage charts", "📊"],
  grid_path: ["Robotics", "Shortest path through a maze", "🧭"],
  shapes_spatial: ["Basics", "Count and compare shapes", "🔷"],
};
const QNAME = {
  count_type: "Count one kind of item", count_shelf: "Count items on a shelf", empty_slots: "Empty slots on a shelf", most_shelf: "Which shelf has the most",
  compare: "Compare two things", restock: "How many to restock", stock_value: "Stock value in ₹",
  count: "Count things", largest: "Which is largest", total_r: "Total resistance", current: "Current from the battery", relation: "Series or parallel?",
  read: "Read a gauge value", in_red: "Is it in the danger zone?", most_full: "Which gauge is closest to max",
  output: "What is the output Y?", gate_count: "How many gates", output_gate: "Which gate drives Y", flip: "What if a switch flips?",
  argmax: "Highest bar", argmin: "Lowest bar", difference: "Difference between two bars", count_above: "Bars above a line",
  shortest: "Shortest path length", shortest_path: "Shortest path length", reachable: "Can you reach the goal?",
  left_of: "What is left of it?", above: "Is it above?",
};
const LOOK = { clean: "Clean", sketch: "Hand sketch", camera: "Camera", scan: "Scan" };
const NAMES = {};   // spec or results-file key -> friendly label (filled from the server)
function modelName(key) {
  if (!key) return "";
  if (NAMES[key]) return NAMES[key];
  if (NAMES[key.replace(":", "_").replace(/\//g, "_")]) return NAMES[key.replace(":", "_").replace(/\//g, "_")];
  const k = key.replace(":", "_").replace(/\//g, "_");
  if (k === "random") return "Random guesser";
  if (k === "oracle") return "Answer key";
  let m = k.match(/^vertex_gemini-([\d.]+)-(\w+)/); if (m) return `Gemini ${m[1]} ${m[2][0].toUpperCase() + m[2].slice(1)}`;
  m = k.match(/qwen([\d.]+)-(\w+)/); if (m) return `Qwen ${m[1]} ${m[2].toUpperCase()}`;
  if (k.startsWith("omniroute_")) return k.split("_").slice(2).join("/").split("/").pop() + " (OmniRoute)";
  return k.replace(/^(groq|vertex|gemini|openai)_/, "").replace(/_/g, " ");
}
const short = (key) => modelName(key).replace("Random guesser", "Random").replace(/^Gemini /, "Gemini ").replace(/ Flash$/, " Flash");
const resultKey = (liveKey) => liveKey.replace(":", "_").replace(/\//g, "_");
const PALETTE = ["#3d5bd6", "#d6588a", "#2fa3b0", "#8a6bd1", "#d9a52c", "#3fa46c", "#e8893a", "#5b6b8c", "#c0453a", "#1f8a8a", "#9b7a2f", "#7a4fb5", "#4f9fd8", "#b35c8e", "#6c8f3a", "#a0522d"];
const SERIES = PALETTE;
const SERIES_HEX = PALETTE.map((h) => parseInt(h.slice(1), 16));

const state = { overview: null, board: [], live: [], info: {}, view: "factory" };

// ------------------------------------------------------------------ routing
function show(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== "view-" + view));
  document.querySelectorAll(".tabs a").forEach((a) => a.setAttribute("aria-current", a.dataset.view === view ? "page" : "false"));
  if (view === "results") renderResults();
  if (view === "tasks" && !state.tasksLoaded) loadTasks(true);
  if (view === "factory" && factory) factory.resize();
}
window.addEventListener("hashchange", () => show((location.hash || "#factory").slice(1)));

// ------------------------------------------------------------------ factory explainer
const STATIONS = [
  { short: "Spec", title: "Start with numbers", simple: "Before anything is drawn, the computer writes down the facts: how many boxes are on each shelf, the value of each resistor, where each gauge needle points.",
    body: () => `Shelf contents, resistor values, bar heights, maze walls. Every task begins as a structured spec with a fixed random seed. No picture exists yet, so nothing can be misread.`,
    facts: (o) => [["Task families", Object.keys(o.by_family).length], ["Question types", Object.values(o.question_types).flat().length], ["Seeded", "yes, reproducible"]] },
  { short: "Answer key", title: "Work out the answer first", simple: "The computer calculates the right answer from those facts. No AI is involved, so the answer key can't pick up an AI's mistakes.",
    body: () => `The correct answer is computed from the spec in code, before any image is drawn. No AI model writes or checks a reference answer, so the answer key can't inherit a model's mistakes.`,
    facts: () => [["Answer source", "code"], ["AI used for answers", "none"]] },
  { short: "Guard", title: "Bin the unfair puzzles", simple: "If a puzzle could have two right answers, or is too close to call by eye, it goes in the orange bin and is never used.",
    body: (o) => `A spec is thrown away if its question would be ambiguous: two bars too close to tell apart, a tie for "most", a label that matches two objects, a bar sitting right on the threshold. <b>${fmt(o.rejected_total)}</b> specs were rejected while making ${fmt(o.tasks)} tasks.`,
    facts: (o) => [["Total rejected", fmt(o.rejected_total)], ...o.rejected_reasons.slice(0, 4).map((r) => [FAMILY[r.family] || r.family, `${fmt(r.count)} · ${r.reason}`])] },
  { short: "Render", title: "Draw the picture", simple: "Only now is the picture drawn: a clean diagram, a pencil sketch, or something that looks like a phone or CCTV photo. The answer never changes.",
    body: () => `Only now is the spec drawn. A circuit can come out as a clean schematic or as a pencil sketch on graph paper photographed on a desk. A warehouse rack can be a clean diagram or a CCTV capture. The question and answer stay identical, so any drop in accuracy is caused by the look alone.`,
    facts: (o) => Object.entries(o.by_style).map(([k, v]) => [LOOK[k] || k, fmt(v)]) },
  { short: "Validate", title: "Double-check everything", simple: "A separate program solves the puzzle again in its own way. If the two answers don't match, the puzzle is thrown out.",
    body: () => `Every task is re-checked by code that shares nothing with the generator. Circuit answers are recomputed with Kirchhoff nodal analysis instead of series and parallel formulas. Mazes use a different path algorithm. The image is re-rendered to prove it is pixel-for-pixel reproducible, and tested for readability.`,
    facts: (o) => [...o.checks.filter((c) => c.passed).map((c) => [({ image: "Readable image", rederive: "Answer re-derived", determinism: "Pixels reproducible" })[c.check] || c.check, `${fmt(c.count)} passed`]), ["Failed and dropped", fmt(o.failed_validation)]] },
  { short: "Exam", title: "AI models take the test", simple: "Each AI model looks at the picture and answers. We also ask the same question without the picture, to catch models that are just guessing.",
    body: () => `The image and question go to each model, which must reply in JSON. Every question is also asked without the image. If a model can answer without looking, the question doesn't really need vision, so this exposes leaks. The lamps light green or red from real recorded answers.`,
    facts: () => state.board.filter((m) => m.kind === "model").map((m) => [m.label, `${pct(m.acc_image)} with image`]) },
  { short: "Scores", title: "The scoreboard", simple: "Right or wrong is decided by fixed rules, not by another AI. A taller bar means more correct answers.",
    body: () => `Exact match for labels and counts. A stated tolerance only where a value must be read off an axis. Unparseable replies count as wrong and are reported separately. Tall bars are accuracy with the image, short bars without it.`,
    facts: () => state.board.filter((m) => m.model !== "oracle").map((m) => [m.label, `${pct(m.acc_image)} · ${pct(m.acc_no_image)} blind`]) },
];
let factory, activeStep = -1;

function renderSteps() {
  const o = state.overview;
  const meta = [
    `${Object.keys(o.by_family).length} families`, "code", `${fmt(o.rejected_total)} out`,
    `${Object.keys(o.by_style).length} looks`, "3 checks", `${state.board.filter((m) => m.kind === "model").length} models`, "rules",
  ];
  $("#steps").innerHTML = STATIONS.map((s, i) => `<li class="s${i + 1} ${i === activeStep ? "on" : ""}"><button data-i="${i}">
    <span class="n">${String(i + 1).padStart(2, "0")}</span><span class="t">${s.title}</span><span class="m">${meta[i]}</span></button></li>`).join("");
}
function selectStep(i) {
  activeStep = i;
  renderSteps();
  const s = STATIONS[i], o = state.overview;
  $("#detail").className = "detail s" + (i + 1);
  $("#detail").innerHTML = `<h2><i class="sw"></i>Step ${i + 1} of 7 · ${s.title}</h2><p class="simple">${s.simple}</p>
    <details><summary>More detail</summary><p>${s.body(o)}</p><dl class="facts">${s.facts(o).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join("")}</dl></details>`;
  factory?.focus(i);
}
$("#steps").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) selectStep(+b.dataset.i); });
$("#pause").addEventListener("click", (e) => { const p = !factory.paused; factory.pause(p); e.target.textContent = p ? "Play" : "Pause"; e.target.setAttribute("aria-pressed", p); });
$("#overview-cam").addEventListener("click", () => { activeStep = -1; renderSteps(); $("#detail").innerHTML = ""; factory.overview(); });

// ------------------------------------------------------------------ guided tour + 3D navigation
let tourTimer = null;
function stopTour() { clearInterval(tourTimer); tourTimer = null; $("#tourbar").hidden = true; $("#tour").textContent = "▶ Take the 1-minute tour"; }
function startTour() {
  if (tourTimer) return stopTour();
  if (location.hash !== "#factory") location.hash = "#factory";
  let i = 0; const STEP_MS = 7500;
  const go = () => {
    if (i >= STATIONS.length) { stopTour(); factory?.overview(); toast("Tour done. Now try making your own puzzle below."); $("#maker").scrollIntoView({ behavior: "smooth" }); return; }
    selectStep(i);
    $("#tour-text").textContent = `Step ${i + 1} of 7 · ${STATIONS[i].title}`;
    const bar = $("#tour-prog"); bar.style.transition = "none"; bar.style.width = "0%";
    requestAnimationFrame(() => { bar.style.transition = `width ${STEP_MS}ms linear`; bar.style.width = "100%"; });
    i++;
  };
  $("#tourbar").hidden = false; $("#tour").textContent = "■ Stop the tour";
  go(); tourTimer = setInterval(go, STEP_MS);
}
$("#tour").addEventListener("click", startTour);
$("#tour-stop").addEventListener("click", stopTour);
$("#jump-maker").addEventListener("click", (e) => { e.preventDefault(); $("#maker").scrollIntoView({ behavior: "smooth", block: "start" }); });
document.querySelector(".navpad").addEventListener("click", (e) => {
  const b = e.target.closest("[data-nav]"); if (!b || !factory) return;
  ({ up: () => factory.pan(0, 1), down: () => factory.pan(0, -1), left: () => factory.pan(-1, 0), right: () => factory.pan(1, 0),
     rotL: () => factory.rotate(-20), rotR: () => factory.rotate(20), tiltU: () => factory.tilt(-10), tiltD: () => factory.tilt(10),
     in: () => factory.zoomBy(1.25), out: () => factory.zoomBy(0.8), home: () => factory.resetView() })[b.dataset.nav]();
});
function toggleHelp(open) { $("#help3d-card").hidden = !open; $("#help3d").setAttribute("aria-expanded", open); try { localStorage.setItem("vtf-help-seen", "1"); } catch {} }
$("#help3d").addEventListener("click", () => toggleHelp($("#help3d-card").hidden));
$("#help3d-close").addEventListener("click", () => toggleHelp(false));

// ------------------------------------------------------------------ make-a-task
const mk = { family: "warehouse", difficulty: "medium", style: "clean", question_type: "" };
function renderFamilies() {
  const have = state.overview?.question_types || INDUSTRY;
  const fams = Object.keys(INDUSTRY).filter((f) => have[f]);
  $("#mk-family").innerHTML = fams.map((f) => `<button data-v="${f}" aria-pressed="${f === mk.family}">
    <span class="ic" aria-hidden="true">${INDUSTRY[f][2]}</span><b>${FAMILY[f]}</b><small>${INDUSTRY[f][0]}</small></button>`).join("");
}
function renderQTypes() {
  const qs = state.overview?.question_types?.[mk.family] || [];
  mk.question_type = "";
  $("#mk-q").innerHTML = `<option value="">Surprise me (any question)</option>` + qs.map((q) => `<option value="${q}">${esc(QNAME[q] || q.replace(/_/g, " "))}</option>`).join("");
}
$("#mk-q").addEventListener("change", (e) => (mk.question_type = e.target.value));
$("#mk-family").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  $("#mk-family").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
  mk.family = b.dataset.v; renderStyleSeg(); renderQTypes(); renderExpert();
});
function seg(el, key, onChange) {
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b || b.disabled) return;
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    mk[key] = b.dataset.v; onChange?.();
  });
}
function renderExpert() {
  const ok = (state.overview?.expert_families || []).includes(mk.family);
  $("#mk-expert").hidden = !ok;
  if (!ok && mk.difficulty === "expert") { mk.difficulty = "hard"; $("#mk-level").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === "hard")); }
}
function renderStyleSeg() {
  const looks = state.overview?.styles?.[mk.family] || ["clean"];
  if (!looks.includes(mk.style)) mk.style = "clean";
  $("#mk-style").innerHTML = looks.map((l) => `<button data-v="${l}" aria-pressed="${l === mk.style}">${LOOK[l]}</button>`).join("");
}
seg($("#mk-level"), "difficulty");
seg($("#mk-style"), "style");

$("#mk-go").addEventListener("click", async () => {
  const btn = $("#mk-go"); btn.disabled = true; btn.textContent = "Building…";
  const live = $("#live");
  try {
    stopTour();
    const d = await api("/api/generate", { family: mk.family, difficulty: mk.difficulty, style: mk.style, question_type: mk.question_type || null });
    live.hidden = false;
    const steps = STATIONS.map((s, i) => ({ name: s.short, state: "wait" }));
    const paint = () => {
      live.innerHTML = `
        <div class="kv" style="margin-bottom:10px"><span class="mono">${esc(d.id)}</span></div>
        <ol class="steps" style="padding:0">${steps.map((s, i) => `<li><div class="kv" style="padding:3px 0">
          <span class="mono" style="width:22px">${String(i + 1).padStart(2, "0")}</span><span style="flex:1">${s.name}</span>
          <span class="pill ${s.state === "done" ? "ok" : s.state === "warn" ? "warn" : ""}">${s.label || (s.state === "done" ? "done" : "waiting")}</span></div></li>`).join("")}</ol>`;
    };
    paint();
    live.scrollIntoView({ behavior: "smooth", block: "nearest" });
    activeStep = -1; renderSteps(); $("#detail").innerHTML = ""; factory.overview();
    await factory.runLive({
      imageUrl: d.image, rejectedCount: d.trace.rejected_count, task: d,
      onStep: (i) => {
        steps[i].state = "done";
        if (i === 0) steps[i].label = `seed ${d.trace.seed}`;
        if (i === 1) steps[i].label = "answer locked";
        if (i === 2) { steps[i].state = d.trace.rejected_count ? "warn" : "done"; steps[i].label = d.trace.rejected_count ? `${d.trace.rejected_count} specs rejected` : "passed first time"; }
        if (i === 3) steps[i].label = LOOK[d.style];
        if (i === 4) steps[i].label = d.validation.passed ? "3 of 3 passed" : "failed";
        if (i === 5) steps[i].label = "ready";
        paint();
      },
    });
    steps[6].state = "done"; steps[6].label = "ask below";
    liveCard(live, d);
  } catch (e) { toast(e.message); }
  finally { btn.disabled = false; btn.textContent = "Build it and watch the factory ▶"; }
});

function checkPills(v) {
  const names = { image: "readable", rederive: "answer re-derived", determinism: "reproducible" };
  return Object.entries(v || {}).filter(([k, x]) => typeof x === "object").map(([k, x]) => `<span class="pill ${x.ok ? "ok" : "bad"}">${x.ok ? "✓" : "✗"} ${names[k] || k}</span>`).join("");
}
function fmtAnswer(t) { return t.answer_type === "float" && t.tolerance ? `${t.answer} (± ${+t.tolerance.toFixed(3)})` : String(t.answer); }

function liveCard(el, d) {
  el.innerHTML = `
    <img src="${d.image}" alt="Generated ${FAMILY[d.family]} task image, ${LOOK[d.style]} look" data-zoom>
    <p class="q">${esc(d.question)}</p>
    <div class="kv">Right answer <span class="mono">${esc(fmtAnswer(d))}</span> <span>· worked out by code before the picture was drawn</span></div>
    <div class="checks">${checkPills(d.validation)}</div>
    ${askBlock(d.id)}`;
}

function askBlock(taskId) {
  const models = state.live;
  if (!models.length) return `<p class="note">Live models are not configured on this server.</p>`;
  const info = (m) => state.info[m] || { label: short(m), maker: "", free: false, open: false, price: "" };
  const free = models.filter((m) => info(m).open), paid = models.filter((m) => !info(m).open);
  const rec = new Set(state.recommended || []);
  const chip = (m) => { const i = info(m); const off = i.resting;
    return `<label class="mchip ${i.free ? "free" : ""} ${off ? "off" : ""}" ${off ? `title="Free quota used up for today"` : ""}><input type="checkbox" value="${esc(m)}" ${!off && rec.has(m) ? "checked" : ""} ${off ? "disabled" : ""}>
    <span><b>${esc(i.label)}</b><small>${off ? "resting · free quota used today" : esc(i.maker) + (i.price ? " · " + esc(i.price) : "")}</small></span></label>`; };
  return `<div class="askbox" data-task="${esc(taskId)}">
    <h4>Ask AI models to solve it</h4>
    <p class="note">Tick the models you want, or press "Compare all". Each one sees the same picture and question.</p>
    ${free.length ? `<div class="mgroup"><h5>Free & open-source models <span class="pill ok">${free.length}</span></h5><div class="mchips">${free.map((m) => chip(m)).join("")}</div></div>` : ""}
    ${paid.length ? `<div class="mgroup"><h5>Google Gemini <span class="pill">paid from credits</span></h5><div class="mchips">${paid.map((m) => chip(m)).join("")}</div></div>` : ""}
    <div class="row" style="margin-top:8px"><button class="btn" data-askrun>Ask the ticked models</button><button class="btn ghost" data-askall>Compare all available</button></div>
    <label class="note" style="display:flex;gap:6px;align-items:center;margin-top:8px"><input type="checkbox" data-blind> Hide the picture from the models (shows who is just guessing)</label>
    <div class="scorebox" data-score hidden></div>
    <div class="answers" data-answers></div></div>`;
}
async function runAsk(box, list) {
  const taskId = box.dataset.task, blind = box.querySelector("[data-blind]").checked;
  const out = box.querySelector("[data-answers]"), sc = box.querySelector("[data-score]");
  box.querySelectorAll("[data-askrun],[data-askall]").forEach((b) => (b.disabled = true));
  out.innerHTML = ""; sc.hidden = false;
  const rows = list.map((m) => {
    const row = document.createElement("div"); row.className = "answer wait";
    row.innerHTML = `<span class="who">${esc(modelName(m))}${blind ? " · no picture" : ""}</span><span class="pill">thinking…</span><span class="said"></span>`;
    out.append(row); return { m, row, r: null };
  });
  let done = 0, right = 0;
  const paint = () => { sc.innerHTML = `<b>${right}</b> of <b>${done}</b> answered correctly${done < rows.length ? ` · ${rows.length - done} still thinking…` : ""}`; };
  paint();
  let next = 0;
  const worker = async () => {
    while (next < rows.length) {
      const it = rows[next++];
      try {
        const r = await api("/api/ask", { task_id: taskId, model: it.m, with_image: !blind });
        it.r = r; if (r.correct) right++;
        it.row.className = "answer " + (r.correct ? "ok" : "bad");
        it.row.innerHTML = `<span class="who">${esc(modelName(it.m))}${blind ? " · no picture" : ""}</span>
          <span class="pill ${r.correct ? "ok" : "bad"}">${r.correct ? "✓ right" : "✗ wrong"} · ${(r.ms / 1000).toFixed(1)}s</span>
          <span class="said">said ${esc(JSON.stringify(r.pred))}${r.parse_error ? " (didn't follow the answer format)" : ""}</span>`;
      } catch (err) {
        if (/free quota/.test(err.message) && state.info[it.m]) state.info[it.m].resting = true;
        it.row.className = "answer"; it.row.innerHTML = `<span class="who">${esc(modelName(it.m))}</span><span class="pill warn">no answer</span><span class="said">${esc(err.message)}</span>`;
      }
      done++; paint();
      // right answers float to the top, fastest first
      rows.filter((x) => x.r).sort((a, b) => (b.r.correct - a.r.correct) || (a.r.ms - b.r.ms)).forEach((x) => out.append(x.row));
      rows.filter((x) => !x.r).forEach((x) => out.append(x.row));
    }
  };
  await Promise.all(Array.from({ length: Math.min(6, rows.length) }, worker));
  box.querySelectorAll("[data-askrun],[data-askall]").forEach((b) => (b.disabled = false));
}
document.addEventListener("click", async (e) => {
  const run = e.target.closest("[data-askrun],[data-askall]");
  if (run) {
    const box = run.closest(".askbox");
    const list = run.hasAttribute("data-askall") ? state.live.filter((m) => !state.info[m]?.resting) : [...box.querySelectorAll(".mchip input:checked")].map((i) => i.value);
    if (!list.length) return toast("Tick at least one model first.");
    runAsk(box, list);
  }
  const z = e.target.closest("[data-zoom]");
  if (z) { const lb = $("#lightbox"); lb.querySelector("img").src = z.src; lb.querySelector("img").alt = z.alt; lb.hidden = false; }
});
$("#lightbox").addEventListener("click", (e) => { e.currentTarget.hidden = true; });

// ------------------------------------------------------------------ results
function renderResults() {
  const el = $("#results");
  const board = state.board, models = board.filter((m) => m.kind === "model"), rnd = board.find((m) => m.model === "random");
  const o = state.overview;
  if (!o) { el.innerHTML = `<div class="skeleton" style="height:240px"></div>`; return; }
  if (!models.length) {
    el.innerHTML = `<h1 class="lede">No model has sat the exam yet.</h1><div class="empty">Run <span class="mono">python factory.py bench</span> and redeploy to see results here.</div>`;
    return;
  }
  const best = models[0];
  const top = models.slice(0, 8);   // charts stay readable; the table lists every model
  const gap = best.acc_no_image != null ? best.acc_image - best.acc_no_image : null;
  const styleDrops = models.flatMap((m) => Object.entries(m.style_pairs).map(([s, p]) => ({ m, s, drop: (p.clean ?? 0) - (p.styled ?? 0), p }))).sort((a, b) => b.drop - a.drop);
  const worst = styleDrops[0];
  el.innerHTML = `
    <h1 class="lede">${esc(best.label)} answers ${pct(best.acc_image)} correctly when it sees the image${best.acc_no_image != null ? `, and ${pct(best.acc_no_image)} when it doesn't` : ""}.</h1>
    <p class="sub">${models.map((m) => `${esc(m.label)} answered <b>${fmt(m.n)}</b> questions`).join(", ")}${rnd ? `; a random guesser scores <b>${pct(rnd.acc_image)}</b>` : ""}.
      ${gap != null ? `The <b>${Math.round(gap * 100)}-point</b> gap between seeing and not seeing shows the questions can only be answered by looking.` : ""}
      ${worst && worst.drop > 0.01 ? ` The hardest change was the look, not the logic: on the <b>same tasks</b>, ${esc(worst.m.label)} drops from ${pct(worst.p.clean)} to ${pct(worst.p.styled)} when the image is a ${esc((LOOK[worst.s] || worst.s).toLowerCase())}.` : ""}</p>

    <div class="kpis">
      <div class="k s1"><span>Tasks in the bank</span><strong>${fmt(o.tasks)}</strong></div>
      <div class="k s3"><span>Unfair specs rejected</span><strong>${fmt(o.rejected_total)}</strong></div>
      <div class="k s5"><span>Passed all 3 checks</span><strong>${fmt(o.tasks)}</strong></div>
      <div class="k s6"><span>Models examined</span><strong>${models.length}</strong><small>${models.filter((m) => m.open).length} open-source</small></div>
    </div>
    <section class="block">
      <div class="r3head"><div><h2>Results landscape</h2>
        <p class="cap">Every bar is one model on one slice of the exam. Tall bars: with the image. Thin pale bars: the same questions asked blind. Drag to orbit, hover a bar for numbers.</p></div>
        <div class="seg" id="r3-dim" role="group" aria-label="Slice by">
          <button data-v="by_family" aria-pressed="true">Family</button><button data-v="by_style">Look</button>
          <button data-v="by_difficulty">Difficulty</button><button data-v="by_question_type">Question type</button></div></div>
      <div class="r3wrap" id="r3"><div class="r3tip" id="r3tip" hidden></div></div>
    </section>
    <section class="block">
      <h2>Leaderboard</h2>
      <p class="cap">Models with a full run (200+ answers) come first. "Small sample" models are free models limited by a daily quota, so their score is rough. "With image" = it could see the picture. "Blind" = same question, no picture (a high blind score means guessing works).</p>
      <div style="overflow-x:auto"><table class="lb"><thead><tr><th>#</th><th>Model</th><th style="width:26%">With image <span class="hint" title="The thin line is the 95% range: with few answers the true score could be anywhere on it">· 95% range</span></th><th style="width:16%">Blind</th><th>Gap</th><th>Weakest skill</th><th>Answers</th></tr></thead><tbody>
      ${board.filter((m) => m.model !== "oracle").map((m) => `<tr class="${m.kind === "baseline" ? "base" : ""}"><td class="mono">${m.kind === "baseline" ? "" : models.indexOf(m) + 1}</td>
        <td class="model"><i class="mdot" style="background:${m.kind === "baseline" ? "var(--ink-3)" : SERIES[models.indexOf(m) % SERIES.length]}"></i>${esc(m.label)}
          ${m.kind === "baseline" ? "" : m.open ? `<span class="pill ok">open-source${m.free ? " · free" : ""}</span>` : `<span class="pill">paid</span>`}${m.small_sample ? `<span class="pill warn" title="Free daily quota: only ${m.n} questions so far, so this score is rough">small sample</span>` : ""}<small>${esc(m.maker || "")}</small></td>
        <td><div class="barrow"><div class="bar"><span style="width:${(m.acc_image || 0) * 100}%;background:${m.kind === "baseline" ? "var(--ink-3)" : SERIES[models.indexOf(m) % SERIES.length]}"></span>${m.ci && m.ci[0] != null ? `<b class="ci" style="left:${m.ci[0] * 100}%;width:${(m.ci[1] - m.ci[0]) * 100}%" title="95% range ${pct(m.ci[0], 1)} to ${pct(m.ci[1], 1)} (n=${m.n})"></b>` : ""}</div><em>${pct(m.acc_image, 1)}</em></div>${m.ci && m.kind === "model" ? `<small class="cirange">${pct(m.ci[0])}–${pct(m.ci[1])}</small>` : ""}</td>
        <td><div class="barrow"><div class="bar nimg"><span style="width:${(m.acc_no_image || 0) * 100}%"></span></div><em>${pct(m.acc_no_image, 1)}</em></div></td>
        <td class="gap">${m.acc_no_image != null ? ((d) => (d > 0 ? "+" : "") + d)(Math.round((m.acc_image - m.acc_no_image) * 100)) : ""}</td>
        <td class="weak">${m.kind !== "model" ? "" : m.weakest ? esc(QNAME[m.weakest] || m.weakest.replace(/_/g, " ")) + ` <span class="mono">${pct(m.by_question_type[m.weakest].acc)}</span>` : m.kind === "model" ? `<span class="hint">none found</span>` : ""}</td>
        <td class="mono num">${fmt(m.n)}${m.parse_errors ? ` <span class="pill warn">${m.parse_errors} unparsed</span>` : ""}</td></tr>`).join("")}
      </tbody></table></div>
    </section>

    ${models.length > 1 ? `<section class="block" id="h2h">
      <h2>Head to head</h2>
      <p class="cap">Pick two models. Both answered the <b>same questions</b> with the same image, so every difference is a real difference. Below: the tasks where exactly one of them was right. Click one to see the image and every model's answer.</p>
      <div class="h2hpick"><select class="select" id="h2h-a" aria-label="First model">${models.map((m, i) => `<option value="${esc(m.model)}" ${i === 0 ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select>
        <span class="vs">vs</span>
        <select class="select" id="h2h-b" aria-label="Second model">${models.map((m, i) => `<option value="${esc(m.model)}" ${i === 1 ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select></div>
      <div id="h2h-body"><div class="skeleton" style="height:200px"></div></div>
    </section>` : ""}

    <div class="split">
      <section class="block chart">
        <h2>Same task, different look</h2>
        <p class="cap">Each line joins a model's accuracy on clean images to its accuracy on the identical tasks drawn another way.</p>
        ${legend(top)}${slopeChart(top)}
      </section>
      <section class="block">
        <h2>What the guards stopped</h2>
        <p class="cap">Specs discarded before they could become unfair questions.</p>
        <div class="integrity">
          <div><span>Tasks shipped</span><strong>${fmt(o.tasks)}</strong></div>
          <div><span>Specs rejected</span><strong>${fmt(o.rejected_total)}</strong></div>
          <div><span>Failed validation</span><strong>${fmt(o.failed_validation)}</strong></div>
        </div>
        <ul class="reasons" style="margin-top:14px">${o.rejected_reasons.slice(0, 8).map((r) => `<li><span class="why"><b>${FAMILY[r.family] || r.family}</b> · ${esc(r.reason)}</span><span class="c">${fmt(r.count)}</span></li>`).join("")}
          ${o.rejected_reasons.length > 8 ? `<li><span class="why"><b>Other reasons</b> · ${o.rejected_reasons.length - 8} smaller ones</span><span class="c">${fmt(o.rejected_reasons.slice(8).reduce((s, r) => s + r.count, 0))}</span></li>` : ""}
          <li class="total"><span class="why"><b>Total rejected</b></span><span class="c">${fmt(o.rejected_total)}</span></li></ul>
      </section>
    </div>

    <section class="block chart">
      <h2>By task family</h2>
      <p class="cap">With the image. Dots further right are better.</p>
      ${legend([...top, ...(rnd ? [rnd] : [])])}${dotPlot([...top, ...(rnd ? [rnd] : [])], "by_family", (k) => FAMILY[k] || k)}
    </section>
    <div class="split">
      <section class="block chart">
        <h2>By difficulty</h2>
        <p class="cap">Harder levels mean more objects, more branches, longer reasoning chains.</p>
        ${legend(top)}${lineChart(top)}
      </section>
      <section class="block chart">
        <h2>Weakest question types</h2>
        <p class="cap">Lowest accuracy first, for <select class="select inline" id="wq-model" aria-label="Model">${models.map((m) => `<option value="${esc(m.model)}">${esc(m.label)}</option>`).join("")}</select></p>
        <div id="wq-list">${qtypeList(best)}</div>
      </section>
    </div>`;
  mount3DResults(top, rnd);
  const wq = $("#wq-model");
  if (wq) wq.addEventListener("change", () => { $("#wq-list").innerHTML = qtypeList(models.find((m) => m.model === wq.value)); });
  if ($("#h2h")) {
    const go = () => renderH2H($("#h2h-a").value, $("#h2h-b").value);
    $("#h2h-a").addEventListener("change", go); $("#h2h-b").addEventListener("change", go); go();
  }
}
async function renderH2H(a, b) {
  const box = $("#h2h-body");
  if (a === b) { box.innerHTML = `<div class="empty">Pick two different models.</div>`; return; }
  box.innerHTML = `<div class="skeleton" style="height:200px"></div>`;
  let d;
  try { d = await api(`/api/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`); }
  catch { box.innerHTML = `<div class="empty">Comparison unavailable.</div>`; return; }
  if (!d.shared) { box.innerHTML = `<div class="empty">These two models never answered the same question yet.</div>`; return; }
  const row = (name, v) => {
    const diff = v.a - v.b, w = Math.min(50, Math.abs(diff) * 100);
    return `<tr><td>${esc(name)}</td><td class="mono num">${pct(v.a)}</td>
      <td class="diffcell"><div class="diff"><span class="${diff >= 0 ? "pa" : "pb"}" style="width:${w}%;${diff >= 0 ? "right:50%" : "left:50%"}"></span><i></i></div></td>
      <td class="mono num">${pct(v.b)}</td><td class="mono num hint">${v.n}</td></tr>`;
  };
  const card = (t) => `<figure data-open="${esc(t.id)}" tabindex="0" class="dis">
      <div class="frame"><img loading="lazy" src="${t.image}" alt="${esc(FAMILY[t.family] || t.family)} task"></div>
      <figcaption><div class="qq">${esc(lastQuestion(t.question))}</div>
        <div class="kv">Answer <span class="mono">${esc(String(t.answer))}</span></div>
        <div class="said2"><span class="${t.a.correct ? "ok" : "bad"}">${esc(d.label_a)}: ${esc(JSON.stringify(t.a.pred))}</span>
        <span class="${t.b.correct ? "ok" : "bad"}">${esc(d.label_b)}: ${esc(JSON.stringify(t.b.pred))}</span></div></figcaption></figure>`;
  box.innerHTML = `
    <div class="h2hscore"><div><strong>${pct(d.acc_a, 1)}</strong><span>${esc(d.label_a)}</span><small>only one right: ${d.a_only}</small></div>
      <div class="mid">on the same <b>${fmt(d.shared)}</b> questions</div>
      <div><strong>${pct(d.acc_b, 1)}</strong><span>${esc(d.label_b)}</span><small>only one right: ${d.b_only}</small></div></div>
    <div style="overflow-x:auto"><table class="lb h2htab"><thead><tr><th>Family</th><th>${esc(d.label_a)}</th><th style="width:36%"></th><th>${esc(d.label_b)}</th><th>n</th></tr></thead>
      <tbody>${Object.entries(d.by_family).map(([k, v]) => row(FAMILY[k] || k, v)).join("")}</tbody></table></div>
    <h3 class="dishead">Where they disagree (${d.a_only + d.b_only})</h3>
    ${d.disagreements.length ? `<div class="gallery disgal">${d.disagreements.map(card).join("")}</div>` : `<div class="empty">They agree on every question.</div>`}`;
}
let r3 = null;
function mount3DResults(models, rnd) {
  const wrap = $("#r3"); if (!wrap) return;
  const series = [...models.map((m, i) => ({ m, hex: SERIES_HEX[i % SERIES_HEX.length], css: SERIES[i % SERIES.length] })), ...(rnd ? [{ m: rnd, hex: 0xa3a8b5, css: "var(--ink-3)" }] : [])];
  const names = { by_family: (k) => FAMILY[k] || k, by_style: (k) => LOOK[k] || k, by_difficulty: (k) => k[0].toUpperCase() + k.slice(1), by_question_type: (k) => k.replace(/_/g, " ") };
  const order = { by_difficulty: ["easy", "medium", "hard", "expert"], by_style: ["clean", "sketch", "camera", "scan"] };
  const draw = (dim) => {
    let cats = [...new Set(series.flatMap((s) => Object.keys(s.m[dim] || {})))];
    if (order[dim]) cats = order[dim].filter((c) => cats.includes(c));
    if (dim === "by_question_type") cats = cats.slice(0, 12);
    r3.build(series.map((s) => ({ label: s.m.label, hex: s.hex, css: s.css, values: s.m[dim] || {}, blind: s.m.blind?.[dim] })), cats, names[dim]);
  };
  try {
    wrap.querySelectorAll("canvas, div:not(#r3tip)").forEach((n) => n.remove());
    r3 = createResults3D(wrap, { onHover: (d, x, y) => {
      const tip = $("#r3tip");
      if (!d) { tip.hidden = true; return; }
      tip.hidden = false; tip.style.left = x + 14 + "px"; tip.style.top = y + 14 + "px";
      tip.innerHTML = `<b>${esc(d.m.label)}</b><span>${esc(names[$("#r3-dim [aria-pressed=true]").dataset.v](d.c))} · ${d.kind === "blind" ? "blind (no image)" : "with image"}</span><strong>${pct(d.v.acc, 1)}</strong><span>${fmt(d.v.n)} answers</span>`;
    } });
    draw("by_family");
    $("#r3-dim").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      $("#r3-dim").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      draw(b.dataset.v);
    });
  } catch (e) { wrap.innerHTML = `<div class="empty">3D view unavailable on this device.</div>`; }
}
function legend(ms) { return `<div class="legend">${ms.map((m, i) => `<span><i style="background:${m.kind === "baseline" ? "var(--ink-3)" : SERIES[i % SERIES.length]}"></i>${esc(m.label)}</span>`).join("")}</div>`; }
function slopeChart(models) {
  const looks = [...new Set(models.flatMap((m) => Object.keys(m.style_pairs)))];
  if (!looks.length) return `<div class="empty">No styled tasks were evaluated yet.</div>`;
  const W = 560, H = 60 + looks.length * 120, x0 = 120, x1 = 440;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Accuracy on clean versus styled images">`;
  looks.forEach((lk, r) => {
    const top = 30 + r * 120, y = (v) => top + 90 - v * 90;
    s += `<text x="0" y="${top + 50}" style="font-weight:650;fill:var(--ink)">${LOOK[lk] || lk}</text>`;
    s += `<line class="axis" x1="${x0}" x2="${x0}" y1="${top}" y2="${top + 90}"/><line class="axis" x1="${x1}" x2="${x1}" y1="${top}" y2="${top + 90}"/>`;
    s += `<text x="${x0}" y="${top - 8}" text-anchor="middle">clean</text><text x="${x1}" y="${top - 8}" text-anchor="middle">${(LOOK[lk] || lk).toLowerCase()}</text>`;
    // labels: push apart so two close values never print on top of each other
    const spread = (pts) => {
      const by = {}; pts.forEach((p) => { (by[p.t] = by[p.t] || { ...p, k: 0 }).k++; });   // merge identical values
      pts = Object.values(by).map((p) => (p.k > 1 ? { ...p, t: `${p.t} ×${p.k}`, c: "var(--ink-2)" } : p));
      pts.sort((a, b) => a.y - b.y); for (let k = 1; k < pts.length; k++) if (pts[k].y - pts[k - 1].y < 13) pts[k].y = pts[k - 1].y + 13; return pts; };
    const L = [], R = [];
    models.forEach((m, i) => {
      const p = m.style_pairs[lk]; if (!p || p.clean == null) return;
      const c = SERIES[i % SERIES.length];
      s += `<line x1="${x0}" y1="${y(p.clean)}" x2="${x1}" y2="${y(p.styled)}" stroke="${c}" stroke-width="2.5"/>
        <circle cx="${x0}" cy="${y(p.clean)}" r="4.5" fill="${c}"/><circle cx="${x1}" cy="${y(p.styled)}" r="4.5" fill="${c}"/>`;
      L.push({ y: y(p.clean), t: pct(p.clean), c }); R.push({ y: y(p.styled), t: pct(p.styled), c });
    });
    spread(L).forEach((l) => { s += `<text class="t-mono" x="${x0 - 10}" y="${l.y + 4}" text-anchor="end" fill="${l.c}">${l.t}</text>`; });
    spread(R).forEach((l) => { s += `<text class="t-mono" x="${x1 + 10}" y="${l.y + 4}" fill="${l.c}">${l.t}</text>`; });
  });
  return s + "</svg>";
}
function dotPlot(ms, key, name) {
  const cats = [...new Set(ms.flatMap((m) => Object.keys(m[key])))];
  const W = 1100, rowH = 34, H = 30 + cats.length * rowH, x0 = 140, x1 = W - 40, x = (v) => x0 + v * (x1 - x0);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Accuracy by ${key.replace("by_", "")}">`;
  [0, 0.25, 0.5, 0.75, 1].forEach((v) => { s += `<line class="axis" x1="${x(v)}" x2="${x(v)}" y1="12" y2="${H - 6}"/><text x="${x(v)}" y="10" text-anchor="middle" class="t-mono" style="fill:var(--ink-3)">${v * 100}%</text>`; });
  cats.forEach((c, r) => {
    const y = 34 + r * rowH;
    s += `<text x="0" y="${y + 4}" style="fill:var(--ink);font-weight:600">${esc(name(c))}</text><line x1="${x0}" x2="${x1}" y1="${y}" y2="${y}" stroke="var(--paper-3)" stroke-width="8" stroke-linecap="round"/>`;
    ms.forEach((m, i) => {
      const v = m[key][c]?.acc; if (v == null) return;
      const col = m.kind === "baseline" ? "var(--ink-3)" : SERIES[i % SERIES.length];
      s += `<circle cx="${x(v)}" cy="${y}" r="7" fill="${col}" stroke="var(--paper)" stroke-width="2"><title>${esc(m.label)}: ${pct(v, 1)} (n=${m[key][c].n})</title></circle>`;
    });
  });
  return s + "</svg>";
}
function lineChart(models) {
  const lv = ["easy", "medium", "hard", "expert"].filter((l) => models.some((m) => m.by_difficulty[l])), W = 520, H = 230, x0 = 46, x1 = W - 60, y0 = 16, y1 = H - 30;
  const x = (i) => x0 + i * (x1 - x0) / Math.max(1, lv.length - 1), y = (v) => y1 - v * (y1 - y0);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Accuracy by difficulty">`;
  [0, 0.5, 1].forEach((v) => { s += `<line class="axis" x1="${x0}" x2="${x1}" y1="${y(v)}" y2="${y(v)}"/><text class="t-mono" x="${x0 - 8}" y="${y(v) + 4}" text-anchor="end" style="fill:var(--ink-3)">${v * 100}%</text>`; });
  lv.forEach((l, i) => { s += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${l}</text>`; });
  models.forEach((m, k) => {
    const pts = lv.map((l, i) => [x(i), m.by_difficulty[l]?.acc]).filter((p) => p[1] != null);
    const c = SERIES[k % SERIES.length];
    s += `<polyline fill="none" stroke="${c}" stroke-width="2.5" points="${pts.map(([a, v]) => `${a},${y(v)}`).join(" ")}"/>`;
    pts.forEach(([a, v]) => { s += `<circle cx="${a}" cy="${y(v)}" r="4.5" fill="${c}"/>`; });
    const lp = pts[pts.length - 1]; if (lp) s += `<text class="t-mono" x="${lp[0] + 10}" y="${y(lp[1]) + 4}">${pct(lp[1])}</text>`;
  });
  return s + "</svg>";
}
function qtypeList(m) {
  const rows = Object.entries(m.by_question_type).filter(([, v]) => v.n >= 2).sort((a, b) => a[1].acc - b[1].acc).slice(0, 8);
  return `<ul class="reasons">${rows.map(([k, v]) => `<li><span class="why"><b>${esc(k.replace(/_/g, " "))}</b> <span class="mono" style="color:var(--ink-3)">n=${v.n}</span></span><span class="c">${pct(v.acc)}</span></li>`).join("")}</ul>`;
}

// ------------------------------------------------------------------ tasks gallery
const flt = { family: "", style: "", difficulty: "", q: "", offset: 0 };
function filterSeg(el, key, opts) {
  el.innerHTML = [["", "All"], ...opts].map(([v, l]) => `<button data-v="${v}" aria-pressed="${flt[key] === v}">${l}</button>`).join("");
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    flt[key] = b.dataset.v; loadTasks(true);
  });
}
filterSeg($("#f-family"), "family", Object.entries(FAMILY));
filterSeg($("#f-style"), "style", Object.entries(LOOK));
filterSeg($("#f-level"), "difficulty", [["easy", "Easy"], ["medium", "Medium"], ["hard", "Hard"], ["expert", "Expert"]]);
let qTimer; $("#f-q").addEventListener("input", (e) => { clearTimeout(qTimer); qTimer = setTimeout(() => { flt.q = e.target.value.trim(); loadTasks(true); }, 220); });
$("#more").addEventListener("click", () => loadTasks(false));

// show the actual question, not the instruction sentences in front of it
function lastQuestion(q) {
  const parts = q.split(/(?<=[.?])\s+(?=[A-Z])/);
  const i = parts.map((p) => p.includes("?")).lastIndexOf(true), k = i < 0 ? parts.length - 1 : i;
  // a short question ("What colour is it?") needs the sentence that says what "it" is
  return k > 0 && parts[k].length < 40 && !/^(Shelves|Black cells|Items are)/.test(parts[k - 1]) ? parts[k - 1] + " " + parts[k] : parts[k];
}

async function loadTasks(reset) {
  state.tasksLoaded = true;
  if (reset) { flt.offset = 0; $("#gallery").innerHTML = Array.from({ length: 8 }, () => `<figure><div class="frame skeleton"></div></figure>`).join(""); }
  const p = new URLSearchParams({ family: flt.family, style: flt.style, difficulty: flt.difficulty, q: flt.q, offset: flt.offset, limit: 36 });
  const d = await api("/api/tasks?" + p);
  const html = d.items.map((t) => {
    const marks = Object.entries(t.models).filter(([k]) => k !== "random").map(([k, v]) => `<i class="${v.correct ? "ok" : "bad"}" title="${esc(modelName(k))}: ${v.correct ? "correct" : "wrong"}"></i>`).join("");
    return `<figure data-id="${esc(t.id)}" tabindex="0">
      <div class="frame"><img loading="lazy" src="${t.image}" alt="${esc(FAMILY[t.family])} task, ${esc(LOOK[t.style])} look"></div>
      <figcaption><div class="meta"><span>${esc(t.id)}</span><span class="marks">${marks}</span></div><div class="qq">${esc(lastQuestion(t.question))}</div></figcaption></figure>`;
  }).join("");
  if (reset) $("#gallery").innerHTML = html; else $("#gallery").insertAdjacentHTML("beforeend", html);
  flt.offset += d.items.length;
  $("#f-count").textContent = `${fmt(d.total)} tasks`;
  $("#more").hidden = flt.offset >= d.total;
  if (!d.total) $("#gallery").innerHTML = `<div class="empty">No task matches these filters. Clear a filter or search for a different word.</div>`;
}
$("#gallery").addEventListener("click", (e) => { const f = e.target.closest("figure[data-id]"); if (f) openTask(f.dataset.id); });
$("#gallery").addEventListener("keydown", (e) => { if (e.key === "Enter") { const f = e.target.closest("figure[data-id]"); if (f) openTask(f.dataset.id); } });

async function openTask(id) {
  const dr = $("#drawer");
  $("#dr-id").textContent = id; $("#dr-body").innerHTML = `<div class="skeleton" style="height:300px"></div>`;
  dr.classList.add("open"); dr.setAttribute("aria-hidden", "false"); $("#scrim").classList.add("on");
  const t = await api("/api/task/" + encodeURIComponent(id));
  const rec = t.answers.filter((a) => a.model !== "oracle").sort((a, b) => (b.with_image - a.with_image));
  $("#dr-body").innerHTML = `
    <img src="${t.image}" alt="${esc(FAMILY[t.family])} task image" data-zoom>
    <div class="row" style="margin-top:10px"><span class="pill">${FAMILY[t.family]}</span><span class="pill">${LOOK[t.style]}</span><span class="pill">${t.difficulty}</span><span class="pill">${esc(t.question_type.replace(/_/g, " "))}</span></div>
    <p class="qbig">${esc(t.question)}</p>
    <div class="kv">Answer key <span class="mono">${esc(fmtAnswer(t))}</span></div>
    <h3>Checks</h3><div class="checks">${checkPills(t.validation)}</div>
    ${t.siblings.length ? `<h3>Same task, other look</h3><div class="row">${t.siblings.map((s) => `<button class="btn ghost" data-open="${esc(s)}">${esc(s)}</button>`).join("")}</div>` : ""}
    <h3>Recorded answers</h3>
    ${rec.length ? `<div class="answers">${rec.map((a) => `<div class="answer ${a.correct ? "ok" : "bad"}"><span class="who">${esc(modelName(a.model))}${a.with_image ? "" : " · no image"}</span>
      <span class="pill ${a.correct ? "ok" : "bad"}">${a.correct ? "correct" : "wrong"}</span><span class="said">said ${esc(JSON.stringify(a.pred))}</span></div>`).join("")}</div>` : `<p class="note">No model has answered this task yet.</p>`}
    <h3>Ask live</h3>${askBlock(t.id)}`;
}
document.addEventListener("click", (e) => { const o = e.target.closest("[data-open]"); if (o) openTask(o.dataset.open); });
function closeDrawer() { $("#drawer").classList.remove("open"); $("#drawer").setAttribute("aria-hidden", "true"); $("#scrim").classList.remove("on"); }
$("#dr-close").addEventListener("click", closeDrawer); $("#scrim").addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDrawer(); $("#lightbox").hidden = true; } });

// ------------------------------------------------------------------ boot
async function boot() {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  try {
    factory = createFactory($("#stage"), { stations: STATIONS, onStation: selectStep, reducedMotion: reduced });
    window.vtfFactory = factory;   // handy for debugging from the console
    const setPW = () => factory.setPanelInset(innerWidth > 720 ? { left: $(".panel").offsetWidth + 18, bottom: 0 } : { left: 0, bottom: $(".panel").offsetHeight + 8 });
    setPW(); addEventListener("resize", setPW);
    if (reduced) $("#pause").textContent = "Play";
  } catch (e) {
    $("#stage").innerHTML = `<div class="empty" style="margin:120px auto;max-width:420px">3D view unavailable on this device (${esc(e.message)}). Results and Tasks still work.</div>`;
  }
  show((location.hash || "#factory").slice(1));
  const [overview, board, models, sample] = await Promise.all([
    api("/api/overview"), api("/api/leaderboard"), api("/api/models").catch(() => ({ live: [] })), api("/api/tasks?limit=60"),
  ]);
  state.overview = overview; state.board = board; state.live = models.live || [];
  (models.info || []).forEach((i, k) => { state.info[state.live[k]] = i; NAMES[state.live[k]] = i.label; });
  state.recommended = models.recommended || state.live.slice(0, 2);
  board.forEach((m) => { NAMES[m.model] = m.label; });
  $("#status-text").innerHTML = `${fmt(overview.tasks)} tasks · <span class="long">${state.live.length} live model${state.live.length === 1 ? "" : "s"}</span>`;
  renderSteps(); renderFamilies(); renderStyleSeg(); renderQTypes(); renderExpert();
  try { if (!localStorage.getItem("vtf-help-seen") && innerWidth > 720) toggleHelp(true); } catch {}
  if (factory) {
    factory.setRejectedBase(overview.rejected_total);
    const withImg = sample.items.filter((t) => Object.keys(t.models).length);
    factory.loadImages((withImg.length > 12 ? withImg : sample.items).slice(0, 40));
    const pods = board.filter((m) => m.kind === "model").slice(0, 4).map((m, i) => ({ key: m.model, short: short(m.model), acc: m.acc_image, accNo: m.acc_no_image, color: SERIES_HEX[i] }));
    if (board.find((m) => m.model === "random")) { const r = board.find((m) => m.model === "random"); pods.push({ key: "random", short: "Random", acc: r.acc_image, accNo: r.acc_no_image }); }
    factory.setModels(pods);
  }
  if (state.view === "results") renderResults();
}
boot().catch((e) => { toast(e.message); $("#status-text").textContent = "offline"; });
