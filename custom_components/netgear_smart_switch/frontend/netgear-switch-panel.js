/*
 * Sidebar panel and dashboard card for the Netgear Smart Switch integration.
 * Served by the integration itself, no dashboard resource needed.
 * As a card: type: custom:netgear-switch-card
 */
const TEXT = {
  de: {
    title: "Netgear Switch", loading: "Lade …", empty: "Kein Switch eingerichtet oder noch nicht verbunden.",
    error: "Daten nicht verfügbar", admin: "Diese Ansicht ist nur für Administratoren.",
    offline: "Keine Verbindung zum Switch. Angezeigt werden die letzten Werte.",
    connected: "Verbundene Ports", of: "von", poe: "PoE-Leistung", throughput: "Durchsatz", throughputSub: "Empfang aller Ports",
    restart: "Letzter Neustart", ago: (d) => (d === 1 ? "vor 1 Tag" : `vor ${d} Tagen`), today: "heute", firmware: "Firmware",
    front: "Ports", frontHint: "Port antippen für Details", off: "Ohne Verbindung", slow: "10 oder 100 Mbit/s", fast: "1 Gbit/s oder mehr",
    power: "Liefert PoE", history: "Durchsatz der letzten 2 Stunden", building: "Der Verlauf baut sich nach dem Start von Home Assistant auf.",
    top: "Aktivste Ports", quiet: "Gerade kein nennenswerter Verkehr.", all: "Alle Ports", port: "Port", name: "Beschreibung", link: "Verbindung",
    speed: "Geschwindigkeit", rx: "Empfang", tx: "Senden", rxTotal: "Empfangen gesamt", txTotal: "Gesendet gesamt", up: "verbunden", down: "getrennt",
    unknown: "unbekannt", close: "Schließen", notes: "Hinweise", portPower: "PoE-Leistung",
    poeState: { disabled: "Aus", searching: "Kein Gerät", delivering: "Versorgt", fault: "Fehler", test: "Test", other_fault: "Anderer Fehler" },
    silent: (p) => `Port ${p} ist verbunden, hat aber noch nie Daten empfangen.`, fault: (p) => `Port ${p} meldet einen PoE-Fehler.`,
    budget: (v) => `Das PoE-Budget ist zu ${v} % ausgelastet.`,
  },
  en: {
    title: "Netgear switch", loading: "Loading …", empty: "No switch set up, or not connected yet.",
    error: "Data not available", admin: "This view is for administrators only.",
    offline: "No connection to the switch. Showing the last values.",
    connected: "Connected ports", of: "of", poe: "PoE power", throughput: "Throughput", throughputSub: "Received on all ports",
    restart: "Last restart", ago: (d) => (d === 1 ? "1 day ago" : `${d} days ago`), today: "today", firmware: "Firmware",
    front: "Ports", frontHint: "Select a port for details", off: "No link", slow: "10 or 100 Mbit/s", fast: "1 Gbit/s or more",
    power: "Supplies PoE", history: "Throughput over the last 2 hours", building: "The history builds up after Home Assistant starts.",
    top: "Busiest ports", quiet: "No notable traffic right now.", all: "All ports", port: "Port", name: "Description", link: "Link",
    speed: "Speed", rx: "Received", tx: "Sent", rxTotal: "Received in total", txTotal: "Sent in total", up: "connected", down: "disconnected",
    unknown: "unknown", close: "Close", notes: "Notes", portPower: "PoE power",
    poeState: { disabled: "Off", searching: "No device", delivering: "Supplying", fault: "Fault", test: "Test", other_fault: "Other fault" },
    silent: (p) => `Port ${p} is connected but has never received any data.`, fault: (p) => `Port ${p} reports a PoE fault.`,
    budget: (v) => `${v} % of the PoE budget is in use.`,
  },
};

const REFRESH = 10000;
const WINDOW = 7200;
// Port descriptions come from the switch: escape everything that is not a number made here.
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const BOLT = '<svg class="bolt" viewBox="0 0 24 24" aria-hidden="true"><path d="M11 21h-1l1-7H7.5c-.9 0-.3-.8-.3-.8L13 3h1l-1 7h3.5c.5 0 .6.3.4.6z"/></svg>';

const STYLE = `
:host{display:block;--c1:#257de0;--c2:#f47230;--fast:#257de0;--slow:#84b9f3;--warn:#fbb315;--bad:#dc3c3d;
  --ink:var(--primary-text-color,#191919);--ink2:var(--secondary-text-color,#666);--card:var(--ha-card-background,var(--card-background-color,#fff));
  --line:var(--divider-color,#e7e7e7);--mute:color-mix(in srgb,var(--ink) 10%,var(--card));color:var(--ink);
  font-family:var(--ha-font-family-body,var(--paper-font-body1_-_font-family,Roboto,system-ui,sans-serif));font-size:14px;line-height:1.45}
:host([dark]){--c1:#338ced;--c2:#e76624;--fast:#338ced;--slow:#1757ac}
:host([page]){min-height:100vh;background:var(--primary-background-color,#f9f9f9)}
*{box-sizing:border-box}
.bar{display:flex;align-items:center;gap:8px;height:var(--header-height,56px);padding:0 16px;background:var(--app-header-background-color,var(--card));
  color:var(--app-header-text-color,var(--ink));border-bottom:1px solid var(--line);font-size:20px;position:sticky;top:0;z-index:2}
.wrap{max-width:1200px;margin:0 auto;padding:16px;display:grid;gap:16px}
:host(:not([page])) .wrap{padding:0}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--ha-card-border-radius,12px);padding:16px;min-width:0}
.head{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline}
h1,h2{margin:0;font-weight:500}h1{font-size:22px}h2{font-size:16px}
.sub{color:var(--ink2)}.head .tabs{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.tabs button{border:1px solid var(--line);border-radius:16px;padding:4px 12px}.tabs button[aria-pressed=true]{border-color:var(--c1);box-shadow:inset 0 0 0 1px var(--c1)}
button:focus-visible{outline:2px solid var(--c1);outline-offset:2px}
.kpis{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
.kpi b{display:block;font-size:28px;font-weight:500;line-height:1.3}.kpi b small{font-size:15px;color:var(--ink2);font-weight:400}
.meter{height:6px;border-radius:3px;background:var(--mute);margin-top:8px;overflow:hidden}.meter i{display:block;height:100%;border-radius:3px;background:var(--c1)}
.title{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin-bottom:12px}
.front{display:flex;flex-wrap:wrap;gap:8px 20px}
.group{display:grid;grid-auto-flow:column;grid-template-rows:auto auto;gap:6px}
.p{position:relative;width:60px;height:46px;border-radius:6px;background:var(--mute);color:var(--ink2);font-size:15px;padding:0}
.p.slow{background:var(--slow);color:#0b0b0b}.p.fast{background:var(--fast);color:#fff}:host([dark]) .p.slow{color:#fff}
.p[aria-pressed=true]{outline:2px solid var(--ink);outline-offset:2px}
.p .bolt{position:absolute;right:3px;top:3px}.bolt{width:14px;height:14px;fill:currentColor}
.p.fault::after{content:"!";position:absolute;left:5px;top:1px;font-weight:700;color:var(--bad)}
.legend{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:12px;color:var(--ink2);font-size:13px}.legend span{display:flex;align-items:center;gap:6px}
.key{width:12px;height:12px;border-radius:3px}.lkey{width:14px;height:3px;border-radius:2px}
.detail{margin-top:16px;border-top:1px solid var(--line);padding-top:16px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:0 0 12px}.facts dt{color:var(--ink2);font-size:13px}.facts dd{margin:0}
.x{margin-left:auto;padding:4px 10px;border:1px solid var(--line);border-radius:16px}
.two{display:grid;gap:16px;grid-template-columns:minmax(0,3fr) minmax(0,2fr)}@media(max-width:860px){.two{grid-template-columns:minmax(0,1fr)}}
.chart{position:relative}.chart svg{display:block;width:100%;height:180px;overflow:visible}
.chart text{fill:var(--ink2);font-size:12px}.grid{stroke:var(--line);stroke-width:1}.cross{stroke:var(--ink2);stroke-width:1;visibility:hidden}
.tip{position:absolute;top:0;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:13px;box-shadow:0 2px 8px #0003;white-space:nowrap;visibility:hidden}
.tip div{display:flex;align-items:center;gap:6px}
.row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;width:100%;text-align:left;padding:6px 0}
.row span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.row .meter{grid-column:1/-1;margin:0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}th{font-weight:500;color:var(--ink2);padding:0}th button{padding:8px 10px;width:100%;text-align:inherit}
.n,.n button{text-align:right}tr:last-child td{border-bottom:0}td.off{color:var(--ink2)}td .bolt{vertical-align:-2px;fill:var(--c1)}
.note{display:flex;gap:10px;align-items:flex-start;padding:4px 0}.note i{flex:none;font-style:normal;font-weight:700;width:20px;height:20px;border-radius:50%;background:var(--warn);color:#0b0b0b;text-align:center;line-height:20px;font-size:13px}
@media(max-width:600px){.kpis{gap:10px;grid-template-columns:repeat(2,minmax(0,1fr))}.kpi{padding:12px}.kpi b{font-size:20px}.kpi b small{font-size:13px}.front{display:block}.group{grid-auto-flow:row;grid-template-rows:none;grid-template-columns:repeat(6,1fr);margin-bottom:8px}.p{width:auto}}
`;

class NetgearSwitchView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._port = null;
    this._sort = { key: "number", down: false };
    this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    this.shadowRoot.addEventListener("pointermove", (ev) => this._hover(ev));
    this.shadowRoot.addEventListener("pointerout", (ev) => ev.target.closest?.(".chart") && !ev.target.closest(".chart").contains(ev.relatedTarget) && this._leave());
    this._visible = () => !document.hidden && this._load();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass.themes?.darkMode));
    if (this._menu) this._menu.hass = hass;
    if (first) this._load();
  }

  set narrow(value) {
    this._narrow = value;
    if (this._menu) this._menu.narrow = value;
  }

  connectedCallback() {
    this._timer = setInterval(this._visible, REFRESH);
    document.addEventListener("visibilitychange", this._visible);
    this._render();
    if (this._hass) this._load();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    document.removeEventListener("visibilitychange", this._visible);
  }

  get t() {
    return TEXT[(this._hass?.language || "en").startsWith("de") ? "de" : "en"];
  }

  async _load() {
    if (!this._hass) return;
    const ticket = (this._ticket = (this._ticket || 0) + 1);
    const msg = { type: "netgear_smart_switch/overview" };
    if (this._switch) msg.switch = this._switch;
    if (this._port) msg.port = this._port;
    try {
      const data = await this._hass.callWS(msg);
      if (ticket !== this._ticket) return; // a newer request is under way
      this._data = data;
      this._error = null;
    } catch (err) {
      if (ticket !== this._ticket) return;
      this._error = err?.code === "unauthorized" ? "admin" : "error";
    }
    if (!this._hovering) this._render();
  }

  // ---------------------------------------------------------------- numbers
  _num(value, digits = 0) {
    return Number(value).toLocaleString(this._hass?.language || "en", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  _rate(mbit) {
    if (mbit == null) return "–";
    if (mbit >= 1000) return `${this._num(mbit / 1000, 2)} Gbit/s`;
    return `${this._num(mbit, mbit >= 100 || mbit === 0 ? 0 : mbit >= 1 ? 1 : 2)} Mbit/s`;
  }

  _size(bytes) {
    if (bytes == null) return "–";
    const units = ["B", "kB", "MB", "GB", "TB", "PB"];
    let i = 0;
    while (bytes >= 1000 && i < units.length - 1) [bytes, i] = [bytes / 1000, i + 1];
    return `${this._num(bytes, i && bytes < 100 ? 1 : 0)} ${units[i]}`;
  }

  _speed(mbit) {
    return !mbit ? "–" : mbit >= 1000 ? `${this._num(mbit / 1000, mbit % 1000 ? 1 : 0)} Gbit/s` : `${mbit} Mbit/s`;
  }

  // ----------------------------------------------------------------- render
  _render() {
    const root = this.shadowRoot, t = this.t, page = this.hasAttribute("page");
    if (!this._body) {
      root.innerHTML = `<style>${STYLE}</style>${page ? `<div class="bar"><span class="menu"></span><span class="bt"></span></div>` : ""}<div class="wrap"></div>`;
      this._body = root.querySelector(".wrap");
      if (page) {
        this._menu = document.createElement("ha-menu-button");
        this._menu.hass = this._hass;
        this._menu.narrow = this._narrow;
        root.querySelector(".menu").append(this._menu);
      }
    }
    if (page) root.querySelector(".bt").textContent = t.title;
    const focus = root.activeElement?.dataset?.f, left = root.querySelector(".scroll")?.scrollLeft;
    const s = this._data?.switch;
    if (!s) {
      this._body.innerHTML = `<div class="card sub">${this._error ? t[this._error] : this._data ? t.empty : t.loading}</div>`;
      return;
    }
    this._charts = {};
    this._body.innerHTML = this._head(s) + this._kpis(s) + this._front(s) + this._notes(s) + `<div class="two">${this._history(s)}${this._top(s)}</div>` + this._table(s);
    if (focus) root.querySelector(`[data-f="${CSS.escape(focus)}"]`)?.focus({ preventScroll: true });
    if (left) root.querySelector(".scroll").scrollLeft = left;
  }

  _head(s) {
    const t = this.t, list = this._data.switches;
    const tabs = list.length > 1 ? `<div class="tabs">${list.map((x) => `<button data-switch="${esc(x.id)}" data-f="s${esc(x.id)}" aria-pressed="${x.id === s.id}">${esc(x.name)}</button>`).join("")}</div>` : "";
    const warn = this._error || !s.online ? `<div class="card note" role="status"><i aria-hidden="true">!</i><span>${this._error ? t.error : t.offline}</span></div>` : "";
    return `<div class="head"><h1>${esc(s.name || s.model)}</h1><span class="sub">${esc(s.model)}${s.firmware ? ` · ${t.firmware} ${esc(s.firmware)}` : ""}</span>${tabs}</div>${warn}`;
  }

  _kpis(s) {
    const t = this.t, up = s.ports.filter((p) => p.link).length, share = s.poe_budget ? Math.min(100, (100 * s.poe_usage) / s.poe_budget) : 0;
    const days = s.boot_time ? Math.floor((Date.now() - new Date(s.boot_time)) / 86400000) : null;
    const total = s.history.length ? s.history[s.history.length - 1][1] : null;
    const tile = (label, value, extra = "") => `<div class="card kpi"><span class="sub">${label}</span><b>${value}</b>${extra}</div>`;
    return `<div class="kpis">
      ${tile(t.connected, `${up} <small>${t.of} ${s.ports.length}</small>`)}
      ${s.poe_usage != null ? tile(t.poe, `${this._num(s.poe_usage)} W${s.poe_budget ? ` <small>${t.of} ${this._num(s.poe_budget)} W</small>` : ""}`, s.poe_budget ? `<div class="meter"><i style="width:${share}%"></i></div>` : "") : ""}
      ${tile(t.throughput, this._rate(total), `<span class="sub">${t.throughputSub}</span>`)}
      ${days != null ? tile(t.restart, days < 1 ? t.today : t.ago(days), `<span class="sub">${esc(new Date(s.boot_time).toLocaleString(this._hass.language, { dateStyle: "medium", timeStyle: "short" }))}</span>`) : ""}</div>`;
  }

  _class(p) {
    return `${!p.link ? "" : p.speed >= 1000 ? "fast" : "slow"}${/fault/.test(p.poe_status || "") ? " fault" : ""}`;
  }

  _front(s) {
    const t = this.t;
    const port = (p) => {
      const words = [`${t.port} ${p.number}`, p.alias, p.link ? this._speed(p.speed) : t.off, p.poe_status === "delivering" ? t.power : ""].filter(Boolean).join(", ");
      return `<button class="p ${this._class(p)}" data-port="${p.number}" data-f="p${p.number}" aria-pressed="${p.number === this._port}" title="${esc(words)}" aria-label="${esc(words)}">${p.number}${p.poe_status === "delivering" ? BOLT : ""}</button>`;
    };
    // Like on the device: odd ports above even ones, uplink ports without PoE in a group of their own.
    const poe = s.ports.filter((p) => p.poe_status), rest = s.ports.filter((p) => !p.poe_status);
    const groups = (poe.length && rest.length && rest.length <= 8 ? [poe, rest] : [s.ports]).map((g) => `<div class="group">${g.map(port).join("")}</div>`).join("");
    const key = (color, label) => `<span><i class="key" style="background:${color}"></i>${label}</span>`;
    return `<div class="card"><div class="title"><h2>${t.front}</h2><span class="sub">${t.frontHint}</span></div><div class="front">${groups}</div>
      <div class="legend">${key("var(--fast)", t.fast)}${key("var(--slow)", t.slow)}${key("var(--mute)", t.off)}${poe.length ? `<span>${BOLT}${t.power}</span>` : ""}</div>${this._detail(s)}</div>`;
  }

  _detail(s) {
    const t = this.t, p = s.ports.find((x) => x.number === this._port);
    if (!p) return "";
    const fact = (k, v) => `<div><dt>${k}</dt><dd>${v}</dd></div>`;
    const series = s.port_history?.port === p.number ? s.port_history.points : [];
    return `<div class="detail"><div class="title"><h2>${t.port} ${p.number}${p.alias ? ` · ${esc(p.alias)}` : ""}</h2><button class="x" data-port="${p.number}" data-f="x">${t.close}</button></div>
      <dl class="facts">${fact(t.link, p.link == null ? t.unknown : p.link ? `${t.up}, ${this._speed(p.speed)}` : t.down)}${p.poe_status ? fact("PoE", t.poeState[p.poe_status] || esc(p.poe_status)) : ""}${p.poe_power != null ? fact(t.portPower, `${this._num(p.poe_power, 1)} W`) : ""}
      ${fact(t.rx, this._rate(p.rx_rate))}${fact(t.tx, this._rate(p.tx_rate))}${fact(t.rxTotal, this._size(p.rx_bytes))}${fact(t.txTotal, this._size(p.tx_bytes))}</dl>
      ${this._chart("port", series, [[t.rx, "var(--c1)"], [t.tx, "var(--c2)"]])}</div>`;
  }

  _notes(s) {
    const t = this.t, out = [];
    for (const p of s.ports) {
      if (/fault/.test(p.poe_status || "")) out.push(t.fault(p.number));
      if (p.link && p.rx_bytes === 0) out.push(t.silent(p.number));
    }
    const share = s.poe_budget ? Math.round((100 * s.poe_usage) / s.poe_budget) : 0;
    if (share >= 85) out.push(t.budget(share));
    return out.length ? `<div class="card"><div class="title"><h2>${t.notes}</h2></div>${out.map((x) => `<div class="note"><i aria-hidden="true">!</i><span>${esc(x)}</span></div>`).join("")}</div>` : "";
  }

  _history(s) {
    return `<div class="card"><div class="title"><h2>${this.t.history}</h2><span class="sub">${this.t.throughputSub}</span></div>${this._chart("total", s.history, [[this.t.throughput, "var(--c1)"]])}</div>`;
  }

  _chart(id, points, series) {
    if (points.length < 3) return `<p class="sub">${this.t.building}</p>`;
    const W = 600, H = 180, L = 46, B = 22, T = 8, end = points[points.length - 1][0], start = Math.max(end - WINDOW, points[0][0]);
    const top = Math.max(...points.flatMap((p) => p.slice(1).map((v) => v || 0)));
    const unit = 10 ** Math.floor(Math.log10(top || 1)), max = [1, 2, 4, 5, 10].map((k) => k * unit).find((v) => v >= top) || 1;
    const x = (at) => L + ((at - start) / (end - start || 1)) * (W - L), y = (v) => T + (1 - v / max) * (H - T - B);
    // A missing value (counter reset, switch away) interrupts the line.
    const path = (n) => points.reduce(([d, pen], p) => (p[n] == null ? [d, "M"] : [`${d}${pen}${x(p[0]).toFixed(1)},${y(p[n]).toFixed(1)}`, "L"]), ["", "M"])[0];
    const clock = (at) => new Date(at * 1000).toLocaleTimeString(this._hass.language, { hour: "2-digit", minute: "2-digit" });
    const label = (v) => this._num(v, max < 1 ? 2 : max < 4 ? 1 : 0);
    this._charts[id] = { points, series, x, W, clock };
    const ticks = [0, 0.5, 1].map((f) => `<line class="grid" x1="${L}" x2="${W}" y1="${y(max * f)}" y2="${y(max * f)}"/>`).join("");
    const pct = (v, of) => `${((100 * v) / of).toFixed(2)}%`;
    const words = (style, text) => `<span class="ax" style="position:absolute;color:var(--ink2);font-size:12px;${style}">${text}</span>`;
    return `<div class="chart" data-chart="${id}"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(series.map((v) => v[0]).join(", "))}, Mbit/s">${ticks}
      ${series.map(([, color], n) => `<path d="${path(n + 1)}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`).join("")}<line class="cross" y1="${T}" y2="${H - B}" vector-effect="non-scaling-stroke"/></svg>
      ${[0, 0.5, 1].map((f) => words(`right:${pct(W - L + 6, W)};top:${y(max * f) - 9}px`, label(max * f))).join("")}
      ${words(`left:${pct(L, W)};bottom:0`, clock(start))}${words("right:0;bottom:0", clock(end))}<div class="tip"></div></div>
      <div class="legend">${series.length > 1 ? series.map(([name, color]) => `<span><i class="lkey" style="background:${color}"></i>${name}</span>`).join("") : ""}<span>Mbit/s</span></div>`;
  }

  _top(s) {
    const t = this.t, sum = (p) => (p.rx_rate || 0) + (p.tx_rate || 0);
    const rows = s.ports.filter((p) => sum(p) >= 0.05).sort((a, b) => sum(b) - sum(a)).slice(0, 6), max = rows.length ? sum(rows[0]) : 1;
    return `<div class="card"><div class="title"><h2>${t.top}</h2><span class="sub">${t.rx} + ${t.tx}</span></div>${rows.map((p) => `<button class="row" data-port="${p.number}" data-open="1" data-f="t${p.number}" title="${t.rx} ${this._rate(p.rx_rate)}, ${t.tx} ${this._rate(p.tx_rate)}">
      <span>${t.port} ${p.number}${p.alias ? ` · ${esc(p.alias)}` : ""}</span><span>${this._rate(sum(p))}</span><span class="meter"><i style="width:${Math.max(1, (100 * sum(p)) / max)}%"></i></span></button>`).join("") || `<p class="sub">${t.quiet}</p>`}</div>`;
  }

  _table(s) {
    const t = this.t, { key, down } = this._sort;
    const cols = [["number", t.port, 0], ["alias", t.name, 0], ["link", t.link, 0], ["speed", t.speed, 1], ["poe_status", "PoE", 0], ["rx_rate", t.rx, 1], ["tx_rate", t.tx, 1], ["rx_bytes", t.rxTotal, 1], ["tx_bytes", t.txTotal, 1]];
    const value = (p) => (key === "alias" || key === "poe_status" ? String(p[key] || "") : Number(p[key] ?? -1));
    const ports = [...s.ports].sort((a, b) => {
      const [u, v] = [value(a), value(b)], order = typeof u === "string" ? u.localeCompare(v) : u - v;
      return (down ? -order : order) || a.number - b.number;
    });
    const th = cols.map(([k, label, n]) => `<th class="${n ? "n" : ""}" aria-sort="${k === key ? (down ? "descending" : "ascending") : "none"}"><button data-sort="${k}" data-f="h${k}">${label}${k === key ? (down ? " ↓" : " ↑") : ""}</button></th>`).join("");
    return `<div class="card"><div class="title"><h2>${t.all}</h2></div><div class="scroll"><table><thead><tr>${th}</tr></thead><tbody>${ports.map((p) => `<tr><td>${p.number}</td><td>${esc(p.alias)}</td>
      <td class="${p.link ? "" : "off"}">${p.link == null ? t.unknown : p.link ? t.up : t.down}</td><td class="n">${this._speed(p.speed)}</td><td>${p.poe_status ? `${p.poe_status === "delivering" ? BOLT : ""} ${t.poeState[p.poe_status] || esc(p.poe_status)}` : "–"}</td>
      <td class="n">${this._rate(p.rx_rate)}</td><td class="n">${this._rate(p.tx_rate)}</td><td class="n">${this._size(p.rx_bytes)}</td><td class="n">${this._size(p.tx_bytes)}</td></tr>`).join("")}</tbody></table></div></div>`;
  }

  // ------------------------------------------------------------ interaction
  _click(ev) {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.port) {
      const n = Number(b.dataset.port);
      this._port = n === this._port && !b.dataset.open ? null : n;
      this._load();
    } else if (b.dataset.switch) {
      this._switch = b.dataset.switch;
      this._port = null;
      this._load();
    } else if (b.dataset.sort) {
      const key = b.dataset.sort;
      this._sort = { key, down: key === this._sort.key ? !this._sort.down : /rate|bytes|speed|link/.test(key) };
    }
    this._render();
  }

  _hover(ev) {
    const box = ev.target.closest?.(".chart"), c = box && this._charts?.[box.dataset.chart];
    if (!c) return;
    this._hovering = true;
    const r = box.getBoundingClientRect(), at = ((ev.clientX - r.left) / r.width) * c.W;
    const p = c.points.reduce((best, q) => (Math.abs(c.x(q[0]) - at) < Math.abs(c.x(best[0]) - at) ? q : best));
    const px = (c.x(p[0]) / c.W) * r.width, cross = box.querySelector(".cross"), tip = box.querySelector(".tip");
    cross.setAttribute("x1", c.x(p[0]));
    cross.setAttribute("x2", c.x(p[0]));
    tip.innerHTML = `<div class="sub">${c.clock(p[0])}</div>${c.series.map(([name, color], n) => `<div><i class="lkey" style="background:${color}"></i>${name} ${this._rate(p[n + 1])}</div>`).join("")}`;
    tip.style.left = px > r.width / 2 ? "auto" : `${px + 10}px`;
    tip.style.right = px > r.width / 2 ? `${r.width - px + 10}px` : "auto";
    cross.style.visibility = tip.style.visibility = "visible";
  }

  _leave() {
    this._hovering = false;
    this.shadowRoot.querySelectorAll(".cross,.tip").forEach((e) => (e.style.visibility = "hidden"));
  }
}

class NetgearSwitchPanel extends NetgearSwitchView {
  connectedCallback() {
    this.setAttribute("page", "");
    super.connectedCallback();
  }
}

class NetgearSwitchCard extends NetgearSwitchView {
  setConfig() {}

  getCardSize() {
    return 20;
  }

  getGridOptions() {
    return { columns: "full" };
  }

  static getStubConfig() {
    return {};
  }
}

if (!customElements.get("netgear-switch-panel")) customElements.define("netgear-switch-panel", NetgearSwitchPanel);
if (!customElements.get("netgear-switch-card")) customElements.define("netgear-switch-card", NetgearSwitchCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "netgear-switch-card"))
  window.customCards.push({ type: "netgear-switch-card", name: "Netgear Switch", description: "Ports, PoE und Durchsatz des Switches" });
