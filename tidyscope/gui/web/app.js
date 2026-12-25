/* TidyScope — the window. Talks to Python through window.pywebview.api (see gui/window.py):
   poll() brings views/state/dialogs, call(tab, action, payload) sends what the user did.
   Every text comes from Python (translated there); this file has no language of its own. */
"use strict";

window.__tsErrors = [];   // read by the automatic tests
addEventListener("error", (e) => window.__tsErrors.push(String(e.message)));
addEventListener("unhandledrejection", (e) => window.__tsErrors.push(String(e.reason)));

const NS = "http://www.w3.org/2000/svg";
// pywebview serves the page from its own local server; anywhere else (a browser preview) shows sample data
const MOCK = /[?&]mock\b/.test(location.search) || !(location.protocol === "http:" && /^(127\.0\.0\.1|localhost)$/.test(location.hostname));
const HUES = { summary: 265, space: 215, cache: 178, dev: 300, programs: 250, startup: 25, updates: 200, dups: 330, large: 60, clutter: 130, history: 285 };
const TILE_ICONS = { startup: "startup", updates: "update", programs: "apps" };
const DIALOG_ICONS = { question: ["q", "var(--accent-2)"], warning: ["warn", "var(--check)"], error: ["warn", "var(--careful)"],
  info: ["info", "var(--accent-2)"], done: ["ok", "var(--safe)"] };

let api = null;
let S = {};                       // translated fixed texts
const st = {
  info: null, state: {}, tabs: {}, current: "summary", serverCurrent: null,
  hl: {}, anchor: {}, detailsFor: {}, scroll: {}, sorted: {}, settingsOpen: false,
};
const dirty = { state: false, tabs: new Set(), all: false };
let mounted = null;               // { tab, kind, comp }

/* ───────────────────────── tiny helpers ───────────────────────── */
const $ = (s, r = document) => r.querySelector(s);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t = (k) => (S[k] !== undefined ? S[k] : k);
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k === "style") el.style.cssText = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(3)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
function icon(name) {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  const u = document.createElementNS(NS, "use");
  u.setAttribute("href", "#i-" + name);
  s.append(u);
  return s;
}
function svg(tag, attrs, parent) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
  if (parent) parent.append(el);
  return el;
}
function call(tab, action, payload) {
  try { api.call(tab, action, payload || {}); } catch (e) { console.error(e); }
}
function rowHeight() {
  return parseInt(getComputedStyle(document.documentElement).getPropertyValue("--row"), 10) || 44;
}
function splitAmount(text) {
  const m = /^([\d\s\u00a0.,]+)\s*(\S+)$/.exec(String(text || "").trim());
  if (!m) return null;
  const raw = m[1].replace(/[\s\u00a0]/g, "");
  const sep = raw.includes(",") ? "," : ".";
  const dec = (raw.split(/[.,]/)[1] || "").length;
  return { num: parseFloat(raw.replace(",", ".")), dec, sep, unit: m[2] };
}
function fmtNum(n, dec, sep) {
  return n.toFixed(dec).replace(".", sep);
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch (e) {
    const ta = h("textarea", { style: "position:fixed;opacity:0" }); ta.value = text; document.body.append(ta);
    ta.select(); document.execCommand("copy"); ta.remove();
  }
}
function toast(text) {
  const el = h("div", { class: "toast", text });
  $("#toasts").append(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 400); }, 2600);
}

/* ───────────────────────── boot and messages ───────────────────────── */
async function boot() {
  api = MOCK ? new MockApi() : window.pywebview.api;
  const info = await api.init();
  st.info = info;
  S = info.strings || {};
  st.current = info.current || info.tabs[0].id;
  document.documentElement.lang = info.lang || "pl";
  document.title = S.windowTitle || info.app;
  st.icons = Object.fromEntries(info.tabs.map((x) => [x.id, x.icon]));
  buildRail(info.tabs);
  staticTexts();
  bindGlobal();
  setHue(st.current);
  document.body.classList.remove("booting");
  pump();
}
function staticTexts() {
  $("#cancel-btn").textContent = t("cancel");
  $("#search-input").placeholder = t("search").replace(/:$/, "") + "…";
  $("#search").dataset.tip = t("searchTip");
  $("#search-clear").dataset.tip = t("clearSearch");
  $("#settings-tip").textContent = t("settings");
}
async function pump() {
  for (;;) {
    let msgs;
    try { msgs = await api.poll(); }
    catch (e) { console.error(e); await sleep(500); continue; }
    for (const m of msgs || []) receive(m);
  }
}
function receive(m) {
  if (m.kind === "state") { st.state = m.data; dirty.state = true; applyMotion(); }
  else if (m.kind === "tab") { st.tabs[m.data.id] = m.data; dirty.tabs.add(m.data.id); }
  else if (m.kind === "checks") { applyChecks(m.data); return; }
  else if (m.kind === "dialog") { showDialog(m.data); return; }
  schedule();
}
/* motion: TidyScope's own setting – “on” even when Windows' animation effects are off (they are off on many PCs) */
function calm() {
  const m = (st.state && st.state.motion) || "on";
  return m === "off" || (m === "auto" && matchMedia("(prefers-reduced-motion: reduce)").matches);
}
function applyMotion() {
  document.body.classList.toggle("calm", calm());
  if (mounted && mounted.comp.wake) mounted.comp.wake();
}

/* only the selection changed: patch the stored view instead of receiving every row again */
function applyChecks(d) {
  const v = st.tabs[d.id];
  if (!v || !v.list) return;
  const on = new Set(d.checked);
  for (const r of v.list.rows) {
    if (r.kids) for (const k of r.kids) k.checked = on.has(k.id);
    else r.checked = on.has(r.id);
  }
  v.list.summary = d.summary;
  if (mounted && mounted.tab === d.id && mounted.comp.onChecks) mounted.comp.onChecks();
}
let frame = 0;
function schedule() {
  if (!frame) frame = requestAnimationFrame(() => { frame = 0; render(); });
}
function render() {
  if (dirty.state) {
    dirty.state = false;
    const sc = st.state.current;
    if (sc && sc !== st.serverCurrent) {          // Python switched the tab (e.g. “Show” on the summary)
      st.serverCurrent = sc;
      if (sc !== st.current) switchTab(sc, false);
    }
    renderState();
  }
  if (dirty.tabs.has(st.current) || dirty.all) renderTab(false);
  dirty.tabs.clear();
  dirty.all = false;
}

/* ───────────────────────── rail ───────────────────────── */
function buildRail(tabs) {
  const rail = $("#rail");
  tabs.forEach((tab, i) => {
    const b = h("button", { class: "rail-btn", "data-id": tab.id, "aria-label": tab.title },
      icon(tab.icon), h("span", { class: "tip", text: tab.title + (i < 9 ? `   Ctrl+${i + 1}` : "") }));
    b.addEventListener("click", () => switchTab(tab.id, true));
    b.addEventListener("mouseenter", () => placeTip(b));
    rail.append(b);
  });
  $("#settings-btn").addEventListener("mouseenter", () => placeTip($("#settings-btn")));
  movePill();
}
function placeTip(btn) {
  const tip = btn.querySelector(".tip");
  if (tip) { const r = btn.getBoundingClientRect(); tip.style.top = (r.top + r.height / 2 - 13) + "px"; }
}
function movePill() {
  const b = $(`#rail .rail-btn[data-id="${st.current}"]`);
  document.querySelectorAll("#rail .rail-btn").forEach((x) => x.classList.toggle("on", x === b));
  if (b) $("#pill").style.translate = `0 ${b.offsetTop}px`;
}
function setHue(tab) {
  document.body.style.setProperty("--h", HUES[tab] || 265);
}
function switchTab(id, user) {
  if (!st.info.tabs.some((x) => x.id === id)) return;
  if (mounted && mounted.comp && mounted.comp.saveScroll) mounted.comp.saveScroll();
  st.current = id;
  if (user) { api.select_tab(id); closeSettings(); }
  movePill();
  setHue(id);
  const go = () => renderTab(true);
  if (document.startViewTransition && !calm()) document.startViewTransition(go);
  else go();
}

/* ───────────────────────── state (top bar, status) ───────────────────────── */
let lastStatus = "";
function renderState() {
  const s = st.state;
  $("#busy").hidden = !s.busy;
  $("#busy-text").textContent = s.task || "";
  $("#busy-text").dataset.tip = s.status || "";
  $("#progress-line").classList.toggle("on", !!s.busy);
  const status = $("#status");
  if (s.status !== lastStatus) {
    lastStatus = s.status;
    status.textContent = s.status || "";
    status.classList.remove("flash"); void status.offsetWidth; status.classList.add("flash");
  }
  const rel = $("#release-chip");
  rel.hidden = !s.release; rel.textContent = s.release || "";
  $("#disk-chip").textContent = [s.disk, s.bin].filter(Boolean).join("   •   ");
  if (st.settingsOpen) renderSettings();
  if (mounted && mounted.comp && mounted.comp.onState) mounted.comp.onState(s);
}

/* ───────────────────────── a tab ───────────────────────── */
function renderTab(full) {
  const v = st.tabs[st.current];
  if (!v) { $("#title").textContent = (st.info.tabs.find((x) => x.id === st.current) || {}).title || ""; return; }
  $("#title").textContent = v.title;
  const intro = $("#intro");
  if (intro.textContent !== v.intro) { intro.textContent = v.intro; intro.classList.remove("open"); }
  renderSearch(v);
  renderToolbar(v, full);
  const kind = v.kind;
  if (full || !mounted || mounted.tab !== v.id || mounted.kind !== kind) {
    const view = $("#view");
    view.replaceChildren();
    const comp = kind === "summary" ? new SummaryView(view) : kind === "map" ? new MapView(view, v.id) : new ListView(view, v.id, kind);
    mounted = { tab: v.id, kind, comp };
    comp.update(v, true);
  } else {
    mounted.comp.update(v, false);
  }
}
function renderSearch(v) {
  const box = $("#search"), input = $("#search-input");
  const on = !!v.list;
  box.classList.toggle("off", !on);
  if (document.activeElement !== input) input.value = on ? (v.list.filter || "") : "";
  $("#search-clear").hidden = !input.value;
}
let toolbarKey = "";
function renderToolbar(v, full) {
  const key = v.id + "|" + JSON.stringify(v.controls) + "|" + v.info;
  if (!full && key === toolbarKey) return;
  toolbarKey = key;
  const bar = $("#toolbar");
  bar.replaceChildren(...(v.controls || []).map((c) => buildControl(v.id, c)).filter(Boolean));
}
function buildControl(tab, c) {
  const tip = c.tip || null;
  const set = (value) => call(tab, "set", { id: c.id, value });
  switch (c.kind) {
    case "folder": {
      const input = h("input", { type: "text", spellcheck: "false", value: c.value || "" });
      input.addEventListener("change", () => set(input.value));
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") { set(input.value); call(tab, "refresh"); } });
      return h("div", { class: "field grow", "data-tip": tip }, icon("folder"), input,
        h("button", { class: "in-btn", text: c.button || "…", onclick: () => call(tab, "pick", { id: c.id }) }));
    }
    case "python": {
      const listId = "dl-" + tab + "-" + c.id;
      const input = h("input", { type: "text", spellcheck: "false", value: c.value || "", list: listId });
      input.addEventListener("change", () => set(input.value));
      return h("div", { class: "field grow", "data-tip": tip }, h("span", { class: "ctl-label", text: c.label || "" }), input,
        h("datalist", { id: listId }, (c.options || []).map((o) => h("option", { value: o }))),
        h("button", { class: "in-btn", text: "…", onclick: () => call(tab, "pick", { id: c.id }) }));
    }
    case "select": {
      const sel = h("select", {}, (c.options || []).map((o) => h("option", { value: o, text: o, selected: o === c.value })));
      sel.addEventListener("change", () => set(sel.value));
      return h("div", { class: "field", "data-tip": tip }, c.label ? h("span", { class: "ctl-label", text: c.label }) : null, sel);
    }
    case "toggle": {
      const cb = h("input", { type: "checkbox", checked: !!c.value });
      cb.addEventListener("change", () => set(cb.checked));
      return h("label", { class: "switch", "data-tip": tip }, cb, h("span", { class: "knob" }), h("span", { text: c.label || "" }));
    }
    case "button":
      return h("button", { class: "btn" + (c.primary ? " primary" : ""), "data-tip": tip, onclick: () => call(tab, c.id) }, c.text);
    case "segments": {
      const key = tab + ":" + c.id;
      const pill = h("i", { class: "seg-pill" });
      const wrap = h("div", { class: "segs", role: "tablist", "data-tip": tip }, pill);
      for (const o of c.options || []) {
        const b = h("button", { class: "seg" + (o.value === c.value ? " on" : ""), role: "tab" },
          o.tone ? h("i", { class: "seg-dot t-" + o.tone }) : null, h("span", { text: o.label }),
          o.count === null || o.count === undefined ? null : h("b", { text: String(o.count) }));
        b.addEventListener("click", () => {
          if (b.classList.contains("on")) return;
          wrap.querySelectorAll(".seg").forEach((x) => x.classList.toggle("on", x === b));
          placeSegPill(wrap, key);
          set(o.value);
        });
        wrap.append(b);
      }
      requestAnimationFrame(() => placeSegPill(wrap, key));
      return wrap;
    }
    case "note":
      return c.text ? h("span", { class: "note", text: c.text }) : null;
    case "label":
      return h("span", { class: "ctl-label", text: c.text || "" });
    default:
      return null;
  }
}

const segPos = {};
function placeSegPill(wrap, key) {
  const on = wrap.querySelector(".seg.on"), pill = wrap.querySelector(".seg-pill");
  if (!on || !pill) return;
  const to = { x: on.offsetLeft, w: on.offsetWidth };
  const from = segPos[key];
  if (from && (from.x !== to.x || from.w !== to.w) && !pill.style.width) {   // a rebuilt switch: slide from where it was
    pill.style.transition = "none";
    pill.style.transform = `translateX(${from.x}px)`; pill.style.width = from.w + "px";
    void pill.offsetWidth;
    pill.style.transition = "";
  }
  pill.style.transform = `translateX(${to.x}px)`; pill.style.width = to.w + "px";
  segPos[key] = to;
}

/* ───────────────────────── list / tree ───────────────────────── */
/* the picture of an empty list: the tab's icon on a glass tile, ripples and orbiting sparks; a radar sweep while working */
function emptyArt(mode, tabIcon) {
  const glyph = mode === "done" ? "ok" : mode === "nomatch" ? "search" : tabIcon;
  const art = h("div", { class: "e-art", "aria-hidden": "true" },
    h("i", { class: "e-ring" }), h("i", { class: "e-ring" }), h("i", { class: "e-ring" }),
    mode === "busy" ? h("i", { class: "e-sweep" }) : null,
    h("div", { class: "e-sparks" }, h("i"), h("i"), h("i"), h("i")),
    h("div", { class: "e-tile" }, icon(glyph)));
  art.addEventListener("pointermove", (e) => {
    const r = art.getBoundingClientRect();
    art.style.setProperty("--ry", ((e.clientX - r.left) / r.width - .5) * 24 + "deg");
    art.style.setProperty("--rx", -((e.clientY - r.top) / r.height - .5) * 24 + "deg");
  });
  art.addEventListener("pointerleave", () => { art.style.setProperty("--rx", "0deg"); art.style.setProperty("--ry", "0deg"); });
  return art;
}

class ListView {
  constructor(host, tab, kind) {
    this.tab = tab; this.kind = kind; this.items = []; this.v = null; this.range = [-1, -1];
    this.card = h("div", { class: "card listcard" });
    this.thead = h("div", { class: "thead" });
    this.body = h("div", { class: "vbody", tabindex: "0" });
    this.space = h("div", { class: "vspace" });
    this.empty = h("div", { class: "empty", hidden: true });
    this.body.append(this.space, this.empty);
    this.dock = h("div", { class: "dock" });
    this.note = h("div", { class: "list-note", hidden: true });
    this.card.append(this.note, this.thead, this.body, this.dock);
    this.panel = h("aside", { class: "card details closed" });
    host.append(this.card, this.panel);
    host.classList.remove("enter"); void host.offsetWidth; host.classList.add("enter");
    this.body.addEventListener("scroll", () => this.paint());
    this.space.addEventListener("click", (e) => this.onClick(e));
    this.space.addEventListener("dblclick", (e) => this.onDbl(e));
    this.space.addEventListener("contextmenu", (e) => this.onMenu(e));
    this.body.addEventListener("keydown", (e) => this.onKey(e));
    this.thead.addEventListener("click", (e) => this.onHead(e));
    new ResizeObserver(() => this.paint(true)).observe(this.body);
    if (!st.hl[tab]) st.hl[tab] = new Set();
  }
  saveScroll() { st.scroll[this.tab] = this.body.scrollTop; }
  get tree() { return this.kind === "tree"; }

  update(v, first) {
    this.v = v;
    if (this.tree) this.fromTree(v.extra || {}); else this.fromList(v.list);
    this.header();
    this.renderDock();
    this.paint(true);
    if (first) {
      this.body.scrollTop = st.scroll[this.tab] || 0;
      const id = st.detailsFor[this.tab];
      if (id) this.showDetails(id); else this.renderDetails(null);
    } else if (st.detailsFor[this.tab]) {
      clearTimeout(this._dt);
      this._dt = setTimeout(() => this.showDetails(st.detailsFor[this.tab], true), 160);
    }
  }
  onState() { this.renderEmpty(); }

  fromList(list) {
    this.list = list;
    this.cols = list.columns;
    this.selectable = list.selectable;
    this.note.hidden = !list.note;
    if (list.note) this.note.replaceChildren(icon("history"), h("span", { text: list.note }));
    const items = [];
    for (const r of list.rows) {
      if (r.group) {
        let can = 0, on = 0;
        for (const k of r.kids) if (k.checkable) { can++; if (k.checked) on++; }
        items.push({ row: r, depth: 0, can, on });
        if (r.open) for (const k of r.kids) items.push({ row: k, depth: 1, parent: r });
      } else items.push({ row: r, depth: 0 });
    }
    this.items = items;
    if (list.selected && !st.hl[this.tab].size) st.hl[this.tab] = new Set([list.selected]);
  }
  fromTree(x) {
    this.list = null;
    this.cols = (x.columns || []).map((c, i) => ({ ...c, index: i, tech: false }));
    this.selectable = false;
    const items = [];
    const walk = (node, depth) => {
      items.push({ row: node, depth, node: true });
      if (node.open && node.kids) {
        for (const k of node.kids) walk(k, depth + 1);
        if (node.rest) items.push({ row: { id: node.id + ":rest", label: node.rest.label, size: node.rest.size, rest: true }, depth: depth + 1, node: true });
      }
    };
    if (x.root) walk(x.root, 0);
    this.items = items;
    this.treeEmpty = x.empty || "";
    if (x.selected) st.hl[this.tab] = new Set([x.selected]);
  }
  template() {
    const cols = this.cols.map((c, i) => {
      if (this.list && this.list.risk && c.index === 1) return "minmax(92px, .9fr)";
      if (this.tree && c.index === 2) return "minmax(112px, .8fr)";
      const w = Math.max(.5, (c.width || 100) / 100);
      return i === 0 ? `minmax(140px, ${w}fr)` : c.align === "e" ? `minmax(72px, ${w}fr)` : `minmax(0, ${w}fr)`;
    }).join(" ");
    return (this.selectable ? "24px " : "") + cols;
  }
  header() {
    const tpl = this.template();
    const key = tpl + this.cols.map((c) => c.title).join("|") + (this.list ? this.list.selectAll : "");
    this.tpl = tpl;
    if (this._hk === key) { this.headTick(); return; }
    this._hk = key;
    this.thead.style.gridTemplateColumns = tpl;
    const cells = [];
    if (this.selectable) {
      this.headTickEl = h("button", { class: "tick", "data-act": "all", hidden: !this.list.selectAll });
      cells.push(this.headTickEl);
    }
    this.cols.forEach((c) => {
      const th = h("div", { class: "th" + (c.align === "e" ? " e" : ""), "data-col": c.index, "data-tip": c.tip || null },
        h("span", { text: c.title }), this.tree ? null : icon("sort"));
      if (st.sorted[this.tab] === c.index) th.classList.add("sorted");
      cells.push(th);
    });
    this.thead.replaceChildren(...cells);
    this.headTick();
  }
  headTick() {
    if (!this.headTickEl || !this.list) return;
    let can = 0, on = 0;
    for (const it of this.items) {
      const r = it.row;
      if (r.group) { can += it.can; on += it.on; } else if (r.checkable && it.depth === 0) { can++; if (r.checked) on++; }
    }
    this.headTickEl.className = "tick" + (can && on === can ? " on" : on ? " part" : "") + (can ? "" : " none");
  }
  renderEmpty() {
    const has = this.items.length > 0;
    this.empty.hidden = has;
    if (has) { this._ek = null; return; }
    const v = this.v || {};
    const text = this.tree ? this.treeEmpty : (this.list ? this.list.empty : "");
    const busy = !!st.state.busy;
    const mode = busy ? "busy" : this.list && this.list.filter && this.list.total ? "nomatch" : v.scanned ? "done" : "idle";
    const ctas = mode === "idle" ? (v.controls || []).filter((c) => c.kind === "button").slice(0, 1) : [];
    const key = [mode, text, ctas.map((c) => c.id + c.text).join()].join("|");
    if (key !== this._ek) {
      this._ek = key;
      this.empty.replaceChildren(...[emptyArt(mode, st.icons[this.tab] || "search"),
        h("div", { class: "e-text", text }),
        busy ? h("div", { class: "e-live" }) : null,
        ctas.length ? h("div", { class: "e-cta" }, ctas.map((c) =>
          h("button", { class: "btn primary", onclick: () => call(this.tab, c.id) }, icon("bolt"), c.text))) : null].filter(Boolean));
      this.empty.className = "empty e-" + mode;
    }
    const live = this.empty.querySelector(".e-live");
    if (live && live.textContent !== (st.state.status || "")) live.textContent = st.state.status || "";
  }
  onChecks() {                      // only the selection changed (see applyChecks)
    if (this.tree) return;
    this.fromList(this.list); this.headTick(); this.renderDock(); this.paint(true);
  }
  paint(force) {
    const rh = rowHeight();
    this.space.style.height = (this.items.length * rh + 8) + "px";
    this.renderEmpty();
    const top = this.body.scrollTop, height = this.body.clientHeight || 600;
    const start = Math.max(0, Math.floor(top / rh) - 8);
    const end = Math.min(this.items.length, Math.ceil((top + height) / rh) + 8);
    if (!force && start === this.range[0] && end === this.range[1]) return;
    this.range = [start, end];
    const frag = document.createDocumentFragment();
    const hl = st.hl[this.tab];
    for (let i = start; i < end; i++) frag.append(this.tree ? this.treeRow(this.items[i], i, rh, hl) : this.listRow(this.items[i], i, rh, hl));
    this.space.replaceChildren(frag);
  }
  listRow(it, i, rh, hl) {
    const r = it.row;
    const el = h("div", { class: "trow", "data-i": i });
    el.style.cssText = `top:${i * rh + 4}px;grid-template-columns:${this.tpl}`;
    if (r.group) el.classList.add("group");
    if (r.muted) el.classList.add("muted");
    if (r.stale) el.classList.add("stale");
    if (r.checked) el.classList.add("checked");
    if (hl.has(r.id)) el.classList.add("hl");
    if (this.selectable) {
      let cls = "tick";
      if (r.group) cls += it.can ? (it.on === it.can ? " on" : it.on ? " part" : "") : " none";
      else if (r.checkable) cls += r.checked ? " on" : "";
      else cls += this.list.risk ? " off" : " none";   // risk lists: a locked box says “protected / needs admin”
      el.append(h("button", { class: cls, "data-act": "check", tabindex: "-1" }));
    }
    const lbl = h("div", { class: "lbl" });
    if (r.group) {
      const tw = h("button", { class: "tw" + (r.open ? " open" : ""), "data-act": "twist", tabindex: "-1" }, icon("chev"));
      lbl.append(tw);
    } else if (it.depth) lbl.append(h("i", { class: "ind" }));
    lbl.append(h("span", { text: r.label }));
    el.append(lbl);
    for (let ci = 1; ci < this.cols.length; ci++) {
      const c = this.cols[ci];
      const val = r.values[ci - 1] === undefined ? "" : r.values[ci - 1];
      if (this.list.risk && c.index === 1) {
        el.append(h("div", { class: "cell" }, val && r.risk ? h("span", { class: "dot r-" + r.risk, text: val }) : ""));
      } else if (r.tone && ci === 1) {
        el.append(h("div", { class: "cell" }, h("span", { class: "dot t-" + r.tone, text: val })));
      } else el.append(h("div", { class: "cell" + (c.align === "e" ? " e" : ""), text: val }));
    }
    return el;
  }
  treeRow(it, i, rh, hl) {
    const n = it.row;
    const el = h("div", { class: "trow", "data-i": i });
    el.style.cssText = `top:${i * rh + 4}px;grid-template-columns:${this.tpl}`;
    if (hl.has(n.id)) el.classList.add("hl");
    if (n.rest) el.classList.add("muted");
    const lbl = h("div", { class: "lbl", style: `padding-left:${it.depth * 18}px` });
    if (n.expandable) lbl.append(h("button", { class: "tw" + (n.open ? " open" : ""), "data-act": "twist", tabindex: "-1" }, icon("chev")));
    else lbl.append(h("i", { class: "ind" }));
    lbl.append(h("span", { text: n.label }));
    el.append(lbl, h("div", { class: "cell e", text: n.size || "" }));
    if (n.rest) { el.append(h("div"), h("div"), h("div")); return el; }
    const share = h("div", { class: "cell share" }, h("span", { text: n.shareText || "" }), h("i", { style: `--w:${Math.round((n.share || 0) * 100)}%` }));
    el.append(share, h("div", { class: "cell e", text: n.files || "" }), h("div", { class: "cell", text: n.info || "" }));
    return el;
  }
  itemAt(e) {
    const rowEl = e.target.closest(".trow");
    return rowEl ? this.items[+rowEl.dataset.i] : null;
  }
  onClick(e) {
    const it = this.itemAt(e);
    if (!it || it.row.rest) return;
    const act = e.target.closest("[data-act]");
    if (act && act.dataset.act === "check") { this.toggleCheck([it]); return; }
    if (act && act.dataset.act === "twist") { this.twist(it); return; }
    this.highlight(it, e);
    this.body.focus({ preventScroll: true });
  }
  onDbl(e) {
    const it = this.itemAt(e);
    if (it && (it.row.group || (this.tree && it.row.expandable)) && !e.target.closest("[data-act]")) this.twist(it);
  }
  highlight(it, e) {
    const hl = st.hl[this.tab], id = it.row.id;
    if (e && (e.ctrlKey || e.metaKey) && !this.tree) { hl.has(id) ? hl.delete(id) : hl.add(id); }
    else if (e && e.shiftKey && st.anchor[this.tab] && !this.tree) {
      const a = this.items.findIndex((x) => x.row.id === st.anchor[this.tab]);
      const b = this.items.indexOf(it);
      hl.clear();
      for (let i = Math.min(a, b); i <= Math.max(a, b); i++) if (i >= 0) hl.add(this.items[i].row.id);
    } else { hl.clear(); hl.add(id); st.anchor[this.tab] = id; }
    this.paint(true);
    this.showDetails(id);
  }
  twist(it) {
    const r = it.row;
    r.open = !r.open;                        // at once on screen; Python confirms with the next view
    call(this.tab, "open", { id: r.id, value: r.open });
    if (this.tree) this.fromTree(this.v.extra || {}); else this.fromList(this.list);
    this.paint(true);
  }
  toggleCheck(its, value) {
    if (!this.selectable) return;
    const ids = [];
    let allOn = true;
    for (const it of its) {
      const r = it.row;
      const kids = r.group ? r.kids.filter((k) => k.checkable) : (r.checkable ? [r] : []);
      for (const k of kids) { ids.push(k.id); if (!k.checked) allOn = false; }
    }
    if (!ids.length) return;
    const v = value === undefined ? !allOn : value;
    for (const it of its) {
      const r = it.row;
      for (const k of (r.group ? r.kids : [r])) if (k.checkable) k.checked = v;
    }
    this.fromList(this.list); this.headTick(); this.paint(true);
    call(this.tab, "check", { ids, value: v });
  }
  hlItems() {
    const hl = st.hl[this.tab];
    return this.items.filter((it) => hl.has(it.row.id));
  }
  onKey(e) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const cur = this.items.findIndex((x) => x.row.id === st.anchor[this.tab] || st.hl[this.tab].has(x.row.id));
      const n = Math.max(0, Math.min(this.items.length - 1, (cur < 0 ? -1 : cur) + (e.key === "ArrowDown" ? 1 : -1)));
      const it = this.items[n];
      if (!it || it.row.rest) return;
      this.highlight(it, e.shiftKey ? e : null);
      const rh = rowHeight(), y = n * rh;
      if (y < this.body.scrollTop) this.body.scrollTop = y;
      else if (y + rh > this.body.scrollTop + this.body.clientHeight) this.body.scrollTop = y + rh - this.body.clientHeight + 8;
    } else if (e.key === " " && !this.tree) {
      e.preventDefault();
      this.toggleCheck(this.hlItems());
    } else if (e.key === "Enter" || e.key === "ArrowRight" || e.key === "ArrowLeft") {
      const it = this.hlItems()[0];
      if (it && (it.row.group || it.row.expandable)) {
        const want = e.key === "Enter" ? !it.row.open : e.key === "ArrowRight";
        if (!!it.row.open !== want) this.twist(it);
      }
    }
  }
  onHead(e) {
    const tick = e.target.closest("[data-act='all']");
    if (tick) {
      const on = !tick.classList.contains("on");
      for (const it of this.items) for (const k of (it.row.group ? it.row.kids : [it.row])) if (k.checkable) k.checked = on;
      this.fromList(this.list); this.headTick(); this.paint(true);
      call(this.tab, "check_all", { value: on });
      return;
    }
    const th = e.target.closest(".th");
    if (!th || this.tree) return;
    const col = +th.dataset.col;
    st.sorted[this.tab] = col;
    this.thead.querySelectorAll(".th").forEach((x) => x.classList.toggle("sorted", x === th));
    call(this.tab, "sort", { col });
  }
  onMenu(e) {
    e.preventDefault();
    const it = this.itemAt(e);
    if (!it || it.row.rest) return;
    if (!st.hl[this.tab].has(it.row.id)) this.highlight(it, null);
    const items = [
      { text: t("explore"), icon: "folder", run: () => this.tree ? call(this.tab, "explore_selected") : call(this.tab, "explore", { id: it.row.id }) },
      { text: t("copyPath"), icon: "dups", run: async () => {
        const d = await api.details(this.tab, it.row.id);
        if (d && d.path) { await copyText(d.path); toast(d.path); }
      } },
    ];
    if (this.selectable) {
      items.push("-", { text: t("checkHighlighted"), icon: "ok", run: () => this.toggleCheck(this.hlItems(), true) },
        { text: t("uncheckHighlighted"), icon: "x", run: () => this.toggleCheck(this.hlItems(), false) });
    }
    if (this.list && this.list.risk) {
      items.push("-", { text: t("protect"), icon: "shield", run: () => call(this.tab, "protect", { ids: this.hlItems().map((x) => x.row.id) }) });
    }
    openMenu(e.clientX, e.clientY, items);
  }

  renderDock() {
    const v = this.v, list = this.list;
    const summary = list ? list.summary : null;
    const armed = !!(summary && summary.count);
    const was = this.dock.classList.contains("armed");
    this.dock.classList.toggle("armed", armed);
    const left = [];
    if (list && list.selectAll) left.push(h("button", { class: "btn ghost small", "data-tip": t("selectTip"), onclick: (e) => this.selectMenu(e) },
      t("select"), icon("down")));
    if (list && list.selectable && armed) left.push(h("button", { class: "btn ghost small", text: t("uncheckAll"), onclick: () => {
      for (const it of this.items) for (const k of (it.row.group ? it.row.kids : [it.row])) k.checked = false;
      this.fromList(list); this.headTick(); this.paint(true);
      call(this.tab, "check_all", { value: false });
    } }));
    const sumText = summary ? summary.text : (v.info || "");
    const sum = h("div", { class: "sum", text: sumText });
    const acts = h("div", { class: "acts" }, (v.actions || []).map((a) => h("button", {
      class: "btn" + (a.primary ? " primary" : ""), "data-tip": a.tip || null, onclick: () => call(this.tab, a.id) }, a.text)));
    this.dock.replaceChildren(...left, sum, acts);
    if (armed && !was) { this.dock.classList.remove("armed-pop"); void this.dock.offsetWidth; this.dock.classList.add("armed-pop"); }
    this.dock.hidden = !left.length && !sumText && !(v.actions || []).length;
  }
  selectMenu(e) {
    const r = e.currentTarget.getBoundingClientRect();
    const items = [];
    if (this.list.risk) {
      items.push({ text: t("selSafe"), dot: "safe", run: () => call(this.tab, "select_by", { risks: ["safe"] }) },
        { text: t("selSafeCheck"), dot: "check", run: () => call(this.tab, "select_by", { risks: ["safe", "check"] }) }, "-");
      for (const [days, text] of S.selDays || []) items.push({ text, icon: "history", run: () => call(this.tab, "select_by", { days }) });
      items.push("-");
    }
    items.push({ text: t("selVisible"), icon: "ok", run: () => call(this.tab, "check_all", { value: true }) });
    openMenu(r.left, r.top - 8, items, true);
  }

  async showDetails(id, quiet) {
    st.detailsFor[this.tab] = id;
    let d;
    try { d = await api.details(this.tab, id); } catch (e) { console.error(e); return; }
    if (st.detailsFor[this.tab] !== id || !mounted || mounted.comp !== this) return;
    this.renderDetails(d, quiet);
  }
  renderDetails(d) {
    const p = this.panel;
    if (!d || !d.lines || !d.lines.length) {
      p.classList.add("closed");
      return;
    }
    const body = h("div", { class: "db" });
    if (d.preview) body.append(h("img", { src: d.preview, alt: "" }));
    for (const line of d.lines) {
      if (line.label === "title") { body.append(h("h3", { text: line.text })); continue; }
      const mono = /^[A-Za-z]:\\|^\\\\/.test(line.text);
      body.append(h("div", { class: "kv" + (mono ? " mono" : "") }, h("b", { text: line.label }), h("p", { text: line.text })));
    }
    if (d.risk && S.risks && S.risks[d.risk]) {
      const h3 = body.querySelector("h3");
      const chip = h("span", { class: "chip r-" + d.risk, style: `--c:var(--${d.risk})`, text: S.risks[d.risk] });
      if (h3) h3.after(chip); else body.prepend(chip);
    }
    const btns = h("div", { class: "dbtns" });
    if (d.path) btns.append(h("button", { class: "btn small", onclick: () => this.tree ? call(this.tab, "explore_selected") : call(this.tab, "explore", { id: st.detailsFor[this.tab] }) },
      icon("folder"), t("explore")));
    const head = h("div", { class: "dh" }, h("span", { class: "label", text: t("details") }),
      h("button", { class: "btn ghost small", "data-tip": t("close"), onclick: () => { st.detailsFor[this.tab] = null; p.classList.add("closed"); } }, icon("x")));
    p.replaceChildren(head, body, btns);
    p.classList.remove("closed");
  }
}

/* ───────────────────────── the disk map ───────────────────────── */
/* rectangles as close to squares as possible (Bruls, Huizing, van Wijk: “squarified treemaps”); nodes come sorted */
function squarify(nodes, x, y, w, hh) {
  const total = nodes.reduce((s, n) => s + n.bytes, 0);
  const out = [];
  if (!(total > 0) || w <= 0 || hh <= 0) return out;
  const k = w * hh / total;
  let i = 0;
  while (i < nodes.length && w > 0 && hh > 0) {
    const side = Math.min(w, hh);
    let sum = 0, worst = Infinity, j = i;
    while (j < nodes.length) {                       // add to the row while its worst shape gets better
      const s = sum + nodes[j].bytes * k, thick = s / side;
      const last = nodes[j].bytes * k / thick, first = nodes[i].bytes * k / thick;
      const bad = Math.max(thick / last, first / thick, last / thick, thick / first);
      if (bad > worst) break;
      worst = bad; sum = s; j++;
    }
    const thick = sum / side;
    let at = 0;
    for (; i < j; i++) {
      const len = nodes[i].bytes * k / thick;
      out.push(w >= hh ? { n: nodes[i], x, y: y + at, w: thick, h: len } : { n: nodes[i], x: x + at, y, w: len, h: thick });
      at += len;
    }
    if (w >= hh) { x += thick; w -= thick; } else { y += thick; hh -= thick; }
  }
  return out;
}
class MapView extends ListView {
  constructor(host, tab) {
    super(host, tab, "tree");
    this.crumbs = h("div", { class: "crumbs" });
    this.thead.replaceWith(this.crumbs);
    this.map = h("div", { class: "dmap" });
    this.body.replaceWith(this.map);
    this.map.tabIndex = 0;
    this.map.addEventListener("click", (e) => { const id = this.idAt(e); if (id) this.pick(id, e.target.closest("[data-id]").dataset.path); });
    this.map.addEventListener("dblclick", (e) => { const el = e.target.closest("[data-id]"); if (el && el.dataset.go) this.go(el.dataset.id); });
    this.map.addEventListener("keydown", (e) => {
      const up = this.data && this.data.crumbs.at(-2);
      if (e.key === "Backspace" && up) { e.preventDefault(); this.go(up.id); }
      if (e.key === "Enter" && this.picked && this.picked.go) { e.preventDefault(); this.go(this.picked.id); }
    });
    new ResizeObserver(() => this.paint()).observe(this.map);
  }
  saveScroll() {}
  onState() {}
  idAt(e) { const el = e.target.closest("[data-id]"); return el && el.dataset.id; }
  update(v, first) {
    this.v = v;
    this.data = v.extra.map;
    this.list = null;
    if (first || v.extra.selected !== this.fromPython) this.selected = this.fromPython = v.extra.selected;
    const c = this.data.crumbs;
    this.crumbs.replaceChildren(
      h("button", { class: "btn ghost small", "data-tip": t("mapUp"), disabled: c.length < 2, onclick: () => this.go(c.at(-2).id) }, icon("up")),
      ...c.flatMap((x, i) => [i ? h("i", { class: "sep", text: "›" }) : null,
        h("button", { class: "crumb" + (i === c.length - 1 ? " on" : ""), text: x.label, onclick: () => this.go(x.id) })]).filter(Boolean),
      h("span", { class: "msize", text: this.data.size }), h("span", { class: "hint", text: t("mapHint") }));
    this.renderDock();
    this.paint();
    if (first) this.renderDetails(null);
  }
  go(id) { call(this.tab, "map_go", { id }); }
  pick(id, path) {
    this.selected = path;
    this.map.querySelectorAll(".sel").forEach((x) => x.classList.remove("sel"));
    const el = [...this.map.querySelectorAll("[data-id]")].find((x) => x.dataset.path === path);
    if (el) { el.classList.add("sel"); this.picked = { id, go: el.dataset.go }; }
    this.showDetails(id);
  }
  tile(r, cls, whole) {                       // one hue; the lighter, the bigger its part of what is shown
    const n = r.n, part = n.bytes / whole;
    const el = h("div", { class: "mt " + cls + (n.dir ? "" : " file") + (n.path && n.path === this.selected ? " sel" : ""),
      style: `left:${r.x}px;top:${r.y}px;width:${Math.max(0, r.w - 2)}px;height:${Math.max(0, r.h - 2)}px;--p:${Math.min(1, Math.sqrt(part)).toFixed(3)}` });
    if (n.id) { el.dataset.id = n.id; el.dataset.path = n.path; if (n.dir) el.dataset.go = "1"; }
    el.dataset.tip = `${n.label} — ${n.size} (${part < .01 ? "<1" : Math.round(part * 100)}%)` + (n.info ? "\n" + n.info : "");
    if (r.w > 46 && r.h > 20) el.append(h("div", { class: "mn" }, h("b", { text: n.label }), r.w > n.label.length * 7 + 74 ? h("span", { text: n.size }) : null));
    return el;
  }
  paint() {
    if (!this.map || !this.data) return;
    const W = this.map.clientWidth, H = this.map.clientHeight, d = this.data, HEAD = 22;
    const frag = document.createDocumentFragment();
    const nodes = d.rest ? [...d.tiles, d.rest] : d.tiles;
    if (!nodes.length) { this.map.replaceChildren(h("div", { class: "note", text: t("mapEmpty") })); return; }
    for (const r of squarify([...nodes].sort((a, b) => b.bytes - a.bytes), 0, 0, W, H)) {
      const n = r.n, deep = n.kids && n.kids.length && r.w > 90 && r.h > 70;
      const el = this.tile(r, n.id ? "" : "rest", d.bytes);
      if (deep) {
        const used = n.kids.reduce((s, k) => s + k.bytes, 0), left = n.bytes - used;
        const kids = left > 0 ? [...n.kids, { label: t("mapOther"), bytes: left, size: "", dir: true }].sort((a, b) => b.bytes - a.bytes) : n.kids;
        for (const k of squarify(kids, 3, HEAD, r.w - 7, r.h - HEAD - 5)) {
          if (k.w < 4 || k.h < 4) continue;
          const kid = this.tile(k, "in" + (k.n.id ? "" : " rest"), d.bytes);
          if (!k.n.id) kid.dataset.tip = `${n.label} — ${k.n.label}`;
          el.append(kid);
        }
        el.classList.add("deep");
      }
      frag.append(el);
    }
    this.map.replaceChildren(frag);
  }
}

/* ───────────────────────── summary (bento + liquid orb) ───────────────────────── */
class SummaryView {
  constructor(host) {
    this.root = h("div", { class: "summary enter" });
    host.append(this.root);
    this.shown = null;           // the number currently on the orb
    this.level = 0; this.cut = 0; this.targetLevel = .5; this.targetCut = 0;
    this.build();
  }
  build() {
    const r = this.root;
    // orb card
    this.orbSvg = svg("svg", { viewBox: "0 0 300 300" });
    this.pre = h("div", { class: "pre" });
    this.val = h("div", { class: "val" });
    this.safeNow = h("div", { class: "safe-now" });
    this.sub = h("div", { class: "sub" });
    this.scanBtn = h("button", { class: "cta alt", text: t("scanAll"), "data-tip": t("scanAllTip"), onclick: () => call("summary", "scan_all") });
    this.quickBtn = h("button", { class: "cta", "data-tip": t("quickTip"), onclick: () => call("summary", "quick_select") });
    this.remind = h("input", { type: "checkbox" });
    this.remind.addEventListener("change", () => call("summary", "remind"));
    const orbCard = h("div", { class: "card orb-card lit" }, h("div", { class: "label", text: t("recoverable") }),
      h("div", { class: "orb" }, this.orbSvg, h("div", { class: "center" }, this.pre, this.val, this.safeNow)),
      this.sub, h("div", { class: "ctas" }, this.quickBtn, this.scanBtn),
      h("label", { class: "switch", "data-tip": t("remindTip") }, this.remind, h("span", { class: "knob" }), h("span", { text: t("remind") })));
    // disk card
    this.diskBig = h("div", { class: "big" });
    this.barUsed = h("i", { class: "used" }); this.barRec = h("i", { class: "rec" });
    this.legend = h("div", { class: "legend" });
    this.after = h("div", { class: "after" });
    this.diskCard = h("div", { class: "card disk-card lit" }, h("div", { class: "label", text: t("systemDisk") }), this.diskBig,
      h("div", { class: "diskbar" }, this.barUsed, this.barRec), this.legend, this.after);
    // categories
    this.cats = h("div", { class: "cats" });
    const catsCard = h("div", { class: "card cats-card lit" }, h("div", { class: "label", style: "padding:2px 0 6px", text: t("whereRecover") }), this.cats);
    this.tiles = h("div", { style: "display:contents" });
    r.append(orbCard, this.diskCard, catsCard, this.tiles);
    this.buildOrb();
  }
  buildOrb() {
    const s = this.orbSvg;
    const defs = svg("defs", {}, s);
    const clip = svg("clipPath", { id: "orb-clip" }, defs); svg("circle", { cx: 150, cy: 150, r: 126 }, clip);
    const g1 = svg("linearGradient", { id: "orb-g", x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    svg("stop", { offset: 0, "stop-color": "oklch(0.66 0.13 190)" }, g1); svg("stop", { offset: .55, "stop-color": "oklch(0.47 0.14 235)" }, g1);
    svg("stop", { offset: 1, "stop-color": "oklch(0.34 0.13 265)" }, g1);
    const hatch = svg("pattern", { id: "orb-hatch", width: 9, height: 9, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    svg("rect", { width: 9, height: 9, fill: "oklch(0.78 0.15 165 / .55)" }, hatch);
    svg("rect", { width: 4, height: 9, fill: "oklch(0.88 0.15 165 / .85)" }, hatch);
    const g2 = svg("linearGradient", { id: "orb-ring", x1: 0, y1: 0, x2: 1, y2: 1 }, defs);
    svg("stop", { offset: 0, "stop-color": "oklch(0.85 0.15 165)" }, g2); svg("stop", { offset: 1, "stop-color": "oklch(0.8 0.14 120)" }, g2);
    const glow = svg("radialGradient", { id: "orb-glow", cx: .35, cy: .28, r: .8 }, defs);
    svg("stop", { offset: 0, "stop-color": "#fff", "stop-opacity": .26 }, glow); svg("stop", { offset: .55, "stop-color": "#fff", "stop-opacity": 0 }, glow);
    svg("circle", { cx: 150, cy: 150, r: 141, fill: "none", stroke: "oklch(0.82 0.15 175 / .18)", "stroke-width": 1.5 }, s);
    this.ring = svg("circle", { cx: 150, cy: 150, r: 141, fill: "none", stroke: "url(#orb-ring)", "stroke-width": 4, "stroke-linecap": "round",
      "stroke-dasharray": "0 886", transform: "rotate(-90 150 150)" }, s);
    this.ring.style.transition = "stroke-dasharray 1.6s cubic-bezier(.2,.8,.2,1)";
    this.ring.style.filter = "drop-shadow(0 0 6px oklch(0.85 0.15 165 / .8))";
    svg("circle", { cx: 150, cy: 150, r: 126, fill: "oklch(0.19 0.03 265 / .65)" }, s);
    const g = svg("g", { "clip-path": "url(#orb-clip)" }, s);
    this.back = svg("path", { fill: "oklch(0.6 0.16 255 / .3)" }, g);
    this.mid = svg("path", { fill: "url(#orb-hatch)" }, g);   // the part that will be freed
    this.front = svg("path", { fill: "url(#orb-g)" }, g);
    svg("circle", { cx: 150, cy: 150, r: 126, fill: "url(#orb-glow)" }, s);
    svg("circle", { cx: 150, cy: 150, r: 125.5, fill: "none", stroke: "#ffffff22", "stroke-width": 1 }, s);
    let tt = 0, last = 0;
    const lvl = (p) => 276 - 252 * p;
    const wave = (y, amp, ph, len) => {
      let d = `M 0 ${y.toFixed(1)}`;
      for (let x = 0; x <= 300; x += 6) d += ` L ${x} ${(y + Math.sin(x / len + ph) * amp).toFixed(1)}`;
      return d + " L 300 300 L 0 300 Z";
    };
    const loop = (now) => {
      this.raf = 0;
      if (!this.root.isConnected) return;
      const still = calm();
      if (!still && now - last < 30) { this.wake(); return; }     // about 30 pictures a second is plenty for a slow wave
      last = now;
      tt += still ? 0 : 0.06;
      const ease = still ? 1 : 0.07;
      this.level += (this.targetLevel - this.level) * ease;
      this.cut += (this.targetCut - this.cut) * ease;
      this.back.setAttribute("d", wave(lvl(this.level) - 5, 7, tt * 1.3 + 2, 33));
      this.mid.setAttribute("d", wave(lvl(this.level), 5.5, tt * 1.1 + 1, 37));
      this.front.setAttribute("d", wave(lvl(Math.max(0, this.level - this.cut)), 6, tt, 41));
      if (!still) this.wake();                    // with animations off: one picture, then nothing until something changes
    };
    this.loop = loop;
    this.wake();
  }
  wake() { if (!this.raf) this.raf = requestAnimationFrame(this.loop); }
  update(v) {
    const x = v.extra || {};
    const known = (x.cards || []).some((c) => c.parts);
    // the number on the orb
    const amount = splitAmount(x.totalText);
    if (known && amount) {
      this.pre.textContent = x.prefix || "";
      this.countTo(amount);
      this.safeNow.textContent = `${t("safeNow")}: ${x.safeText}`;
      this.val.hidden = false; this.safeNow.hidden = false;
      this.pre.style.font = "";
    } else {
      this.pre.textContent = x.big || "";
      this.pre.style.font = "600 17px/1.35 var(--display)";
      this.val.hidden = true; this.safeNow.hidden = true;
    }
    this.sub.textContent = x.sub || "";
    this.quickBtn.textContent = x.quick || "";
    this.quickBtn.hidden = !known;
    this.scanBtn.className = known ? "cta alt" : "cta";
    this.scanBtn.disabled = !!x.busy;
    this.remind.checked = !!x.remind;
    // disk
    const d = x.disk;
    this.diskCard.hidden = !d;
    if (d) {
      const used = d.used / d.total, rec = Math.min(d.recover, d.used) / d.total;
      this.targetLevel = used; this.targetCut = rec;
      this.ring.setAttribute("stroke-dasharray", `${(886 * Math.min(1, d.recover / Math.max(1, d.used))).toFixed(1)} 886`);
      this.diskBig.textContent = d.text;
      requestAnimationFrame(() => { this.barUsed.style.width = ((used - rec) * 100).toFixed(2) + "%"; this.barRec.style.width = (rec * 100).toFixed(2) + "%"; });
      this.legend.replaceChildren(
        h("span", { style: "--c:var(--accent-2)", text: t("diskUsed") }),
        h("span", { style: "--c:var(--safe)", text: t("diskRecover") }),
        h("span", { style: "--c:oklch(0.82 0.15 175 / .25)", text: t("diskFree") }));
      this.after.textContent = d.after || "";
    }
    this.renderCats(x.cards || []);
    // tiles
    const tiles = (x.tiles || []).map((tile) => h("div", { class: "card tile lit", onclick: () => call("summary", "go", { key: tile.key }) },
      h("div", { class: "label" }, icon(TILE_ICONS[tile.key] || "info"), tile.title), h("div", { class: "num", text: tile.value }), h("p", { text: tile.note })));
    this.tiles.replaceChildren(...tiles);
  }
  renderCats(cards) {
    // the same elements stay on screen between updates, so the bars glide instead of jumping
    const max = Math.max(1, ...cards.map((c) => c.bytes));
    const host = this.cats;
    while (host.children.length > cards.length) host.lastChild.remove();
    cards.forEach((c, i) => {
      let el = host.children[i];
      if (!el) {
        el = h("div", { class: "cat", "data-tip": t("showArrow") },
          h("div", { class: "ct" }, h("span"), h("small")), h("div", { class: "cs" }), h("span", { class: "go" }, icon("arrow")),
          h("div", { class: "stack" }, h("i", { class: "s" }), h("i", { class: "c" }), h("i", { class: "x" })));
        el.addEventListener("click", () => call("summary", "go", { key: el.dataset.key }));
        host.append(el);
      }
      el.dataset.key = c.key;
      el.className = "cat" + (c.parts ? "" : " unknown");
      el.querySelector(".ct span").textContent = c.title;
      el.querySelector(".ct small").textContent = c.note;
      el.querySelector(".cs").textContent = c.size;
      const p = c.parts || { safe: 0, check: 0, careful: 0 };
      const [a, b, x] = el.querySelector(".stack").children;
      const w = (n) => (n / max * 100).toFixed(2) + "%";
      requestAnimationFrame(() => requestAnimationFrame(() => { a.style.width = w(p.safe); b.style.width = w(p.check); x.style.width = w(p.careful); }));
    });
  }
  countTo(a) {
    const from = this.shown && this.shown.unit === a.unit ? this.shown.num : 0;
    this.shown = a;
    const unit = h("small", { text: a.unit });
    const num = h("span");
    this.val.replaceChildren(num, unit);
    const t0 = performance.now(), dur = from === a.num ? 0 : 1100;
    const step = (now) => {
      const k = dur ? Math.min(1, (now - t0) / dur) : 1;
      const e = 1 - Math.pow(1 - k, 4);
      num.textContent = fmtNum(from + (a.num - from) * e, a.dec, a.sep);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
}

/* ───────────────────────── menus, tooltips ───────────────────────── */
function openMenu(x, y, items, above) {
  const m = $("#menu");
  m.replaceChildren(...items.map((it) => {
    if (it === "-") return h("hr");
    const b = h("button", {}, it.dot ? h("span", { class: "dot r-" + it.dot }) : it.icon ? icon(it.icon) : null, h("span", { text: it.text }));
    b.addEventListener("click", () => { closeMenu(); it.run(); });
    return b;
  }));
  m.hidden = false;
  const r = m.getBoundingClientRect();
  const left = Math.min(x, innerWidth - r.width - 8);
  const top = above ? Math.max(8, y - r.height) : Math.min(y, innerHeight - r.height - 8);
  m.style.left = left + "px"; m.style.top = top + "px";
  m.style.setProperty("--ox", (x - left) + "px"); m.style.setProperty("--oy", above ? "100%" : (y - top) + "px");
  const first = m.querySelector("button"); if (first) first.focus({ preventScroll: true });
}
function closeMenu() { $("#menu").hidden = true; }

let tipTimer = 0, tipEl = null;
function bindTooltips() {
  document.addEventListener("pointerover", (e) => {
    const el = e.target.closest("[data-tip], .trow .cell, .trow .lbl span, .cat small");
    if (el === tipEl) return;
    hideTip();
    if (!el) return;
    let text = el.dataset ? el.dataset.tip : "";
    if (!text && el.scrollWidth > el.clientWidth + 1) text = el.textContent;
    if (!text) return;
    tipEl = el;
    tipTimer = setTimeout(() => showTip(el, text), el.closest(".trow") ? 650 : 380);
  });
  document.addEventListener("pointerdown", hideTip, true);
  document.addEventListener("scroll", hideTip, true);
}
function showTip(el, text) {
  const tip = $("#tooltip");
  tip.textContent = text;
  tip.hidden = false;
  const r = el.getBoundingClientRect(), w = tip.offsetWidth, hh = tip.offsetHeight;
  let top = r.bottom + 8;
  if (top + hh > innerHeight - 8) top = r.top - hh - 8;
  tip.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + "px";
  tip.style.top = Math.max(8, top) + "px";
}
function hideTip() { clearTimeout(tipTimer); tipEl = null; $("#tooltip").hidden = true; }

/* ───────────────────────── dialogs ───────────────────────── */
const dialogQueue = [];
function showDialog(d) {
  dialogQueue.push(d);
  if (dialogQueue.length === 1) openDialog(d);
}
function openDialog(d) {
  const [ic, color] = DIALOG_ICONS[d.icon] || DIALOG_ICONS.info;
  const answer = (value) => {
    scrim.remove();
    try { api.answer(d.id, value); } catch (e) { console.error(e); }
    dialogQueue.shift();
    if (dialogQueue.length) openDialog(dialogQueue[0]);
  };
  const btns = [];
  let yes = null, no = null;
  if (d.kind === "ask") {
    no = h("button", { class: "btn ghost", text: t("no"), onclick: () => answer(false) });
    yes = h("button", { class: "btn " + (d.icon === "warning" ? "danger" : "primary"), text: t("yes"), onclick: () => answer(true) });
    btns.push(no, yes);
  } else {
    yes = h("button", { class: "btn primary", text: t("ok"), onclick: () => answer(true) });
    btns.push(yes);
  }
  const dlg = h("div", { class: "dialog", role: "dialog", "aria-modal": "true" },
    h("div", { class: "dhd" }, h("div", { class: "dico", style: `--c:${color}` }, icon(ic)), h("div", { class: "dtext", text: d.text })),
    h("div", { class: "dfoot" }, btns));
  const scrim = h("div", { class: "scrim" }, dlg);
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.stopPropagation(); answer(d.kind === "ask" ? false : true); }
    if (e.key === "Tab") { e.preventDefault(); (document.activeElement === yes ? (no || yes) : yes).focus(); }
  });
  $("#layer").append(scrim);
  hideTip(); closeMenu();
  (d.defaultNo && no ? no : yes).focus();
}

/* protected list */
async function openProtected() {
  closeSettings();
  let lists = await api.protected();
  const sel = { paths: null, packages: null };
  const pathsBox = h("div", { class: "plist" }), pkgBox = h("div", { class: "plist" });
  const pkgInput = h("input", { type: "text", spellcheck: "false" });
  const fill = () => {
    for (const [key, box] of [["paths", pathsBox], ["packages", pkgBox]]) {
      const items = lists[key] || [];
      box.replaceChildren(...(items.length ? items.map((p) => h("div", { class: p === sel[key] ? "on" : "", text: p,
        onclick: () => { sel[key] = p; fill(); } })) : [h("div", { class: "none", text: t("listEmpty") })]));
    }
  };
  const change = async (key, op, value) => { lists = await api.protected_change(key, op, value || ""); sel[key] = null; fill(); };
  const close = () => scrim.remove();
  const dlg = h("div", { class: "dialog wide", role: "dialog" },
    h("div", { class: "dbody" },
      h("div", { class: "dhd", style: "padding:10px 0 0" }, h("div", { class: "dico", style: "--c:var(--accent)" }, icon("shield")),
        h("div", {}, h("h2", { text: t("protectedTitle") }), h("p", { style: "color:var(--text-2);font-size:13px;margin-top:6px;line-height:1.55", text: t("protectedIntro") }))),
      h("div", { class: "psec" }, h("div", { class: "label", text: t("protectedPaths") }), pathsBox,
        h("div", { class: "prow" },
          h("button", { class: "btn small", onclick: () => change("paths", "add_folder") }, icon("folder"), t("addFolder")),
          h("button", { class: "btn small", onclick: () => change("paths", "add_file") }, icon("large"), t("addFile")),
          h("button", { class: "btn ghost small", text: t("removeFromList"), onclick: () => sel.paths && change("paths", "remove", sel.paths) }))),
      h("div", { class: "psec" }, h("div", { class: "label", text: t("protectedPackages") }), pkgBox,
        h("div", { class: "prow" }, h("div", { class: "field", style: "flex:1;max-width:280px" }, pkgInput),
          h("button", { class: "btn small", text: t("addPackage"), onclick: () => { if (pkgInput.value.trim()) { change("packages", "add", pkgInput.value.trim()); pkgInput.value = ""; } } }),
          h("button", { class: "btn ghost small", text: t("removeFromList"), onclick: () => sel.packages && change("packages", "remove", sel.packages) })))),
    h("div", { class: "dfoot" }, h("button", { class: "btn primary", text: t("done"), onclick: close })));
  const scrim = h("div", { class: "scrim" }, dlg);
  scrim.addEventListener("pointerdown", (e) => { if (e.target === scrim) close(); });
  dlg.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  $("#layer").append(scrim);
  fill();
}

/* ───────────────────────── settings popover ───────────────────────── */
let settingsEl = null;
function toggleSettings() { st.settingsOpen ? closeSettings() : openSettings(); }
function openSettings() {
  st.settingsOpen = true;
  $("#settings-btn").classList.add("on");
  renderSettings();
}
function closeSettings() {
  st.settingsOpen = false;
  $("#settings-btn").classList.remove("on");
  if (settingsEl) { settingsEl.remove(); settingsEl = null; }
}
function motionRow(value) {
  const sel = h("select", {}, [["on", t("motionOn")], ["auto", t("motionAuto")], ["off", t("motionOff")]].map(([v, label]) =>
    h("option", { value: v, text: label, selected: v === value })));
  sel.addEventListener("change", () => {
    st.state = { ...st.state, motion: sel.value }; applyMotion();   // at once – Python saves it
    api.option("motion", sel.value);
  });
  return h("div", { class: "row", "data-tip": t("motionTip") }, h("span", { text: t("motion") }), h("div", { class: "field" }, sel));
}
function renderSettings() {
  const s = st.state, info = st.info;
  const lang = h("select", {}, Object.entries(info.languages || {}).map(([code, name]) => h("option", { value: code, text: name, selected: code === info.lang })));
  lang.addEventListener("change", () => { api.language(lang.value); lang.value = info.lang; });
  const sw = (key, label, tip, value) => {
    const cb = h("input", { type: "checkbox", checked: !!value });
    cb.addEventListener("change", () => api.option(key, cb.checked));
    return h("label", { class: "switch", "data-tip": tip }, cb, h("span", { class: "knob" }), h("span", { text: label }));
  };
  const el = h("div", { class: "settings" },
    h("div", { class: "row" }, h("span", { class: "label", text: t("settings") })),
    h("div", { class: "row" }, h("span", { text: t("language") }), h("div", { class: "field" }, lang)),
    sw("recycle", t("recycle"), t("recycleTip"), s.recycle),
    sw("detailed", t("detailed"), t("detailedTip"), s.detailed),
    motionRow(s.motion || "on"),
    h("hr"),
    h("div", { class: "row" }, h("span", { class: "note", text: s.bin || "" }),
      h("button", { class: "btn small", "data-tip": t("emptyBinTip"), onclick: () => { closeSettings(); api.empty_bin(); } }, icon("bin"), t("emptyBin"))),
    h("div", { class: "row" }, h("span", {}),
      h("button", { class: "btn small", "data-tip": t("protectedTip"), onclick: openProtected }, icon("shield"), t("protected"))),
    h("hr"),
    sw("check_updates", t("checkUpdates"), t("checkUpdatesTip"), s.checkUpdates),
    h("div", { class: "row", "data-tip": t("settingsCopyTip") }, h("span", { text: t("settingsCopy") }), h("div", { class: "pair" },
      h("button", { class: "btn small", text: t("exportSettings"), onclick: () => { closeSettings(); api.export_settings(); } }),
      h("button", { class: "btn small", text: t("importSettings"), onclick: () => { closeSettings(); api.import_settings(); } }))),
    h("div", { class: "row" }, h("span", { class: "note", text: "TidyScope " + (s.version || "") }),
      h("button", { class: "btn small", "data-tip": t("copyReportTip"), text: t("copyReport"), onclick: async () => { copyText(await api.report()); toast(t("reportCopied")); } })),
    h("hr"),
    s.admin ? h("span", { class: "admin-ok" }, icon("ok"), t("adminMode"))
      : h("button", { class: "btn small", "data-tip": t("runAdminTip"), onclick: () => { closeSettings(); api.admin(); } }, icon("bolt"), t("runAdmin")));
  if (settingsEl) settingsEl.replaceWith(el); else document.body.append(el);
  settingsEl = el;
}

/* ───────────────────────── global keys and pointer ───────────────────────── */
function bindGlobal() {
  bindTooltips();
  $("#settings-btn").addEventListener("click", (e) => { e.stopPropagation(); toggleSettings(); });
  $("#release-chip").addEventListener("click", () => api.open_release());
  $("#cancel-btn").addEventListener("click", () => api.cancel());
  $("#intro").addEventListener("click", (e) => e.currentTarget.classList.toggle("open"));
  const input = $("#search-input");
  let ft = 0;
  input.addEventListener("input", () => {
    $("#search-clear").hidden = !input.value;
    clearTimeout(ft);
    ft = setTimeout(() => call(st.current, "filter", { text: input.value }), 180);
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { input.value = ""; call(st.current, "filter", { text: "" }); input.blur(); }
    if (e.key === "Enter" || e.key === "ArrowDown") { const b = $(".vbody"); if (b) b.focus(); }
  });
  $("#search-clear").addEventListener("click", (e) => { e.preventDefault(); input.value = ""; $("#search-clear").hidden = true; call(st.current, "filter", { text: "" }); });
  document.addEventListener("pointerdown", (e) => {
    if (!e.target.closest("#menu")) closeMenu();
    if (settingsEl && !e.target.closest(".settings") && !e.target.closest("#settings-btn") && !e.target.closest(".scrim")) closeSettings();
  });
  document.addEventListener("pointermove", (e) => {
    const c = e.target.closest && e.target.closest(".lit");
    if (!c) return;
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", (e.clientX - r.left) + "px");
    c.style.setProperty("--my", (e.clientY - r.top) + "px");
  }, { passive: true });
  document.addEventListener("contextmenu", (e) => { if (!e.target.closest("input, textarea, .dtext, .db, .plist")) e.preventDefault(); });
  document.addEventListener("keydown", (e) => {
    if ($("#layer").children.length) return;              // a dialog handles its own keys
    const typing = e.target.closest && e.target.closest("input, select, textarea");
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") { e.preventDefault(); if (!$("#search").classList.contains("off")) { input.focus(); input.select(); } }
    else if (e.key === "F5") { e.preventDefault(); call(st.current, "refresh"); }
    else if (e.key === "Escape") { closeMenu(); closeSettings(); }
    else if (e.key === "Delete" && !typing) { e.preventDefault(); call(st.current, "primary"); }
    else if ((e.ctrlKey || e.metaKey) && /^[0-9]$/.test(e.key)) {
      const tab = st.info.tabs[(+e.key || 10) - 1]; if (tab) { e.preventDefault(); switchTab(tab.id, true); }
    }
  });
  addEventListener("resize", () => { movePill(); });
}

/* ───────────────────────── preview without Python (?mock) ───────────────────────── */
class MockApi {
  constructor() { this.q = []; this.waiters = []; this.data = mockData(); this.data.tree = this.data.tabs.space.extra; this.ids = 0; }
  push(kind, data) { this.q.push({ kind, data }); const w = this.waiters.shift(); if (w) w(); }
  async init() { setTimeout(() => this.flush(), 30); return this.data.describe; }
  async poll() {
    if (!this.q.length) await new Promise((r) => { this.waiters.push(r); setTimeout(r, 20000); });
    const out = this.q; this.q = []; return out;
  }
  flush() { this.push("state", this.data.state); for (const v of Object.values(this.data.tabs)) this.push("tab", v); }
  tab(id) { return this.data.tabs[id]; }
  all(list) { const out = []; for (const r of list.rows) { out.push(r); if (r.kids) out.push(...r.kids); } return out; }
  resum(v) {
    const on = this.all(v.list).filter((r) => r.checked && !r.group);
    v.list.summary = on.length ? { count: on.length, size: 0, text: `Zaznaczono: ${on.length} — ${on.reduce((s, r) => s + (r._gb || 0), 0).toFixed(1).replace(".", ",")} GB` }
      : { count: 0, size: 0, text: "Nic nie zaznaczono" };
  }
  call(tab, action, p) {
    const v = this.tab(tab);
    if (!v) return;
    if (v.list) {
      const rows = this.all(v.list);
      if (action === "check") for (const r of rows) if (p.ids.includes(r.id)) r.checked = p.value;
      if (action === "check_all") for (const r of rows) if (r.checkable) r.checked = p.value;
      if (action === "select_by") for (const r of rows) r.checked = !!(r.checkable && (!p.risks || p.risks.includes(r.risk)));
      if (action === "open") for (const r of rows) if (r.id === p.id) r.open = p.value;
      if (action === "filter") v.list.filter = p.text;
      this.resum(v);
    }
    if (tab === "space" && action === "set" && p.id === "view") {
      const sp = this.data.tabs.space, c = sp.controls.map((x) => (x.id === "view" ? { ...x, value: p.value } : x));
      this.data.tabs.space = { ...sp, controls: c, kind: p.value === "map" ? "map" : "tree", extra: p.value === "map" ? mockMap("C:\\") : this.data.tree };
    }
    if (tab === "space" && action === "map_go") this.data.tabs.space = { ...v, extra: mockMap(p.id) };
    if (tab === "space" && action === "open") {
      const walk = (n) => { if (n.id === p.id) n.open = p.value; (n.kids || []).forEach(walk); };
      walk(v.extra.root);
    }
    if (tab === "updates" && action === "set" && p.id === "show") {
      const cols = (defs) => defs.map(([title, width, align], index) => ({ title, width, align, tip: "", tech: false, index }));
      this.data.tabs.updates = mockUpdates((id, kind, extra) => ({ ...this.data.tabs.updates, ...extra }), cols, p.value);
    }
    if (tab === "summary" && action === "go") { this.data.state = { ...this.data.state, current: p.key === "tools" ? "cache" : p.key }; }
    if (["clean", "delete", "uninstall", "primary"].includes(action)) {
      this.push("dialog", { id: ++this.ids, kind: "ask", icon: "question", defaultNo: false,
        text: "Usunąć 3 pozycje o łącznym rozmiarze 28,4 GB?\n\n• Cache shaderów NVIDIA\n• Pliki tymczasowe\n• Cache pip\n\nPliki i foldery trafią do Kosza — w razie pomyłki możesz je stamtąd przywrócić." });
    }
    this.flushSoon();
  }
  flushSoon() { clearTimeout(this.ft); this.ft = setTimeout(() => this.flush(), 60); }
  async details(tab, id) {
    const v = this.tab(tab);
    if (v && v.list) {
      const r = this.all(v.list).find((x) => x.id === id);
      if (!r) return { lines: [] };
      return { risk: r.risk, path: "C:\\Users\\you\\AppData\\Local\\Temp", lines: [{ label: "title", text: r.label },
        { label: "Co to jest", text: "Pliki, które program odtworzy sam, gdy będą potrzebne." },
        { label: "Co się stanie, gdy usunę", text: "Nic złego — przy następnym uruchomieniu program je odtworzy (pierwsze uruchomienie może trwać chwilę dłużej)." },
        { label: "Jak przywrócić", text: "Nie trzeba nic robić — odtworzy się samo, gdy będzie potrzebne." },
        { label: "Ścieżka", text: "C:\\Users\\you\\AppData\\Local\\Temp" }] };
    }
    return { path: "C:\\Users\\you", lines: [{ label: "title", text: "C:\\Users\\you" }, { label: "Rozmiar", text: "214 GB (23% folderu wyżej)" },
      { label: "Co to jest", text: "Twój folder użytkownika." }] };
  }
  answer() {}
  option(k, v) { this.data.state = { ...this.data.state, [k]: v }; this.flushSoon(); }
  select_tab(k) { this.data.state = { ...this.data.state, current: k }; }
  language() {}
  cancel() {}
  async protected() { return { paths: ["C:\\Users\\you\\Projekty\\ważne"], packages: ["numpy"] }; }
  async protected_change() { return this.protected(); }
  empty_bin() {} admin() {} scan_all() {} open_release() {} export_settings() {} import_settings() {}
  async report() { return "TidyScope 1.4.0"; }
}
function mockData() {
  const strings = { checkUpdates: "Sprawdzaj nowe wersje", settingsCopy: "Kopia ustawień", exportSettings: "Zapisz…", importSettings: "Wczytaj…",
    copyReport: "Kopiuj raport", reportCopied: "Raport skopiowany. Przejrzyj go, zanim komuś wyślesz.", mapUp: "Folder wyżej",
    mapHint: "Kliknij, żeby zobaczyć szczegóły; kliknij dwukrotnie, żeby wejść głębiej.", mapOther: "pliki i mniejsze foldery", mapEmpty: "Ten folder jest pusty.",
    windowTitle: "TidyScope — porządki na dysku", risks: { safe: "Bezpieczne", check: "Sprawdź", careful: "Ostrożnie", protected: "Chronione" },
    search: "Szukaj na liście:", searchTip: "Wpisz fragment nazwy, folderu albo opisu (skrót: Ctrl+F).", clearSearch: "Wyczyść wyszukiwanie",
    settings: "Ustawienia", language: "Język", recycle: "Usuwaj do Kosza", recycleTip: "Włączone: usunięte pliki trafiają do Kosza.",
    detailed: "Szczegóły techniczne", detailedTip: "Pokazuje ścieżki, polecenia i wersje.", motion: "Animacje", motionOn: "Włączone", motionAuto: "Jak w Windows", motionOff: "Wyłączone", motionTip: "", emptyBin: "Opróżnij Kosz…", emptyBinTip: "",
    protected: "Chronione…", protectedTip: "", adminMode: "Tryb administratora", runAdmin: "Uruchom jako administrator", runAdminTip: "",
    cancel: "Przerwij", scanAll: "Skanuj wszystko", refresh: "Odśwież", select: "Zaznacz", selectTip: "Zaznacza za Ciebie według koloru ryzyka.",
    selSafe: "Bezpieczne (zielone)", selSafeCheck: "Bezpieczne i do sprawdzenia (zielone + żółte)",
    selDays: [[90, "Nieużywane od ponad 3 miesięcy (bez czerwonych)"], [180, "Nieużywane od ponad pół roku (bez czerwonych)"], [365, "Nieużywane od ponad roku (bez czerwonych)"]],
    selVisible: "Wszystko, co widać na liście", uncheckAll: "Odznacz wszystko", nothingChecked: "Nic nie zaznaczono", explore: "Pokaż w Eksploratorze",
    copyPath: "Kopiuj ścieżkę", checkHighlighted: "Zaznacz podświetlone", uncheckHighlighted: "Odznacz podświetlone", protect: "Chroń — nigdy nie usuwaj",
    details: "Szczegóły", close: "Zamknij", yes: "Tak", no: "Nie", ok: "OK", done: "Gotowe", protectedTitle: "Chronione — nigdy nie usuwaj",
    protectedIntro: "Rzeczy z tej listy nigdy nie zostaną zaznaczone ani usunięte.", protectedPaths: "Foldery i pliki", protectedPackages: "Pakiety Pythona",
    addFolder: "Dodaj folder…", addFile: "Dodaj plik…", addPackage: "Dodaj pakiet", removeFromList: "Usuń z listy", listEmpty: "Lista jest pusta.",
    recoverable: "do odzyskania", safeNow: "bezpiecznie od ręki", show: "Pokaż", remind: "Przypominaj co tydzień", remindTip: "W każdą niedzielę o 18:00…",
    scanAllTip: "Liczy cache i narzędzia, szuka projektów i sprawdza pakiety Pythona (F5).", quickTip: "Zaznacza zielone pozycje w zakładce „Cache i narzędzia”.",
    systemDisk: "Dysk systemowy", whereRecover: "Gdzie możesz odzyskać miejsce", showArrow: "Pokaż →", diskUsed: "zajęte", diskFree: "wolne", diskRecover: "do odzyskania",
  };
  const tabs = [["summary", "Podsumowanie", "home"], ["space", "Gdzie jest miejsce", "space"], ["cache", "Cache i narzędzia", "cache"], ["dev", "Programowanie", "code"],
    ["programs", "Programy i gry", "apps"], ["startup", "Autostart", "startup"], ["updates", "Aktualizacje", "update"], ["dups", "Duplikaty", "dups"],
    ["large", "Największe pliki", "large"], ["clutter", "Puste foldery i skróty", "clutter"], ["history", "Historia", "history"]].map(([id, title, ic]) => ({ id, title, icon: ic }));
  const GB = 1024 ** 3;
  const cols = (titles) => titles.map(([title, width, align, tip], i) => ({ title, width, align, tip: tip || "", tech: false, index: i }));
  let n = 0;
  const row = (label, risk, values, gb, extra) => ({ id: "r" + (++n), label, values: [{ safe: "Bezpieczne", check: "Sprawdź", careful: "Ostrożnie", protected: "Chronione" }[risk], ...values],
    risk, checkable: risk !== "protected", checked: false, _gb: gb, ...(extra || {}) });
  const cacheRows = [
    row("Cache shaderów NVIDIA (DXCache)", "safe", ["19,9 GB", "—", "Skompilowane shadery gier"], 19.9),
    row("Stare składniki Windows (WinSxS)", "safe", ["9,8 GB", "—", "Zastąpione wersje składników systemu"], 9.8),
    row("Pliki tymczasowe", "safe", ["4,2 GB", "—", "Pliki, które programy zostawiły po sobie"], 4.2),
    row("Emulator Androida: Pixel_7_API_34", "check", ["7,6 GB", "8 miesięcy temu", "Obraz systemu emulatora"], 7.6),
    row("Cache pip", "safe", ["2,6 GB", "—", "Pobrane paczki Pythona"], 2.6),
    row("Docker: nieużywane obrazy", "check", ["6,1 GB", "4 miesiące temu", "Obrazy bez kontenerów"], 6.1),
    row("Stare wersje rozszerzeń VS Code", "safe", ["1,1 GB", "—", "Wersje zastąpione nowszymi"], 1.1),
    row("Cache przeglądarki Edge", "safe", ["1,6 GB", "—", "Strony i obrazy zapisane na zapas"], 1.6),
    row("Raporty błędów Windows", "safe", ["612 MB", "—", "Zrzuty po awariach programów"], .6),
    row("Conda: pobrane paczki", "check", ["3,3 GB", "rok temu", "Archiwa instalacyjne Condy"], 3.3),
  ];
  const games = row("Gry", null, ["416,8 GB", "nieużywane od pół roku: 4 (212 GB)", "", ""], 0, { group: true, open: true, checkable: false, risk: null });
  games.values = ["", "416,8 GB", "nieużywane od pół roku: 4 (212 GB)", ""];
  games.kids = [row("Cyberpunk 2077", "check", ["96,1 GB", "11 miesięcy temu", "Steam • CD PROJEKT RED"], 96.1),
    row("Microsoft Flight Simulator", "check", ["148 GB", "rok temu", "Xbox • Microsoft"], 148), row("Forza Horizon 5", "check", ["131 GB", "wczoraj", "Xbox"], 131),
    row("Counter-Strike 2", "check", ["41,6 GB", "dziś", "Steam • Valve"], 41.6)];
  const progs = row("Programy", null, [], 0, { group: true, open: true, checkable: false, risk: null });
  progs.values = ["", "27,6 GB", "62 pozycje", ""];
  progs.kids = [row("Android Studio", "check", ["4,2 GB", "8 miesięcy temu", "Google"], 4.2), row("Blender 4.2", "check", ["1,1 GB", "rok temu", "Blender Foundation"], 1.1),
    row("Visual Studio Code", "careful", ["612 MB", "dziś", "Microsoft"], .6, { muted: true })];
  const leftovers = row("Pozostałości po odinstalowanych programach", null, [], 0, { group: true, open: false, checkable: false, risk: null });
  leftovers.values = ["", "4,9 GB", "23 pozycje", ""];
  leftovers.kids = [row("C:\\ProgramData\\OldVendor", "check", ["1,2 GB", "2 lata temu", ""], 1.2)];
  const list = (columns, rows, extra) => ({ columns, risk: true, selectAll: true, selectable: true, rows, empty: "Nic nie znaleziono.",
    summary: { count: 0, size: 0, text: "Nic nie zaznaczono" }, filter: "", selected: null, total: rows.length, ...(extra || {}) });
  const cacheCols = cols([["Co to jest", 310, "w"], ["Ryzyko", 105, "w"], ["Rozmiar", 90, "e"], ["Ostatnio używane", 190, "w"], ["Opis", 400, "w"]]);
  const progCols = cols([["Program / gra", 330, "w"], ["Ryzyko", 105, "w"], ["Rozmiar", 90, "e"], ["Ostatnio używane", 260, "w"], ["Źródło / wydawca", 300, "w"]]);
  const view = (id, kind, extra) => ({ id, title: tabs.find((x) => x.id === id).title, intro: "Pliki, które programy odtworzą same: pliki tymczasowe, pobrane paczki, cache przeglądarek, a także rzeczy programistów — emulatory Androida, stare wersje rozszerzeń VS Code i Android Studio, Docker, Conda. Kliknij wiersz, żeby przeczytać, co się stanie po usunięciu.",
    kind, controls: [], actions: [], info: "", primary: "", extra: null, ...extra });
  const node = (id, label, gb, share, info, kids, open) => ({ id, label, size: gb + " GB", share, shareText: Math.round(share * 100) + "%", files: "12 345", info: info || "", dir: true,
    expandable: !!kids, open: !!open, kids });
  const root = node("s1", "C:\\", "742", 1, "", [node("s2", "Users", "301", .41, "Foldery kont użytkowników", [node("s5", "you", "298", .99, "Twój folder")], true),
    node("s3", "Program Files", "182", .25, "Zainstalowane programy (64-bitowe)", []), node("s4", "Windows", "41,2", .06, "System Windows — nie usuwaj niczego ręcznie", []),
    node("s6", "XboxGames", "279", .38, "Gry z aplikacji Xbox", [])], true);
  return {
    describe: { app: "TidyScope", lang: "pl", languages: { pl: "Polski", en: "English" }, strings, tabs, current: "summary" },
    state: { busy: false, task: "", critical: false, status: "Programy i gry: 78 pozycji, razem 444,4 GB (w tym gry: 416,8 GB).", admin: false, recycle: true,
      detailed: false, disk: "Dysk C: — wolne 189 GB z 931 GB", bin: "W Koszu: 1,2 GB", usage: [742 * GB, 189 * GB, 931 * GB], current: "summary" },
    tabs: {
      summary: view("summary", "summary", { intro: "Ile miejsca możesz odzyskać i gdzie. Zielone = bezpieczne (programy odtworzą to same), żółte = przeczytaj opis i zdecyduj, czerwone = ostrożnie.",
        extra: { big: "Możesz odzyskać do 103,5 GB", prefix: "Możesz odzyskać do", total: 103.5 * GB, totalText: "103,5 GB", safe: 47.9 * GB, safeText: "47,9 GB",
          sub: "Bezpiecznie, od ręki: 47,9 GB (zielone).   Sprawdzone kategorie: 4 z 5.", busy: false, remind: false, quick: "Zaznacz bezpieczny cache (47,9 GB)",
          disk: { used: 742 * GB, free: 189 * GB, total: 931 * GB, recover: 103.5 * GB, text: "Zajęte 742 GB  •  wolne 189 GB z 931 GB", after: "po sprzątaniu wolne może być nawet 292 GB" },
          cards: [{ key: "cache", title: "Cache i pliki tymczasowe", note: "pliki tymczasowe, cache pip, npm, Gradle i przeglądarek", parts: { safe: 30 * GB, check: 2.8 * GB, careful: 0 }, size: "32,8 GB", bytes: 32.8 * GB },
            { key: "tools", title: "Narzędzia programistyczne", note: "emulatory i obrazy Androida, stare wersje IDE i rozszerzeń, Docker", parts: { safe: 12 * GB, check: 34 * GB, careful: 0 }, size: "46,0 GB", bytes: 46 * GB },
            { key: "dev", title: "Programowanie", note: "projekty (venv, node_modules, build), nieużywane pakiety Pythona i npm", parts: { safe: 18 * GB, check: 6.6 * GB, careful: 0 }, size: "24,6 GB", bytes: 24.6 * GB },
            { key: "programs", title: "Nieużywane programy i gry", note: "programy i gry nieuruchamiane od ponad pół roku (bez czerwonych)", parts: { safe: 0, check: 0, careful: 0 }, size: "0 B", bytes: 0 },
            { key: "dups", title: "Duplikaty", note: "identyczne kopie plików — szukasz ich w zakładce Duplikaty", parts: null, size: "—", bytes: 0 }],
          tiles: [{ key: "startup", title: "Autostart", value: "5 / 37", note: "startuje samo — 3 można wyłączyć bez usuwania" },
            { key: "updates", title: "Aktualizacje", value: "30", note: "programów ma nowszą wersję; sterowniki w Windows Update: 2" },
            { key: "programs", title: "Pozostałości", value: "23", note: "folderów po odinstalowanych programach · 4,9 GB" }] } }),
      space: view("space", "tree", { controls: [{ kind: "folder", id: "space", label: "Folder:", value: "C:\\", button: "Wybierz…" }, { kind: "button", id: "refresh", text: "Policz", primary: true },
        { kind: "segments", id: "view", value: "list", options: [{ value: "list", label: "Lista" }, { value: "map", label: "Mapa" }] }],
        actions: [{ id: "explore_selected", text: "Pokaż w Eksploratorze" }, { id: "delete", text: "Usuń do Kosza…", primary: true }],
        extra: { columns: [{ title: "Folder / plik", align: "w", width: 440 }, { title: "Rozmiar", align: "e", width: 100 }, { title: "Udział", align: "e", width: 75 },
          { title: "Plików", align: "e", width: 95 }, { title: "Co to jest", align: "w", width: 500 }], root, empty: "", selected: "s1" } }),
      cache: view("cache", "list", { controls: [{ kind: "button", id: "refresh", text: "Przelicz ponownie" }], actions: [{ id: "clean", text: "Wyczyść zaznaczone", primary: true }],
        primary: "clean", list: list(cacheCols, cacheRows) }),
      programs: view("programs", "list", { controls: [{ kind: "button", id: "refresh", text: "Wczytaj programy" }, { kind: "select", id: "filter", label: "Pokaż:", value: "Wszystkie", options: ["Wszystkie", "Nieużywane od pół roku"] }],
        actions: [{ id: "compress", text: "Skompresuj zaznaczone", tip: "Zamiast usuwać…" }, { id: "uncompress", text: "Cofnij kompresję" }, { id: "uninstall", text: "Odinstaluj / usuń zaznaczone", primary: true }],
        list: list(progCols, [games, progs, leftovers]) }),
      updates: mockUpdates(view, cols, "all"),
      dups: view("dups", "list", { scanned: false, controls: [{ kind: "folder", id: "dups", label: "Folder:", value: "C:\\Users\\you\\Downloads", button: "Wybierz…" },
        { kind: "button", id: "refresh", text: "Szukaj duplikatów", primary: true }], actions: [{ id: "delete", text: "Usuń zaznaczone", primary: true }],
        list: list(cacheCols, [], { empty: "Wybierz folder (np. Pobrane albo Zdjęcia) i kliknij „Szukaj duplikatów”." }) }),
      large: view("large", "list", { scanned: true, controls: [{ kind: "button", id: "refresh", text: "Szukaj", primary: true }],
        list: list(cacheCols, [], { empty: "Wszystko czyste — nie ma tu nic do usunięcia." }) }),
      dev: view("dev", "list", { controls: [{ kind: "folder", id: "projects", label: "Folder:", value: "C:\\Users\\you", button: "Wybierz…" },
        { kind: "python", id: "python", label: "Python:", value: "C:\\Python313\\python.exe", options: [] }, { kind: "button", id: "refresh", text: "Szukaj", primary: true }],
        list: list(cacheCols, [], { empty: "Szukam projektów, pakietów i narzędzi… zwykle kilkanaście sekund." }) }),
    },
  };
}

function mockMap(id) {
  const gb = (n) => n.toFixed(1).replace(".", ",") + " GB";
  const node = (label, n, kids, info) => ({ id: label, path: "C:\\" + label, label, bytes: n, size: gb(n), dir: !/\./.test(label), expandable: !!kids, info: info || "",
    kids: (kids || []).map(([l, b]) => ({ id: label + "|" + l, path: "C:\\" + label + "\\" + l, label: l, bytes: b, size: gb(b), dir: true })) });
  const tiles = [node("Program Files (x86)", 303, [["Steam", 262], ["Overwolf", 9], ["Microsoft", 8], ["Epic Games", 7], ["Windows Kits", 5]], "Zainstalowane programy (32-bitowe)"),
    node("Users", 301, [["you", 298], ["Public", 1.5]], "Foldery kont użytkowników"), node("Windows", 68, [["WinSxS", 21], ["System32", 19], ["Installer", 8], ["SysWOW64", 5]], "System Windows"),
    node("Program Files", 28, [["Docker", 4], ["Adobe", 9], ["Git", 1], ["NVIDIA Corporation", 6]]), node("ProgramData", 21.6, [["Package Cache", 9], ["Microsoft", 7]]),
    node("pagefile.sys", 14), node("hiberfil.sys", 12.7), node("swapfile.sys", .3)];
  const bytes = tiles.reduce((s, x) => s + x.bytes, 0) + 2;
  return { selected: null, map: { id, crumbs: id === "C:\\" ? [{ id: "C:\\", label: "C:\\" }] : [{ id: "C:\\", label: "C:\\" }, { id, label: id.split("|").pop() }], bytes, size: gb(bytes), tiles,
    rest: { label: "pozostałe, mniejsze", bytes: 2, size: gb(2) } } };
}
function mockUpdates(view, cols, show) {
  const ucols = cols([["Program / urządzenie", 330, "w"], ["Stan", 400, "w"], ["Wersja", 170, "w"], ["Data", 105, "w"]]);
  const e = (id, label, tone, status, ver, date, checkable) => ({ id, label, values: [status, ver || "—", date || "—"], tone, checkable: !!checkable, checked: false });
  const all = [
    ["Programy", [e("p1", "Visual Studio Code", "recommended", "Nowa wersja: 1.97.2", "1.96.4 → 1.97.2", "", 1), e("p2", "Discord", "recommended", "Nowa wersja: 1.0.9180", "1.0.9178 → 1.0.9180", "", 1)]],
    ["Karta graficzna", [e("g1", "NVIDIA GeForce RTX 3070 Ti", "check", "Najnowszy sprawdzisz w aplikacji NVIDIA", "616.92 (32.0.16.1692)", "2026-11-20"),
      e("g2", "Stara kopia sterownika: NVIDIA (karta graficzna)", "skip", "Zbędna kopia w magazynie sterowników — 2,85 GB", "616.56 (32.0.16.1656)", "2026-09-03"),
      e("g3", "Stara kopia sterownika: NVIDIA (karta graficzna)", "skip", "Zbędna kopia w magazynie sterowników — 2,82 GB", "610.62 (32.0.16.1062)", "2026-07-05")]],
    ["Procesor i chipset", [e("c1", "AMD Ryzen 7 5800X3D 8-Core Processor", "ok", "Nie potrzebuje osobnego sterownika"),
      e("c2", "AMD GPIO Controller", "ok", "Aktualny — Windows Update nie ma nowszej wersji", "2.2.0.130", "2025-04-02")]],
    ["Dźwięk i słuchawki", [e("a1", "Realtek High Definition Audio", "recommended", "Nowsza wersja w Windows Update: 6.0.9733.1", "6.0.9600.1", "2025-01-12"),
      e("a2", "Logitech PRO X Wireless Gaming Headset", "auto", "Aktualizowany automatycznie przez Windows", "10.0.26100.1", "2006-06-21")]],
    ["Płyta główna i BIOS", [e("b1", "BIOS płyty głównej MAG B550 TOMAHAWK", "careful", "Aktualizuj tylko według instrukcji producenta", "1.H0", "2025-03-11"),
      e("b2", "Realtek PCIe GbE Family Controller (oferta Windows Update)", "skip", "Zbędna — nie nowsza niż zainstalowana (10.68.815)", "10.53.0", "2022-01-05")]],
    ["Systemowe (sterowniki Windows)", [e("w1", "PCI Express Root Port", "auto", "Aktualizowany automatycznie przez Windows", "10.0.26100.1", "2006-06-21")]],
  ];
  const states = { all: null, recommended: ["recommended", "check"], ok: ["ok", "auto", "careful", "unknown"], skip: ["skip"] };
  const count = (f) => all.reduce((n, [, rows]) => n + rows.filter((r) => !states[f] || states[f].includes(r.tone)).length, 0);
  const rows = all.map(([label, kids], i) => {
    const k = kids.filter((r) => !states[show] || states[show].includes(r.tone));
    return k.length ? { id: "sec" + i, label, values: [`${k.length} pozycji`, "", ""], group: true, open: true, checkable: false, kids: k } : null;
  }).filter(Boolean);
  return view("updates", "list", { scanned: true,
    controls: [{ kind: "button", id: "refresh", text: "Sprawdź aktualizacje" },
      { kind: "segments", id: "show", value: show, options: [{ value: "all", label: "Wszystko", count: count("all"), tone: "" },
        { value: "recommended", label: "Zalecane", count: count("recommended"), tone: "recommended" },
        { value: "ok", label: "Nie wymaga aktualizacji", count: count("ok"), tone: "ok" }, { value: "skip", label: "Zbędne", count: count("skip"), tone: "skip" }] }],
    actions: [{ id: "maker", text: "Strona producenta" }, { id: "windows_update", text: "Otwórz Windows Update" },
      { id: "old_copies", text: "Pokaż, gdzie usunąć stare kopie" }, { id: "update", text: "Aktualizuj zaznaczone programy", primary: true }],
    primary: "update",
    list: { columns: ucols, risk: false, selectAll: true, selectable: true, rows, empty: "Nic tu nie ma w tym widoku.",
      summary: { count: 0, size: 0, text: "Nic nie zaznaczono" }, filter: "", selected: null, total: rows.length } });
}

/* go */
if (MOCK) boot();
else if (window.pywebview && window.pywebview.api && window.pywebview.api.init) boot();
else window.addEventListener("pywebviewready", boot, { once: true });
