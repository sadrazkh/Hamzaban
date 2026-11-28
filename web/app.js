/* Hamzaban UI — vanilla JS, no build step. Strings live in i18n.js. */
"use strict";

// ------------------------------------------------------------------ utils
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const RTL = () => LANG === "fa";
const num = (n, d = 0) => Number(n).toLocaleString(LANG === "fa" ? "fa-IR" : "en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const ico = (name) => `<span class="ic">${iconSvg(name)}</span>`;
const store = {
  get(k, d) { try { const v = localStorage.getItem("hz." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("hz." + k, JSON.stringify(v)); } catch {} },
};

function fmtTime(s, localDigits = true) {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const out = h ? `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}` : `${m}:${String(sec).padStart(2, "0")}`;
  return localDigits && RTL() ? out.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]) : out;
}
const fmtSize = (mb) => (mb >= 1000 ? t("unit.gb", { n: num(mb / 1000, 1) }) : t("unit.mb", { n: num(Math.max(mb, 1)) }));
const fmtBytes = (b) => fmtSize(b / 1e6);

const api = {
  async req(method, url, body) {
    const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    if (!r.ok) {
      let msg = r.statusText;
      try { msg = (await r.json()).detail || msg; } catch {}
      throw new Error(tErr(msg));
    }
    return r.json();
  },
  get: (u) => api.req("GET", u),
  post: (u, b) => api.req("POST", u, b || {}),
  del: (u) => api.req("DELETE", u),
};

function toast(msg, kind = "info", ms = 4200, action) {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.innerHTML = `${ico(kind === "err" ? "alert" : kind === "ok" ? "check" : "info")}<div style="flex:1">${esc(msg)}</div>`;
  if (action) {
    const b = document.createElement("button");
    b.className = "btn sm";
    b.textContent = action.label;
    b.onclick = () => { action.fn(); el.remove(); };
    el.appendChild(b);
  }
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), ms);
}

// ------------------------------------------------------------------ state
const S = { status: null, settings: null, jobs: new Map(), langs: [], voices: [], devices: null };
const langName = (c) => { const l = S.langs.find((x) => x.code === c); return l ? (RTL() ? l.fa : l.en) : c || "?"; };
const isRtl = (c) => !!(S.langs.find((l) => l.code === c) || {}).rtl;
const STAGES = ["prepare", "transcribe", "translate", "dub", "mix"];
const voiceLabel = (v) => `${RTL() ? v.label_fa : v.label_en}${v.gender ? " · " + t("gender." + v.gender) : ""}`;

// ------------------------------------------------------------------ boot
async function boot() {
  applyLang(false);
  bindNav();
  bindMovie();
  bindPlayer();
  bindModal();
  bindLive();
  bindSettings();
  connectWS();
  try {
    [S.status, S.settings] = await Promise.all([api.get("/api/status"), api.get("/api/settings")]);
    S.langs = S.status.langs;
    S.voices = S.status.voices;
    fillMovieOptions();
    fillLiveOptions();
    renderStatus();
    const jobs = await api.get("/api/jobs");
    jobs.forEach((j) => S.jobs.set(j.id, j));
    renderLibrary();
    loadModels();
  } catch (e) {
    toast(t("toast.engine_down", { e: e.message }), "err", 8000);
  }
  route() || go(store.get("page", "movie"));
  window.addEventListener("hashchange", route);
}

/** Switch the interface language without reloading. */
function applyLang(rerender = true) {
  applyI18n();
  hydrateIcons();
  $("#brandName").textContent = RTL() ? "همزبان" : "Hamzaban";
  document.title = RTL() ? "همزبان · Hamzaban" : "Hamzaban · همزبان";
  $$("#langSel button").forEach((b) => b.classList.toggle("on", b.dataset.v === LANG));
  if (!rerender) return;
  if (S.status) {
    fillMovieOptions();
    fillLiveOptions();
    renderStatus();
    renderLibrary();
    renderModels();
    renderBanner();
    liveState({ running: L.running, starting: L.starting });
    liveStats();
  }
  if (P.job) { const j = P.job; P.job = null; openPlayer(j, true); }
  if (D.kind === "export") renderExport();
  else if (D.kind === "redub") renderRedub();
}

function connectWS() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onmessage = (e) => onEvent(JSON.parse(e.data));
  ws.onclose = () => setTimeout(connectWS, 1200);
}

function onEvent(ev) {
  switch (ev.type) {
    case "job": upsertJob(ev.job); break;
    case "job_deleted": S.jobs.delete(ev.id); renderLibrary(); break;
    case "live_state": liveState(ev); break;
    case "live_level": liveLevel(ev); break;
    case "live_seg": liveSeg(ev); break;
    case "live_error": toast(t("toast.live_error", { e: tErr(ev.error) }), "err", 7000); break;
    case "dl": onDownloadEvent(ev); break;
    case "models_changed": onModelsChanged(); break;
  }
}

// ------------------------------------------------------------------ nav + deep links
function bindNav() {
  $$(".nav-item").forEach((b) => (b.onclick = () => go(b.dataset.page)));
  $$("#langSel button").forEach((b) => (b.onclick = () => {
    LANG = b.dataset.v;
    store.set("lang", LANG);
    applyLang(true);
  }));
}

function go(page) {
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === page));
  $$(".page").forEach((p) => p.classList.toggle("active", p.id === "page-" + page));
  store.set("page", page);
  if (location.hash !== "#" + page && !location.hash.startsWith("#play/")) history.replaceState(null, "", location.search + "#" + page);
  if (page === "live") loadDevices();
  if (page === "settings") { refreshStatus(); loadModels(); }
}

// #movie  #live  #settings  #play/<jobId>/<seconds>/<subMode>
function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h.startsWith("play/")) {
    const [, id, sec, sub] = h.split("/");
    const j = S.jobs.get(id);
    if (!j) return false;
    go("movie");
    if (sub) P.subMode = sub;
    openPlayer(j).then(() => {
      if (!sec) return;
      const m = master();
      const jump = () => seek(Number(sec));
      m.readyState >= 1 ? jump() : m.addEventListener("loadedmetadata", jump, { once: true });
    });
    return true;
  }
  if (["movie", "live", "settings"].includes(h)) { go(h); return true; }
  return false;
}

async function refreshStatus() {
  try {
    S.status = await api.get("/api/status");
    S.voices = S.status.voices;
    renderStatus();
  } catch {}
}

function renderStatus() {
  const st = S.status;
  if (!st) return;
  $("#appVer").textContent = st.version ? `v${st.version}` : "";
  const m = st.models;
  $("#dotGpu").className = "dot " + (st.cuda > 0 ? "ok" : "warn");
  $("#sysGpu").textContent = st.gpu ? st.gpu.split(",")[0].replace(/^(NVIDIA|AMD|Intel\(R\))\s+(GeForce\s+)?/i, "").replace(/\s+Laptop GPU$/i, " Laptop") : t("sys.no_gpu");
  const core = m.asr_turbo && m.mt && m.llama && m.vad && m.voices > 0 && m.ffmpeg;
  $("#dotMt").className = "dot " + (core ? "ok" : "warn");
  $("#sysMt").textContent = core ? t(st.mt_running ? "sys.engines_active" : "sys.models_ready") : t("sys.models_missing");
  $("#sysMt").style.cursor = core ? "" : "pointer";
  $("#sysMt").onclick = core ? null : () => go("settings");
  renderSettings();
}

// ------------------------------------------------------------------ movie: options
function langOptions(sel, { auto = false, value } = {}) {
  const v = value ?? sel.value;
  sel.innerHTML = (auto ? `<option value="auto">${esc(t("lang.auto"))}</option>` : "") +
    S.langs.map((l) => `<option value="${l.code}">${esc(RTL() ? l.fa : l.en)}</option>`).join("");
  if (v) sel.value = v;
}
/** Offline voices for the language; with online=true also the Gemini voices (movies only, not live). */
function voiceOptions(sel, lang, value, online = false) {
  const v = value ?? sel.value;
  const q = (id) => (/-high$/.test(id) ? 0 : /-low$/.test(id) ? 2 : 1);
  const vs = S.voices.filter((x) => !x.online && x.lang === lang).sort((a, b) => q(a.id) - q(b.id) || a.id.localeCompare(b.id));
  const gs = online ? S.voices.filter((x) => x.online) : [];
  const opt = (x) => `<option value="${x.id}">${esc(voiceLabel(x))}</option>`;
  let html = vs.map(opt).join("");
  if (gs.length) html = (vs.length ? `<optgroup label="${esc(t("voice.offline"))}">${html}</optgroup>` : "") + `<optgroup label="${esc(t("voice.gemini"))}">${gs.map(opt).join("")}</optgroup>`;
  sel.innerHTML = html || `<option value="">${esc(t("voice.none"))}</option>`;
  sel.disabled = !vs.length && !gs.length;
  if (v && [...vs, ...gs].some((x) => x.id === v)) sel.value = v;
}
const gemOn = () => !!(S.status && S.status.gemini && S.status.gemini.configured);
/** The translator select: offline HY-MT, or Gemini when a key is set. */
function mtOptions(sel, value) {
  const [loc, gem] = sel.options;
  loc.textContent = t("mt.local");
  gem.textContent = t(gemOn() ? "mt.gemini" : "mt.gemini_nokey");
  gem.disabled = !gemOn();
  sel.value = value === "gemini" && gemOn() ? "gemini" : "local";
}

function fillMovieOptions() {
  const m = S.settings.movie;
  langOptions($("#mSrc"), { auto: true, value: $("#mSrc").value || m.src_lang });
  langOptions($("#mTgt"), { value: $("#mTgt").value || m.tgt_lang });
  voiceOptions($("#mVoice"), $("#mTgt").value, $("#mVoice").value || m.voice, true);
  mtOptions($("#mMt"), $("#mMt").dataset.init ? $("#mMt").value : m.mt);
  $("#mMt").dataset.init = 1;
  if (!$("#mBg").dataset.init) {
    $("#mBg").value = m.bg_mode || "auto";
    $("#mPace").value = m.pace || "normal";
    $("#mDub").checked = m.dub !== false;
    $("#mBg").dataset.init = 1;
  }
  $("#mTgt").onchange = () => voiceOptions($("#mVoice"), $("#mTgt").value, undefined, true);
}

function bindMovie() {
  $("#btnPick").onclick = pickVideo;
  const drop = $("#drop");
  ["dragenter", "dragover"].forEach((ty) => drop.addEventListener(ty, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ty) => drop.addEventListener(ty, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => {
    const f = e.dataTransfer.files[0];
    if (f && f.pywebviewFullPath) startJob(f.pywebviewFullPath);
    else if (!window.pywebview) toast(t("toast.use_button"), "info");
  });
  document.addEventListener("dragover", (e) => e.preventDefault());
  document.addEventListener("drop", (e) => e.preventDefault());
}

// called from Python (app.py) with the dropped file's real path
window.hamzabanDrop = (path) => { if (path) startJob(path); };

async function pickVideo() {
  let path = null;
  if (window.pywebview && window.pywebview.api) path = await window.pywebview.api.pick_video();
  else path = prompt(t("prompt.path"));
  if (path) startJob(path);
}

async function startJob(path) {
  const body = {
    path,
    src_lang: $("#mSrc").value,
    tgt_lang: $("#mTgt").value,
    voice: $("#mVoice").value,
    dub: $("#mDub").checked,
    bg_mode: $("#mBg").value,
    pace: $("#mPace").value,
    mt: $("#mMt").value,
  };
  try {
    upsertJob(await api.post("/api/jobs", body));
    toast(t("toast.queued"), "ok");
  } catch (e) {
    toast(e.message, "err");
  }
}

// ------------------------------------------------------------------ movie: library
function upsertJob(j) {
  const prev = S.jobs.get(j.id);
  S.jobs.set(j.id, j);
  const card = $(`.job[data-id="${j.id}"]`);
  if (card) card.replaceWith(jobCard(j));
  else renderLibrary();
  if (P.job && P.job.id === j.id) playerJobUpdate(j, prev);
  exportUpdate(j, prev);
}

function hue(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }

function jobCard(j) {
  const el = document.createElement("div");
  el.className = "job";
  el.dataset.id = j.id;
  el.style.setProperty("--h", hue(j.title));
  const playable = j.stages.prepare >= 1 && j.status !== "queued";
  const running = j.status === "running" || j.status === "queued";
  let statusHtml = "";
  if (j.status === "queued") statusHtml = `<span class="badge">${ico("clock")}${t("job.queued")}</span>`;
  else if (j.status === "running") statusHtml = `<span class="badge run">${j.stage ? t("stage." + j.stage) : t("job.processing")}</span><b>${num(j.progress * 100)}%</b>`;
  else if (j.status === "done") {
    const usesGem = (j.opts && j.opts.mt === "gemini") || String((j.opts && j.opts.voice) || "").startsWith("gemini:");
    const parts = [j.subs_ready && t("job.subs"), j.dub_ready && t("job.dub"), j.n_lines && t("job.lines", { n: num(j.n_lines) }), usesGem && "Gemini"].filter(Boolean);
    statusHtml = `<span class="badge ok">${ico("check")}${t("job.done")}</span><span class="muted">${parts.join(" · ")}</span>`;
    if (j.export && j.export.status === "running") statusHtml += `<span class="badge run">${t("job.exporting", { p: num((j.export.progress || 0) * 100) })}</span>`;
  } else if (j.status === "error") statusHtml = `<span class="badge err">${t("job.error")}</span>`;
  else if (j.status === "cancelled") statusHtml = `<span class="badge">${t("job.cancelled")}</span>`;

  const stages = STAGES.map((k) => `<i><b style="width:${Math.round((j.stages[k] || 0) * 100)}%"></b></i>`).join("");
  const srcName = j.src_lang && j.src_lang !== "auto" ? langName(j.src_lang) : t("lang.auto_short");
  el.innerHTML = `
    <div class="job-art" ${playable ? 'data-act="play"' : ""}>
      <div class="langs"><span>${esc(srcName)}</span><span>${esc(langName(j.tgt_lang))}</span></div>
      ${playable ? `<div class="playfab">${ico("play")}</div>` : `<span class="ic xl" style="opacity:.5">${iconSvg("film")}</span>`}
      ${j.duration ? `<span class="dur">${fmtTime(j.duration)}</span>` : ""}
    </div>
    <div class="job-body">
      <div class="job-title" title="${esc(j.src)}">${esc(j.title)}</div>
      <div class="job-status">${statusHtml}</div>
      ${running ? `<div class="progress run"><div style="width:${(j.progress * 100).toFixed(1)}%"></div></div><div class="stages" title="${STAGES.map((s) => t("stage." + s)).join(" › ")}">${stages}</div>` : ""}
      ${j.status === "error" ? `<div class="job-err">${esc(tErr(j.error))}</div>` : ""}
      ${j.warning && j.warning.startsWith("gemini_fallback") ? `<div class="job-warn">${ico("alert")}<span>${esc(t("job.warn_gemini", { e: tErr(j.warning.split(":")[1] || "") }))}</span></div>` : ""}
      <div class="job-actions">
        ${playable ? `<button class="btn sm primary" data-act="play">${ico("play")}${t("btn.play")}</button>` : ""}
        ${j.status === "done" ? `<button class="btn sm" data-act="export">${ico("download")}${t("btn.export")}</button>` : ""}
        ${running ? `<button class="btn sm ghost" data-act="cancel">${ico("x")}${t("btn.cancel")}</button>` : ""}
        ${["error", "cancelled"].includes(j.status) ? `<button class="btn sm" data-act="retry">${ico("refresh")}${t("btn.retry")}</button>` : ""}
        ${["done", "error", "cancelled"].includes(j.status) && j.subs_ready ? `<button class="btn sm ghost" data-act="redub">${ico("speaker")}${t("btn.redub")}</button>` : ""}
        <span style="flex:1"></span>
        <button class="icon-btn" data-act="reveal" title="${esc(t("btn.reveal"))}">${iconSvg("folder")}</button>
        <button class="icon-btn" data-act="delete" title="${esc(t("btn.delete"))}">${iconSvg("trash")}</button>
      </div>
    </div>`;
  el.querySelectorAll("[data-act]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); jobAction(j.id, b.dataset.act); }));
  return el;
}

function renderLibrary() {
  const jobs = [...S.jobs.values()].sort((a, b) => b.created - a.created);
  $("#library").replaceChildren(...jobs.map(jobCard));
  $("#libEmpty").hidden = jobs.length > 0;
  $("#libCount").textContent = jobs.length ? t("lib.count", { n: num(jobs.length) }) : "";
}

async function jobAction(id, act) {
  const j = S.jobs.get(id);
  try {
    if (act === "play") openPlayer(j);
    else if (act === "cancel") await api.post(`/api/jobs/${id}/cancel`);
    else if (act === "retry") await api.post(`/api/jobs/${id}/retry`);
    else if (act === "reveal") await api.post("/api/reveal", { path: j.export_path || j.src });
    else if (act === "export") openExport(id);
    else if (act === "redub") openRedub(id);
    else if (act === "delete" && confirm(t("confirm.delete_job", { title: j.title }))) await api.del(`/api/jobs/${id}`);
  } catch (e) {
    toast(e.message, "err");
  }
}

// ------------------------------------------------------------------ dialogs: export, re-dub
const D = { kind: null, jid: null, fmt: store.get("expFmt", "mp4"), burn: store.get("expBurn", false) };

function showModal() { $("#modal").hidden = false; }
function closeModal() { $("#modal").hidden = true; D.kind = D.jid = null; }
function bindModal() {
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal" || e.target.closest("[data-close]")) closeModal(); });
}
const modalHead = (icon, title, sub) => `
  <div class="modal-head"><h3>${ico(icon)}${esc(title)}</h3><button class="icon-btn" data-close title="${esc(t("btn.close"))}">${iconSvg("x")}</button></div>
  <div class="modal-sub muted" title="${esc(sub)}">${esc(sub)}</div>`;

function openExport(jid) { D.kind = "export"; D.jid = jid; renderExport(); showModal(); }

function renderExport() {
  const j = S.jobs.get(D.jid);
  if (!j) return closeModal();
  const ex = j.export || {};
  const running = ex.status === "running";
  const opt = (v, icon, title, desc) => `
    <button class="exp-opt ${D.fmt === v ? "on" : ""}" data-fmt="${v}" ${running ? "disabled" : ""}>
      <span class="exp-ic">${iconSvg(icon)}</span>
      <span class="exp-txt"><b>${esc(title)}</b><span>${esc(desc)}</span></span>
    </button>`;
  const file = ex.path ? ex.path.split(/[\\/]/).pop() : "";
  $("#modalBody").innerHTML = `
    ${modalHead("download", t("exp.title"), j.title)}
    <div class="exp-opts">${opt("mp4", "tv", t("exp.mp4"), t("exp.mp4_desc"))}${opt("mkv", "film", t("exp.mkv"), t("exp.mkv_desc"))}</div>
    <label class="switch exp-burn" ${D.fmt !== "mp4" ? "hidden" : ""}>
      <input type="checkbox" id="expBurn" ${D.burn ? "checked" : ""} ${running ? "disabled" : ""} />
      <span class="track"><span class="thumb"></span></span>
      <span><b>${esc(t("exp.burn"))}</b><small>${esc(t("exp.burn_desc"))}</small></span>
    </label>
    ${!j.dub_ready ? `<div class="modal-note">${ico("info")}<span>${esc(t("exp.no_dub"))}</span></div>` : ""}
    ${running ? `<div class="exp-prog"><div class="progress run"><div style="width:${((ex.progress || 0) * 100).toFixed(1)}%"></div></div><span>${esc(t("exp.running", { p: num((ex.progress || 0) * 100) }))}</span></div>` : ""}
    ${ex.status === "done" && file ? `<div class="modal-note ok">${ico("check")}<span>${esc(t("exp.done"))}<br><code dir="ltr">${esc(file)}</code>${ex.size ? ` · ${fmtBytes(ex.size)}` : ""}</span></div>` : ""}
    ${ex.status === "error" ? `<div class="modal-note err">${ico("alert")}<span>${esc(t("toast.export_failed", { e: tErr(ex.error) }))}</span></div>` : ""}
    <div class="modal-actions">
      <button class="btn ghost" data-close>${esc(t("btn.close"))}</button>
      ${ex.status === "done" && file ? `<button class="btn" data-reveal>${ico("folder")}${esc(t("btn.reveal"))}</button>` : ""}
      <button class="btn primary" data-go ${running ? "disabled" : ""}>${ico("download")}${esc(t("exp.go"))}</button>
    </div>`;
  $$("#modalBody [data-fmt]").forEach((b) => (b.onclick = () => { D.fmt = b.dataset.fmt; store.set("expFmt", D.fmt); renderExport(); }));
  const burn = $("#expBurn");
  if (burn) burn.onchange = () => { D.burn = burn.checked; store.set("expBurn", D.burn); };
  const rv = $("#modalBody [data-reveal]");
  if (rv) rv.onclick = () => api.post("/api/reveal", { path: ex.path });
  $("#modalBody [data-go]").onclick = async () => {
    try {
      upsertJob(await api.post(`/api/jobs/${j.id}/export`, { format: D.fmt, burn: D.fmt === "mp4" && D.burn }));
    } catch (e) {
      toast(t("toast.export_failed", { e: e.message }), "err", 8000);
    }
  };
}

/** Keep an open export dialog live, and announce finished exports when the dialog is closed. */
function exportUpdate(j, prev) {
  const was = (prev && prev.export && prev.export.status) || "", now = (j.export && j.export.status) || "";
  const open = D.kind === "export" && D.jid === j.id;
  if (open && (now === "running" || was !== now)) renderExport();
  if (open || was !== "running" || now === was) return;
  if (now === "done") toast(t("toast.exported"), "ok", 10000, { label: t("btn.show"), fn: () => api.post("/api/reveal", { path: j.export.path }) });
  else if (now === "error") toast(t("toast.export_failed", { e: tErr(j.export.error) }), "err", 9000);
}

function openRedub(jid) { D.kind = "redub"; D.jid = jid; renderRedub(); showModal(); }

function renderRedub() {
  const j = S.jobs.get(D.jid);
  if (!j) return closeModal();
  const o = j.opts || {};
  const keep = { voice: $("#rVoice")?.value, pace: $("#rPace")?.value, bg: $("#rBg")?.value, mt: $("#rMt")?.value };
  $("#modalBody").innerHTML = `
    ${modalHead("speaker", t("redub.title"), j.title)}
    <p class="modal-text">${esc(t("redub.desc"))}</p>
    <div class="modal-fields">
      <label class="field"><span>${esc(t("opt.voice"))}</span><select id="rVoice"></select></label>
      <label class="field"><span>${esc(t("opt.mt"))}</span><select id="rMt"><option value="local"></option><option value="gemini"></option></select></label>
      <label class="field"><span>${esc(t("opt.pace"))}</span><select id="rPace">
        <option value="normal">${esc(t("pace.normal"))}</option><option value="gentle">${esc(t("pace.gentle"))}</option></select></label>
      <label class="field"><span>${esc(t("opt.bg"))}</span><select id="rBg">
        <option value="auto">${esc(t("bg.auto"))}</option><option value="duck">${esc(t("bg.duck"))}</option><option value="separate">${esc(t("bg.separate"))}</option></select></label>
    </div>
    <div class="modal-actions">
      <button class="btn ghost" data-close>${esc(t("btn.close"))}</button>
      <button class="btn primary" data-go>${ico("speaker")}${esc(t("redub.go"))}</button>
    </div>`;
  voiceOptions($("#rVoice"), j.tgt_lang, keep.voice || o.voice, true);
  mtOptions($("#rMt"), keep.mt || o.mt || "local");
  $("#rPace").value = keep.pace || o.pace || "normal";
  $("#rBg").value = keep.bg || o.bg_mode || "auto";
  $("#modalBody [data-go]").onclick = async () => {
    try {
      upsertJob(await api.post(`/api/jobs/${j.id}/redub`, { voice: $("#rVoice").value, pace: $("#rPace").value, bg_mode: $("#rBg").value, mt: $("#rMt").value }));
      toast(t("toast.redub_queued"), "ok");
      closeModal();
    } catch (e) {
      toast(e.message, "err", 7000);
    }
  };
}

// ------------------------------------------------------------------ player
const P = { job: null, lines: [], starts: [], hasVideo: false, audioMode: "orig", subMode: store.get("subMode", "tgt"), cur: -1, idle: 0, raf: 0, scale: store.get("subScale", 1) };
const V = () => $("#plVideo");
const A = () => $("#plAudio");
const master = () => (P.hasVideo ? V() : A());

function bindPlayer() {
  const v = V(), a = A();
  $("#plBack").onclick = closePlayer;
  $("#plPlay").onclick = togglePlay;
  $("#plStage").addEventListener("click", (e) => { if (e.target === v || e.target.closest(".pl-novideo")) togglePlay(); });
  $("#plBackward").onclick = () => seek(curTime() - 5);
  $("#plForward").onclick = () => seek(curTime() + 5);
  $("#plVol").value = store.get("vol", 1);
  a.volume = Number($("#plVol").value);
  $("#plVol").oninput = (e) => { a.volume = Number(e.target.value); store.set("vol", a.volume); };
  $("#plSide").onclick = () => $(".pl-body").classList.toggle("noside");
  $("#plFull").onclick = toggleFull;
  $("#plExport").onclick = () => P.job && openExport(P.job.id);
  $("#plSubSize").onclick = () => {
    P.scale = P.scale >= 1.4 ? 0.8 : +(P.scale + 0.2).toFixed(1);
    store.set("subScale", P.scale);
    $("#plSubs").style.setProperty("--sub", P.scale);
  };
  $$("#plAudioSel button").forEach((b) => (b.onclick = () => setAudio(b.dataset.v)));
  $$("#plSubSel button").forEach((b) => (b.onclick = () => setSubMode(b.dataset.v)));

  // the picture is the clock; the <audio> element (original or dub) follows it
  v.addEventListener("play", () => { if (P.hasVideo) a.play().catch(() => {}); });
  v.addEventListener("pause", () => { if (P.hasVideo) a.pause(); });
  v.addEventListener("waiting", () => { if (P.hasVideo) a.pause(); });
  v.addEventListener("playing", () => { if (P.hasVideo) { a.currentTime = v.currentTime; a.play().catch(() => {}); } });
  v.addEventListener("seeking", () => { if (P.hasVideo) a.currentTime = v.currentTime; });
  v.addEventListener("ratechange", () => { a.playbackRate = v.playbackRate; });
  v.addEventListener("error", () => {
    if (!P.job || !v.getAttribute("src")) return;
    P.hasVideo = false;
    $("#plNoVideo").hidden = false;
    $("#plNoVideoText").textContent = t("player.video_error");
  });

  // seek bar: time runs in the reading direction of the interface
  const bar = $("#plSeek");
  const frac = (e) => { const r = bar.getBoundingClientRect(); const x = RTL() ? r.right - e.clientX : e.clientX - r.left; return Math.min(1, Math.max(0, x / r.width)); };
  let dragging = false;
  bar.addEventListener("pointerdown", (e) => { dragging = true; bar.setPointerCapture(e.pointerId); seek(frac(e) * duration()); });
  bar.addEventListener("pointermove", (e) => {
    const f = frac(e);
    $("#plTip").style.setProperty("--p", f * 100 + "%");
    $("#plTip").textContent = fmtTime(f * duration());
    if (dragging) seek(f * duration());
  });
  bar.addEventListener("pointerup", () => (dragging = false));

  $("#plStage").addEventListener("mousemove", wake);
  document.addEventListener("keydown", (e) => {
    if (!$("#modal").hidden) { if (e.key === "Escape") { e.preventDefault(); closeModal(); } return; }
    if ($("#player").hidden || e.target.matches("input, select, textarea")) return;
    const k = e.key.toLowerCase();
    const fwd = RTL() ? "arrowleft" : "arrowright", back = RTL() ? "arrowright" : "arrowleft";
    if (k === " " || k === "k") { e.preventDefault(); togglePlay(); }
    else if (k === fwd) seek(curTime() + 5);
    else if (k === back) seek(curTime() - 5);
    else if (k === "f") toggleFull();
    else if (k === "d") setAudio(P.audioMode === "dub" ? "orig" : "dub");
    else if (k === "s") setSubMode(["off", "src", "tgt", "both"][(["off", "src", "tgt", "both"].indexOf(P.subMode) + 1) % 4]);
    else if (k === "escape") { if (document.fullscreenElement) document.exitFullscreen(); else closePlayer(); }
    wake();
  });
}

function wake() {
  const stage = $("#plStage");
  stage.classList.remove("idle");
  clearTimeout(P.idle);
  P.idle = setTimeout(() => { if (!master().paused) stage.classList.add("idle"); }, 2600);
}

const duration = () => (P.job && P.job.duration) || master().duration || 0;
const curTime = () => master().currentTime || 0;

function seek(sec) {
  sec = Math.max(0, Math.min(duration() - 0.1, sec));
  master().currentTime = sec;
  if (P.hasVideo) A().currentTime = sec;
  tick(true);
}

function togglePlay() {
  const m = master();
  if (m.paused) m.play().catch((e) => toast(t("toast.play_failed", { e: e.message }), "err"));
  else m.pause();
}

async function toggleFull() {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.toggle_fullscreen) {
    await window.pywebview.api.toggle_fullscreen();
    const fs = $("#player").classList.toggle("fs");
    $(".pl-body").classList.toggle("noside", fs);
  } else if (document.fullscreenElement) document.exitFullscreen();
  else $("#player").requestFullscreen().catch(() => {});
}

async function openPlayer(j, keepState = false) {
  const keepT = keepState ? curTime() : 0;
  P.job = j;
  P.cur = -1;
  $("#player").hidden = false;
  $("#plTitle").textContent = j.title;
  $("#plMeta").textContent = `${langName(j.src_lang)} ${t("arrow")} ${langName(j.tgt_lang)} · ${fmtTime(j.duration)}`;
  $("#plSubs").style.setProperty("--sub", P.scale);
  const v = V();
  if (!keepState) {
    P.hasVideo = !!(j.video && j.video_ready);
    if (P.hasVideo) {
      v.src = `/media/${j.id}/video`;
      $("#plNoVideo").hidden = true;
    } else {
      v.removeAttribute("src");
      v.load();
      $("#plNoVideo").hidden = false;
      $("#plNoVideoText").textContent = j.video ? t("player.novideo_wait") : t("player.no_video");
    }
    P.audioMode = "";
    setAudio(j.dub_ready ? "dub" : "orig");
  }
  setSubMode(P.subMode);
  updatePlayerChrome(j);
  await loadLines(j);
  cancelAnimationFrame(P.raf);
  const loop = () => { tick(); P.raf = requestAnimationFrame(loop); };
  loop();
  if (keepState && keepT) seek(keepT);
  wake();
}

function closePlayer() {
  V().pause();
  A().pause();
  cancelAnimationFrame(P.raf);
  V().removeAttribute("src");
  A().removeAttribute("src");
  V().load();
  A().load();
  P.job = null;
  $("#player").hidden = true;
  if (location.hash.startsWith("#play/")) history.replaceState(null, "", location.search + "#movie");
  if (document.fullscreenElement) document.exitFullscreen();
}

function setAudio(mode) {
  const j = P.job;
  if (!j || (mode === "dub" && !j.dub_ready) || mode === P.audioMode) return;
  const a = A();
  const sec = curTime();
  const playing = !master().paused;
  P.audioMode = mode;
  a.src = `/media/${j.id}/${mode === "dub" ? "dub.m4a" : "orig.m4a"}`;
  a.addEventListener("loadedmetadata", () => {
    a.currentTime = P.hasVideo ? V().currentTime : sec;
    if (playing) a.play().catch(() => {});
  }, { once: true });
  $$("#plAudioSel button").forEach((b) => b.classList.toggle("on", b.dataset.v === mode));
}

function setSubMode(m) {
  P.subMode = m;
  store.set("subMode", m);
  $$("#plSubSel button").forEach((b) => b.classList.toggle("on", b.dataset.v === m));
  P.cur = -2;
}

async function loadLines(j) {
  try { P.lines = await api.get(`/api/jobs/${j.id}/lines`); } catch { P.lines = []; }
  P.starts = P.lines.map((l) => l.start);
  const srcDir = isRtl(j.src_lang) ? "rtl" : "ltr", tgtDir = isRtl(j.tgt_lang) ? "rtl" : "ltr";
  $("#subTgt").dir = tgtDir;
  $("#subSrc").dir = srcDir;
  $("#plLineCount").textContent = P.lines.length ? t("player.lines", { n: num(P.lines.length) }) : "";
  $("#plLines").innerHTML = P.lines.map((l, i) => `
    <div class="line" data-i="${i}">
      <span class="t">${fmtTime(l.start, false)}</span>
      <span class="d ${tgtDir}" dir="${tgtDir}">${esc(l.tgt || "…")}</span>
      <span class="s ${srcDir}" dir="${srcDir}">${esc(l.src)}</span>
    </div>`).join("");
  $$("#plLines .line").forEach((el) => (el.onclick = () => { seek(P.lines[+el.dataset.i].start); if (master().paused) togglePlay(); }));
  P.cur = -2;
}

function updatePlayerChrome(j) {
  $$("#plAudioSel button").forEach((b) => (b.disabled = b.dataset.v === "dub" && !j.dub_ready));
  $$("#plSubSel button").forEach((b) => (b.disabled = b.dataset.v !== "off" && !P.lines.length && j.stages.transcribe < 1));
  $("#plExport").disabled = j.status !== "done";
  const proc = $("#plProc");
  if (j.status === "running") {
    proc.hidden = false;
    proc.className = "badge run";
    proc.textContent = `${j.stage ? t("stage." + j.stage) : t("player.processing")} · ${num(j.progress * 100)}%`;
  } else proc.hidden = true;
  $("#plReady").style.width = (j.subs_ready ? 100 : (j.stages.transcribe || 0) * 100) + "%";
}

function playerJobUpdate(j, prev) {
  P.job = j;
  updatePlayerChrome(j);
  const p = prev || {};
  if ((j.subs_ready && !p.subs_ready) || (j.stages.transcribe >= 1 && !(p.stages && p.stages.transcribe >= 1))) loadLines(j);
  if (j.dub_ready && !p.dub_ready) toast(t("toast.dub_ready"), "ok", 6000, { label: t("btn.play_dub"), fn: () => setAudio("dub") });
  if (j.video_ready && !p.video_ready && !P.hasVideo && j.video) {
    const sec = curTime();
    P.hasVideo = true;
    V().src = `/media/${j.id}/video`;
    V().addEventListener("loadedmetadata", () => { V().currentTime = sec; }, { once: true });
    $("#plNoVideo").hidden = true;
  }
}

function lineAt(sec) {
  let lo = 0, hi = P.starts.length - 1, ans = -1;
  while (lo <= hi) { const mid = (lo + hi) >> 1; if (P.starts[mid] <= sec) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
  return ans >= 0 && sec <= P.lines[ans].end + 0.35 ? ans : -1;
}

function tick(force) {
  if (!P.job) return;
  const m = master(), a = A(), sec = curTime(), d = duration();
  if (P.hasVideo && !m.paused && a.readyState >= 2 && Math.abs(a.currentTime - sec) > 0.25) a.currentTime = sec;
  $("#plStage").classList.toggle("paused", m.paused);
  $("#plPlay").innerHTML = ico(m.paused ? "play" : "pause");
  const f = d ? sec / d : 0;
  $("#plSeek").style.setProperty("--p", f * 100 + "%");
  $("#plTime").textContent = `${fmtTime(sec)} / ${fmtTime(d)}`;
  const i = lineAt(sec);
  if (i !== P.cur || force) {
    P.cur = i;
    const l = i >= 0 ? P.lines[i] : null;
    $("#subTgt").textContent = l && (P.subMode === "tgt" || P.subMode === "both") ? l.tgt : "";
    $("#subSrc").textContent = l && (P.subMode === "src" || P.subMode === "both") ? l.src : "";
    $$("#plLines .line.cur").forEach((el) => el.classList.remove("cur"));
    if (i >= 0) {
      const el = $(`#plLines .line[data-i="${i}"]`);
      if (el) {
        el.classList.add("cur");
        if (!$("#plLines").matches(":hover")) el.scrollIntoView({ block: "center", behavior: "smooth" });
      }
    }
  }
}

// ------------------------------------------------------------------ live
const L = { running: false, starting: false, segs: new Map(), lat: [], lvl: 0, lastSpeaking: null };

function fillLiveOptions() {
  const l = S.settings.live;
  langOptions($("#lSrc"), { value: $("#lSrc").value || l.src_lang });
  langOptions($("#lTgt"), { value: $("#lTgt").value || l.tgt_lang });
  voiceOptions($("#lVoice"), $("#lTgt").value, $("#lVoice").value || l.voice);
  if (!$("#lDub").dataset.init) { $("#lDub").checked = l.dub !== false; $("#lHalf").checked = l.half_duplex !== false; $("#lDub").dataset.init = 1; setSource(l.source === "system" ? "system" : "mic"); }
  else fillDevices();
}

function setSource(v) {
  $$("#lSource button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
  $("#lHalfWrap").hidden = v !== "mic";
  fillDevices();
  liveHint();
}
const liveSource = () => ($("#lSource button.on") || {}).dataset?.v || "mic";

function bindLive() {
  $$("#lSource button").forEach((b) => (b.onclick = () => setSource(b.dataset.v)));
  $("#lTgt").onchange = () => voiceOptions($("#lVoice"), $("#lTgt").value);
  $("#lSwap").onclick = () => {
    const a = $("#lSrc").value, b = $("#lTgt").value;
    $("#lSrc").value = b;
    $("#lTgt").value = a;
    voiceOptions($("#lVoice"), a);
  };
  $("#lStart").onclick = () => (L.running || L.starting ? stopLive() : startLive());
  $("#lClear").onclick = () => { L.segs.clear(); L.lat = []; $("#feed").replaceChildren($("#feedEmpty")); $("#feedEmpty").hidden = false; liveStats(); };
  ["#lDub", "#lOutput", "#lInput"].forEach((s) => $(s).addEventListener("change", liveHint));
}

async function loadDevices() {
  if (S.devices) return;
  try {
    S.devices = await api.get("/api/devices");
    fillDevices();
  } catch (e) {
    toast(t("toast.devices_failed", { e: e.message }), "err");
  }
}

function fillDevices() {
  const d = S.devices;
  if (!d || !S.settings) return;
  const src = liveSource();
  const list = src === "system" ? d.loopbacks : d.inputs;
  const def = src === "system" ? d.default_loopback : d.default_input;
  const saved = S.settings.live.source === src ? S.settings.live.input : null;
  const cur = $("#lInput").value ? Number($("#lInput").value) : null;
  $("#lInput").innerHTML = list.map((x) => `<option value="${x.id}">${esc(x.name.replace(" [Loopback]", ""))}${x.id === def ? " " + t("dev.default") : ""}</option>`).join("");
  const pick = [cur, saved, def].find((x) => list.some((y) => y.id === x));
  $("#lInput").value = String(pick ?? def);
  const curOut = $("#lOutput").value ? Number($("#lOutput").value) : S.settings.live.output;
  $("#lOutput").innerHTML = d.outputs.map((x) => `<option value="${x.id}">${esc(x.name)}${x.id === d.default_output ? " " + t("dev.default") : ""}</option>`).join("");
  $("#lOutput").value = String(d.outputs.some((x) => x.id === curOut) ? curOut : d.default_output);
  liveHint();
}

function liveHint() {
  const h = $("#lHint");
  const dub = $("#lDub").checked;
  let msg = "";
  if (dub && liveSource() === "system" && S.devices && Number($("#lOutput").value) === S.devices.default_output) msg = t("live.hint_system");
  else if (dub && liveSource() === "mic") msg = t("live.hint_mic");
  h.textContent = msg;
  h.classList.toggle("show", !!msg);
}

async function startLive() {
  const body = {
    source: liveSource(),
    input: $("#lInput").value === "" ? null : Number($("#lInput").value),
    output: $("#lOutput").value === "" ? null : Number($("#lOutput").value),
    src_lang: $("#lSrc").value,
    tgt_lang: $("#lTgt").value,
    voice: $("#lVoice").value,
    dub: $("#lDub").checked,
    half_duplex: $("#lHalf").checked,
  };
  Object.assign(S.settings.live, body);
  liveState({ running: false, starting: true });
  try { await api.post("/api/live/start", body); } catch (e) { toast(e.message, "err"); liveState({ running: false }); }
}

async function stopLive() {
  try { await api.post("/api/live/stop"); } catch {}
  liveState({ running: false });
}

function liveState(ev) {
  L.running = !!ev.running;
  L.starting = !!ev.starting;
  if (ev.device !== undefined) L.device = ev.device;
  const orb = $("#lStart");
  orb.classList.toggle("live", L.running);
  orb.classList.toggle("busy", L.starting);
  $("#lStartIcon").dataset.icon = L.running ? "stop" : "mic";
  hydrateIcons($("#lStart"));
  $("#lState").textContent = t(L.starting ? "live.starting" : L.running ? "live.running" : "live.idle");
  $("#lDevice").textContent = L.running && L.device ? L.device : "";
  if (ev.running && ev.src_lang) {  // reflect what is actually running (it may have been started elsewhere)
    $("#lSrc").value = ev.src_lang;
    $("#lTgt").value = ev.tgt_lang;
  }
  if (L.running) refreshStatus();
}

function liveLevel(ev) {
  L.lvl = L.lvl * 0.6 + Math.min(1, ev.rms * 9) * 0.4;
  const orb = $("#lStart");
  orb.style.setProperty("--lvl", L.lvl.toFixed(3));
  orb.classList.toggle("speech", !!ev.speech);
}

function liveSeg(ev) {
  let s = L.segs.get(ev.id);
  if (!s) {
    if (ev.stage === "empty") return;
    $("#feedEmpty").hidden = true;
    const el = document.createElement("div");
    el.className = "utt";
    el.innerHTML = `<div class="src" dir="auto"><span class="eq"><i></i><i></i><i></i></span> <span class="muted">${esc(t("live.listening"))}</span></div>
      <div class="tgt pending" dir="auto"></div><div class="meta"></div>`;
    $("#feed").appendChild(el);
    s = { el, stage: "heard" };
    L.segs.set(ev.id, s);
  }
  const el = s.el;
  const src = $(".src", el), tgt = $(".tgt", el), meta = $(".meta", el);
  if (ev.stage === "empty") { el.remove(); L.segs.delete(ev.id); }
  else if (ev.stage === "text") {
    src.textContent = ev.src;
    tgt.innerHTML = `<span class="eq"><i></i><i></i><i></i></span> ${esc(t("live.translating"))}`;
  } else if (ev.stage === "translated") {
    tgt.className = "tgt";
    tgt.textContent = ev.tgt || "—";
    meta.innerHTML = `<span class="badge">${ico("clock")}${t("unit.s", { n: num(ev.t, 1) })}</span>`;
    L.lat.push(ev.t);
  } else if (ev.stage === "speaking") {
    if (L.lastSpeaking && L.lastSpeaking !== el) L.lastSpeaking.classList.remove("speaking");
    el.classList.add("speaking");
    L.lastSpeaking = el;
    meta.insertAdjacentHTML("beforeend", `<span class="badge ok">${ico("volume")}${ev.speed > 1.01 ? num(ev.speed, 2) + "×" : t("live.playing")}</span>`);
    setTimeout(() => el.classList.remove("speaking"), 4000);
  }
  s.stage = ev.stage;
  el.scrollIntoView({ block: "end", behavior: "smooth" });
  liveStats();
}

function liveStats() {
  const n = [...L.segs.values()].length;
  $("#stCount").textContent = num(n);
  const lat = L.lat.slice(-10);
  $("#stLat").textContent = lat.length ? t("unit.s", { n: num(lat.reduce((a, b) => a + b, 0) / lat.length, 1) }) : "—";
  $("#stQueue").textContent = num([...L.segs.values()].filter((s) => s.stage === "heard" || s.stage === "text").length);
}

// ------------------------------------------------------------------ settings + model manager
const M = { items: [], sel: new Set(), free: 0 };
const GROUPS = ["asr", "mt", "tts", "core"];
const mTitle = (i) => (RTL() ? i.title : i.title_en || i.title);
const mDesc = (i) => (RTL() ? i.desc : i.desc_en || i.desc);

function bindSettings() {
  $("#btnDownload").onclick = async () => {
    if (!M.sel.size) return toast(t("toast.select_models"), "info");
    try {
      await api.post("/api/models/download", { keys: [...M.sel] });
      M.sel.clear();
      loadModels();
    } catch (e) { toast(e.message, "err"); }
  };
  $("#mSelAll").onchange = (e) => {
    M.sel = new Set(e.target.checked ? M.items.filter((i) => !i.installed && !i.dl).map((i) => i.key) : []);
    renderModels();
  };
  bindGemini();
  $("#sGpu").onchange = async (e) => {
    S.settings = await api.post("/api/settings", { gpu: e.target.checked });
    toast(t("toast.after_restart"), "info");
  };
}

async function loadModels() {
  try {
    const r = await api.get("/api/models");
    M.items = r.items;
    M.free = r.free_bytes;
    renderModels();
    renderBanner();
  } catch {}
}

function renderModels() {
  const list = $("#modelList");
  if (!list || !M.items.length) return;
  const html = [];
  for (const g of GROUPS) {
    const items = M.items.filter((i) => i.group === g);
    if (!items.length) continue;
    html.push(`<div class="mgroup">${t("group." + g)}</div>`);
    for (const i of items) html.push(modelRow(i));
  }
  list.innerHTML = html.join("");
  list.querySelectorAll("[data-sel]").forEach((b) => (b.onclick = () => {
    const k = b.dataset.sel;
    M.sel.has(k) ? M.sel.delete(k) : M.sel.add(k);
    renderModels();
  }));
  list.querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = () => api.post(`/api/models/${b.dataset.cancel}/cancel`)));
  list.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
    const it = M.items.find((x) => x.key === b.dataset.del);
    if (!confirm(t("confirm.delete_model", { title: mTitle(it), size: fmtSize(it.size_mb) }))) return;
    try { await api.del(`/api/models/${it.key}`); } catch (e) { toast(e.message, "err"); }
  }));
  list.querySelectorAll("[data-retry]").forEach((b) => (b.onclick = () => api.post("/api/models/download", { keys: [b.dataset.retry] })));
  const total = M.items.filter((i) => M.sel.has(i.key)).reduce((a, i) => a + i.size_mb, 0);
  $("#selSize").textContent = M.sel.size ? t("models.selected", { n: num(M.sel.size), size: fmtSize(total) }) : "";
  $("#btnDownload").disabled = !M.sel.size;
  const notInstalled = M.items.filter((i) => !i.installed && !i.dl);
  $("#mSelAll").checked = notInstalled.length > 0 && notInstalled.every((i) => M.sel.has(i.key));
  $("#mSelAll").disabled = !notInstalled.length;
  $("#diskFree").textContent = M.free ? t("models.free", { size: fmtBytes(M.free) }) : "";
}

function modelRow(i) {
  const d = i.dl;
  const sel = M.sel.has(i.key);
  let box, side, bar = "";
  if (i.installed) {
    box = `<span class="cbox ok">${ico("check")}</span>`;
    side = `<span class="badge ok">${t("models.installed")}</span>${i.required ? "" : `<button class="icon-btn" data-del="${i.key}" title="${esc(t("btn.delete"))}">${iconSvg("trash")}</button>`}`;
  } else if (d && (d.status === "downloading" || d.status === "queued")) {
    box = `<span class="cbox">${ico("download")}</span>`;
    const pct = d.total ? (100 * d.done) / d.total : 0;
    side = `<button class="btn sm ghost" data-cancel="${i.key}">${ico("x")}${t("btn.cancel")}</button>`;
    bar = `<div class="bar"><div class="progress run"><div style="width:${pct.toFixed(1)}%"></div></div>
      <div class="meta"><span>${d.status === "queued" ? t("models.queued") : t("models.progress", { pct: num(pct), done: fmtBytes(d.done), total: fmtBytes(d.total) })}</span>
      <span>${d.status === "downloading" && d.speed ? t("models.speed", { n: num(d.speed / 1e6, 1) }) + eta(d) : ""}</span></div></div>`;
  } else if (d && d.status === "error") {
    box = `<button class="cbox" data-sel="${i.key}">${ico("check")}</button>`;
    side = `<button class="btn sm" data-retry="${i.key}">${ico("refresh")}${t("btn.retry")}</button>`;
    bar = `<div class="err">${esc(d.error)}</div>`;
  } else {
    box = `<button class="cbox" data-sel="${i.key}" aria-label="${esc(t("models.select"))}">${ico("check")}</button>`;
    side = `<span class="badge">${t("models.not_installed")}</span>`;
  }
  return `<div class="model ${sel ? "sel" : ""} ${i.installed ? "done" : ""}" data-key="${i.key}">
    ${box}
    <div class="name"><b>${esc(mTitle(i))}</b>${i.required ? `<span class="req">${t("models.required")}</span>` : ""}<small>${esc(mDesc(i))} · <span class="size">${fmtSize(i.size_mb)}</span></small></div>
    <div class="side">${side}</div>${bar}</div>`;
}

function eta(d) {
  if (!d.speed || !d.total) return "";
  const s = (d.total - d.done) / d.speed;
  return s > 90 ? t("models.eta_min", { n: num(Math.ceil(s / 60)) }) : t("models.eta_sec", { n: num(Math.ceil(s)) });
}

function onDownloadEvent(ev) {
  const it = M.items.find((x) => x.key === ev.key);
  if (!it) return loadModels();
  it.dl = ev.state;
  if (ev.installed) {
    it.installed = true;
    toast(t("toast.model_installed", { title: mTitle(it) }), "ok");
  }
  renderModels();
  renderBanner();
}

async function onModelsChanged() {
  await refreshStatus();
  fillMovieOptions();
  fillLiveOptions();
  loadModels();
}

function renderBanner() {
  const missing = M.items.filter((i) => i.required && !i.installed);
  $$("[data-banner]").forEach((b) => {
    if (!missing.length) { b.hidden = true; return; }
    b.hidden = false;
    const need = missing.reduce((a, i) => a + i.size_mb, 0);
    const busy = missing.filter((i) => i.dl && i.dl.status !== "error");
    let prog = "";
    if (busy.length) {
      const tot = busy.reduce((a, i) => a + (i.dl.total || i.size_mb * 1e6), 0);
      const done = busy.reduce((a, i) => a + (i.dl.done || 0), 0);
      prog = `<div class="progress run"><div style="width:${((100 * done) / tot).toFixed(1)}%"></div></div>`;
    }
    b.innerHTML = `<span class="ic big">${iconSvg("download")}</span>
      <div class="txt"><b>${t(busy.length ? "banner.downloading" : "banner.need")}</b>
       <span>${missing.map((i) => esc(mTitle(i))).join(RTL() ? "، " : ", ")} · ${fmtSize(need)}</span>${prog}</div>
       ${busy.length === missing.length ? `<button class="btn sm ghost" data-go>${t("banner.details")}</button>`
         : `<button class="btn primary sm" data-get>${ico("download")}${t("banner.get")}</button><button class="btn sm ghost" data-go>${t("banner.manual")}</button>`}`;
    const g = b.querySelector("[data-get]");
    if (g) g.onclick = () => api.post("/api/models/download", { keys: missing.map((i) => i.key) });
    b.querySelector("[data-go]").onclick = () => go("settings");
  });
}

function renderSettings() {
  const st = S.status;
  if (!st) return;
  const dev = (d) => t(d === "cuda" || d === "gpu" ? "dev.gpu" : d === "cpu" ? "dev.cpu" : "dev.not_loaded");
  $("#hwList").innerHTML = `
    <dt>${t("hw.gpu")}</dt><dd>${esc(st.gpu || t("hw.not_found"))}</dd>
    <dt>CUDA</dt><dd>${t(st.cuda > 0 ? "hw.on" : "hw.off")}</dd>
    <dt>${t("hw.asr")}</dt><dd>${dev(st.asr_device)}</dd>
    <dt>${t("hw.mt")}</dt><dd>${st.mt_running ? dev(st.mt_device) + " · " + t("hw.running") : t("hw.mt_off")}</dd>
    <dt>FFmpeg</dt><dd>${t(st.models.ffmpeg ? "hw.ffmpeg_ok" : "hw.ffmpeg_missing")}</dd>`;
  $("#pathList").innerHTML = `<dt>${t("paths.app")}</dt><dd class="ltr">${esc(st.paths.root)}</dd><dt>${t("paths.models")}</dt><dd class="ltr">${esc(st.paths.models)}</dd><dt>${t("paths.data")}</dt><dd class="ltr">${esc(st.paths.data)}</dd>`;
  $("#sGpu").checked = S.settings ? S.settings.gpu !== false : true;
  renderGemini();
}

// ------------------------------------------------------------------ Gemini (optional, online)
function renderGemini() {
  const g = (S.settings && S.settings.gemini) || {};
  const on = gemOn();
  $("#gemState").innerHTML = on
    ? `<span class="badge ok">${ico("check")}${esc(t("gem.on", { hint: g.key_hint || "" }))}</span>`
    : `<span class="badge">${esc(t("gem.off"))}</span>`;
  $("#gKey").placeholder = on ? t("gem.key_saved", { hint: g.key_hint || "" }) : "AIza…";
  $("#gRemove").hidden = !on || g.key_hint === "env";
  $("#gTtsModel").value = g.tts_model || "gemini-3.8-flash-lite-tts";
  $("#gTextModel").value = g.text_model || "gemini-3.5-flash-lite";
  if (document.activeElement !== $("#gStyle")) $("#gStyle").value = g.style || "";
  const keep = $("#gVoice").value;
  $("#gVoice").innerHTML = S.voices.filter((v) => v.online).map((v) => `<option value="${v.id.slice(7)}">${esc(voiceLabel(v))}</option>`).join("");
  if (keep) $("#gVoice").value = keep;
  if (!$("#gLang").dataset.init) { $("#gLang").value = LANG; $("#gLang").dataset.init = 1; }
  ["gVoice", "gLang", "gPlay", "gTest"].forEach((id) => ($("#" + id).disabled = !on));
}

async function saveGemini(patch) {
  S.settings = await api.post("/api/settings", { gemini: patch });
  await refreshStatus();
  fillMovieOptions();
  renderGemini();
}

function bindGemini() {
  $("#gSave").onclick = async () => {
    const k = $("#gKey").value.trim();
    if (!k) return $("#gKey").focus();
    try {
      await saveGemini({ api_key: k });
      $("#gKey").value = "";
      toast(t("gem.saved"), "ok", 6000);
    } catch (e) { toast(e.message, "err"); }
  };
  $("#gKey").onkeydown = (e) => { if (e.key === "Enter") $("#gSave").click(); };
  $("#gRemove").onclick = async () => { if (confirm(t("gem.confirm_remove"))) await saveGemini({ api_key: "" }); };
  $("#gTtsModel").onchange = () => saveGemini({ tts_model: $("#gTtsModel").value });
  $("#gTextModel").onchange = () => saveGemini({ text_model: $("#gTextModel").value });
  $("#gStyle").onchange = () => saveGemini({ style: $("#gStyle").value.trim() });
  $("#gPlay").onclick = async () => {
    const b = $("#gPlay");
    b.disabled = true;
    try {
      const r = await fetch(`/api/gemini/sample?voice=${encodeURIComponent($("#gVoice").value)}&lang=${$("#gLang").value}`);
      if (!r.ok) { let d = r.statusText; try { d = (await r.json()).detail; } catch {} throw new Error(tErr(d)); }
      const a = $("#gAudio") || Object.assign(document.body.appendChild(document.createElement("audio")), { id: "gAudio" });
      if (a.src) URL.revokeObjectURL(a.src);
      a.src = URL.createObjectURL(await r.blob());
      await a.play();
    } catch (e) { toast(e.message, "err", 7000); }
    b.disabled = false;
  };
  $("#gTest").onclick = async () => {
    const out = $("#gTestOut");
    out.hidden = false;
    out.className = "span2 muted gem-out";
    out.textContent = t("gem.testing");
    $("#gTest").disabled = true;
    try {
      const r = await api.post("/api/gemini/test");
      out.classList.add(r.ok ? "ok" : "err");
      out.textContent = r.ok
        ? `${t("gem.test_ok", { text: num(r.text_ms / 1000, 1), tts: num(r.tts_ms / 1000, 1) })} · ${r.translation}`
        : tErr(r.error) + (r.info ? ` · ${r.info}` : "");
    } catch (e) { out.classList.add("err"); out.textContent = e.message; }
    $("#gTest").disabled = false;
  };
}

boot();
