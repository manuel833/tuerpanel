// Verwaltungspanel der Türpanel-Integration.
// ---------- Sprache ----------
// Die Oberfläche ist deutsch geschrieben. Für andere Sprachen werden die angezeigten Texte übersetzt.
let EN = null, PATTERNS = [], LOCALE = 'de-DE';
async function setLanguage(lang) {
  if (!lang || lang.toLowerCase().startsWith('de')) { EN = null; LOCALE = 'de-DE'; return; }
  const get = (f) => fetch(new URL(f + new URL(import.meta.url).search, import.meta.url)).then((r) => r.json());
  const [ui, msgs] = await Promise.all([get('en.json'), get('messages_en.json')]);
  EN = new Map(Object.entries({ ...msgs, ...ui }));
  PATTERNS = [...EN].filter(([k]) => k.includes('{}')).sort((a, b) => b[0].replace(/{}/g, '').length - a[0].replace(/{}/g, '').length)
    .map(([k, v]) => [new RegExp('^' + k.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/{}/g, '(.+?)') + '$'), v]);
  LOCALE = lang;
}
function tr(text) {
  if (!EN || !text) return text;
  const s = String(text).replace(/\s+/g, ' ').trim();
  if (!s) return text;
  let out = EN.get(s);
  if (out === undefined) {
    for (const [re, v] of PATTERNS) {
      const m = re.exec(s);
      if (m) { let i = 1; out = v.replace(/{}/g, () => tr(m[i++])); break; }
    }
  }
  if (out === undefined && s.includes(' · ')) out = s.split(' · ').map(tr).join(' · ');
  if (out === undefined) return text;
  return (/^\s/.test(text) ? ' ' : '') + out + (/\s$/.test(text) ? ' ' : '');
}
function translate(root) {
  if (!EN) return;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (n.parentElement.closest('[translate=no]')) continue;
    const t = tr(n.nodeValue); if (t !== n.nodeValue) n.nodeValue = t;
  }
  root.querySelectorAll('[placeholder],[title],[aria-label],optgroup[label]').forEach((el) => {
    if (el.closest('[translate=no]')) return;
    for (const a of ['placeholder', 'title', 'aria-label', 'label']) if (el.hasAttribute(a) && !(a === 'placeholder' && el.dataset.raw !== undefined)) el.setAttribute(a, tr(el.getAttribute(a)));
  });
}
const put = (el, html) => { el.innerHTML = html; translate(el); };
const ask = (q) => window.confirm(tr(q));
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clone = (v) => JSON.parse(JSON.stringify(v));
const DAYS = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
const TABS = [['home', 'Übersicht'], ['users', 'Benutzer'], ['tags', 'Schlüssel'], ['channels', 'Steuerung'], ['sound', 'Töne'], ['auto', 'Automationen'], ['display', 'Gerät'], ['texts', 'Texte'], ['log', 'Protokoll']];
const SYNC = { idle: 'Bereit', connecting: 'Verbindung wird aufgebaut …', syncing: 'Übertragung läuft …', done: 'Auf dem neuesten Stand', error: 'Übertragung fehlgeschlagen', offline: 'Wartet auf Verbindung' };
const LINK = { online: ['ok', 'Verbunden'], connecting: ['', 'Verbinde …'], offline: ['err', 'Nicht verbunden'] };
// Bedienelemente, die einen Befehl an das Gerät senden.
const NEEDS_LINK = '[data-c]:not([data-c=sync]):not([data-c=check_updates]):not([data-c=clear_log]):not([data-c=mute_bell]):not([data-c=mute_all]),[data-a=calibrate],[data-a=cred],[data-a=identify],[data-a=deltag],[data-a=play],[data-a=setpin],[data-a=sendmsg]';
const OPS = { auto: 'Standardaktion', on: 'Einschalten oder öffnen', off: 'Ausschalten oder schließen', toggle: 'Umschalten' };
const KIND = { granted: 'Zutritt gewährt', denied: 'Zutritt verweigert', login: 'Anmeldung am Menü', bell: 'Es hat geklingelt' };
// Ansichten der Vorschau: [Szene, Text-ID, Beschriftung]. Die Szenennummern stehen in tools/preview.cpp.
const SCENES = [['home', 0, '', 'Startseite'], ['good', 1, '', 'Begrüßung'], ['light', 2, '', 'Steuerungsmenü'], ['enter', 3, '', 'PIN-Eingabe'],
  ['ring', 11, 'ring', 'Klingeln'], ['checking', 11, 'checking', 'Prüfung'], ['wait', 5, '', 'PIN-Verarbeitung'], ['denied', 11, 'noaccess', 'Zutritt verweigert'], ['outtime', 11, 'outtime', 'Außerhalb der Zugangszeiten'], ['learn', 4, '', 'Schlüssel anlernen'], ['login', 10, '', 'Anmeldung am Menü'], ['twofa', 19, '', 'PIN nach dem Schlüssel'], ['boot', 14, '', 'Startanimation'], ['bootok', 15, '', 'Start: verbunden'], ['setup', 16, '', 'Ersteinrichtung'], ['setup2', 17, '', 'Ersteinrichtung: Zigbee verbunden'], ['pairing', 21, '', 'Kopplungscode'], ['nonet', 22, '', 'Kein WLAN'], ['update', 20, '', 'Firmware-Update']];
const TEXT_SCENE = { welcome: 1, welcome_sub: 1, lights: 2, alloff: 2, nolights: 2, triggered: 2, h_enter: 3, h_enroll: 4, scan: 4, slot: 4, wait: 5, calibrate: 6, first_sub: 7, h_pinset: 8, h_pinrepeat: 9, login_hint: 10, login_sub: 10, pinshort: 18, boot: 14, boot_skip: 14, boot_ok: 15, next: 11, ident: 12, identok: 13, twofa: 19, twofa_sub: 19, msg: 11 };
const WHY_GROUP = 'Zutrittsbeschränkungen';
const RANGES = [['', 'Gesamter Zeitraum'], ['0', 'Heute'], ['7', 'Letzte 7 Tage'], ['30', 'Letzte 30 Tage']];
const VERDICTS = [['', 'Zutritt gewähren'], ['noaccess', 'Zutritt verweigern'], ['outtime', 'Außerhalb der Zeiten'], ['expired', 'Zugang abgelaufen'], ['disabled', 'Zugang gesperrt'], ['condition', 'Bedingung nicht erfüllt']];
const LIMITS = [[0, 'Ohne Zeitlimit'], [60, '1 Stunde'], [240, '4 Stunden'], [1440, '1 Tag'], [10080, '1 Woche'], [43200, '30 Tage']];
const METHOD = { rfid: 'RFID', pin: 'PIN', unknown: '' };
const STYLES = [['info', 'Hinweis'], ['success', 'Erfolg'], ['warning', 'Warnung']];
const SPANS = [[10, '10 Sekunden'], [30, '30 Sekunden'], [60, '1 Minute'], [300, '5 Minuten'], [1800, '30 Minuten'], [3600, '1 Stunde']];
// Gegenstück zu WEATHER in protocol.py.
const WEATHER = { sunny: 1, 'clear-night': 2, partlycloudy: 3, cloudy: 4, rainy: 5, pouring: 5, snowy: 6, 'snowy-rainy': 6, hail: 6, lightning: 7, 'lightning-rainy': 7, fog: 8, windy: 9, 'windy-variant': 9, exceptional: 4 };
const opts = (list, cur) => list.map(([v, l]) => `<option value="${v}" ${v == cur ? 'selected' : ''}>${l}</option>`).join('');
// Gegenstück zu merge() in model.py.
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const isObj = (v) => v && typeof v === 'object' && !Array.isArray(v);
function merge(base, mine, theirs) {
  if (same(base, mine)) return clone(theirs);
  if (isObj(base) && isObj(mine) && isObj(theirs)) {
    const out = clone(theirs);
    for (const k of new Set([...Object.keys(base), ...Object.keys(mine)])) {
      if (same(base[k], mine[k])) continue;
      if (!(k in mine)) delete out[k];
      else out[k] = k in base && k in theirs ? merge(base[k], mine[k], theirs[k]) : clone(mine[k]);
    }
    return out;
  }
  if ([base, mine, theirs].every(Array.isArray) && base.length === mine.length && mine.length === theirs.length && base.every(isObj)) return base.map((b, i) => merge(b, mine[i], theirs[i]));
  return clone(mine);
}
const toHex = (v) => '#' + [Math.round((v >> 11) * 255 / 31), Math.round(((v >> 5) & 63) * 255 / 63), Math.round((v & 31) * 255 / 31)].map((x) => x.toString(16).padStart(2, '0')).join('');
const to565 = (h) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.substr(i, 2), 16)); return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3); };

const CSS = `
:host{display:block;min-height:100vh;background:var(--primary-background-color,#fafafa);color:var(--primary-text-color,#212121);font-family:var(--ha-font-family-body,Roboto,system-ui,sans-serif);font-size:14px;--acc:var(--primary-color,#03a9f4);--card:var(--card-background-color,#fff);--line:var(--divider-color,rgba(127,127,127,.25));--mut:var(--secondary-text-color,#727272);--ok:var(--success-color,#43a047);--err:var(--error-color,#db4437)}
*{box-sizing:border-box}
header{position:sticky;top:0;z-index:5;background:var(--app-header-background-color,var(--card));color:var(--app-header-text-color,inherit);border-bottom:1px solid var(--line)}
.bar{display:flex;align-items:center;gap:12px;height:56px;padding:0 16px}
.bar h1{font-size:20px;font-weight:400;margin:0;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
nav{display:flex;gap:4px;overflow-x:auto;padding:0 12px}
nav button{border:0;background:none;padding:12px;border-bottom:2px solid transparent;border-radius:0;white-space:nowrap;color:inherit}
nav button.on{border-color:var(--acc);color:var(--acc)}
main{max-width:1100px;margin:0 auto;padding:20px 16px 110px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.split{display:grid;grid-template-columns:1fr 270px;gap:20px;align-items:start}
.side{position:sticky;top:130px}
@media(max-width:820px){.split{grid-template-columns:1fr}.side{position:static;order:-1}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:16px}
.grid>.card{margin:0}
h2{font-size:17px;font-weight:500;margin:0 0 12px}h3{font-size:14px;font-weight:500;margin:18px 0 8px;color:var(--mut)}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.grow{flex:1;min-width:140px}.between{justify-content:space-between}
.mut{color:var(--mut)}.small{font-size:12px}
label.f{display:flex;flex-direction:column;gap:4px;margin:8px 0;color:var(--mut);font-size:13px}
input,select,button{font:inherit;color:var(--primary-text-color,#212121)}
input:not([type=checkbox]):not([type=color]),select{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;width:100%;min-width:0}
input:focus,select:focus{outline:2px solid var(--acc);outline-offset:-1px}
input[type=color]{width:48px;height:34px;border:1px solid var(--line);border-radius:8px;background:none;padding:2px}
button{cursor:pointer;border:1px solid var(--line);background:transparent;border-radius:8px;padding:8px 12px}
button:hover{border-color:var(--acc)}button:disabled{opacity:.45;cursor:default}
button.pri{background:var(--acc);border-color:var(--acc);color:var(--text-primary-color,#fff)}
button.danger{color:var(--err)}button.link{border:0;color:var(--acc);padding:6px 4px}
.sw{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:7px 0;cursor:pointer}
.sw input{appearance:none;flex:none;width:38px;height:22px;border-radius:11px;background:var(--line);position:relative;margin:0;cursor:pointer;transition:.15s}
.sw input::after{content:'';position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:50%;background:#fff;transition:.15s;box-shadow:0 1px 2px #0004}
.sw input:checked{background:var(--acc)}.sw input:checked::after{left:19px}
.chip{display:inline-flex;align-items:center;gap:5px;border-radius:12px;padding:3px 10px;font-size:12px;background:rgba(127,127,127,.14);white-space:nowrap}
.chip.ok{background:rgba(67,160,71,.18);color:var(--ok)}.chip.err{background:rgba(219,68,55,.15);color:var(--err)}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
.chips button{padding:5px 11px;border-radius:16px}.chips button.on{background:var(--acc);border-color:var(--acc);color:#fff}
.av{width:42px;height:42px;border-radius:50%;background:var(--acc);color:#fff;display:grid;place-items:center;font-size:18px;flex:none}
.user{cursor:pointer}.user:hover{border-color:var(--acc)}.user.empty{border-style:dashed;display:grid;place-items:center;min-height:130px;color:var(--mut)}
.note{border-left:4px solid var(--warning-color,#ffa600);padding:10px 14px;background:rgba(255,166,0,.1);border-radius:6px;margin-bottom:16px}
.list>div{display:flex;gap:8px;align-items:center;margin:6px 0 10px;flex-wrap:wrap}.list select.op{flex:1;width:auto}
.log div{display:flex;gap:12px;padding:9px 0;border-bottom:1px solid var(--line);align-items:center;flex-wrap:wrap}.log div:last-child{border:0}
.dot{width:9px;height:9px;border-radius:50%;background:var(--acc)}.dot.granted,.dot.login{background:var(--ok)}.dot.denied{background:var(--err)}
.savebar{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);display:flex;gap:10px;align-items:center;background:var(--card);border:1px solid var(--acc);border-radius:12px;padding:10px 14px;box-shadow:0 6px 24px #0003;z-index:9;white-space:nowrap}
.toast{position:fixed;bottom:80px;left:50%;transform:translateX(-50%);background:#323232;color:#fff;padding:12px 18px;border-radius:8px;z-index:10;max-width:90vw}.toast.err{background:var(--err)}
progress{width:120px;accent-color:var(--acc)}
details summary{cursor:pointer;font-weight:500;font-size:16px}
.txt{display:grid;grid-template-columns:minmax(140px,1fr) 2fr 34px;gap:10px;align-items:center;margin-top:10px}
.txt input.mod{border-color:var(--acc)}
@media(max-width:600px){.txt{grid-template-columns:1fr 34px}.txt span{grid-column:1/-1}}
.trk{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px;align-items:center;margin:10px 0}
.trk>span:first-child{grid-column:1/-1;color:var(--mut);font-size:13px}
.trk.lib{grid-template-columns:38px minmax(0,1fr) auto;margin:6px 0}.trk.lib>span:first-child{grid-column:auto}
.libg{border-top:1px solid var(--line)}.libg summary{padding:11px 0;font-size:14px}.libg summary span{font-weight:400;margin-left:6px}.libg>div:last-child{margin-bottom:12px}.libg:last-of-type{border-bottom:1px solid var(--line)}
.trk .row{flex-wrap:nowrap;gap:6px}.trk button{white-space:nowrap;padding:8px 10px}
.pv{display:block;width:240px;height:auto;aspect-ratio:auto 240/360;margin:6px auto 16px;border-radius:8px;background:#101928;box-shadow:0 0 0 6px #222}
.pair{margin-top:14px;font-weight:500}.pair+.txt{margin-top:6px}
.grow,.log span{overflow-wrap:anywhere}.chips button{max-width:100%;overflow-wrap:anywhere}
.tag{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:10px 8px;border-bottom:1px solid var(--line);border-radius:8px}
.tag:last-child{border-bottom:0}.tag.hit{background:rgba(67,160,71,.15);box-shadow:inset 0 0 0 2px var(--ok)}
.tag .meta{grid-column:1/-1}
.found{font-size:18px;margin:14px 0 4px;overflow-wrap:anywhere}.found.ok{color:var(--ok)}.found.err{color:var(--err)}
.warn{color:var(--err)}
main a{color:var(--acc)}
.hs{max-width:480px}.hsform{max-width:420px}.hsform .row{margin-top:12px}
.chip i{width:8px;height:8px;border-radius:50%;background:currentColor}
@media(max-width:600px){.bar{gap:8px;padding:8px 10px;height:auto;min-height:56px;flex-wrap:wrap}.bar h1{min-width:120px}}
.vol{grid-column:1/-1;display:flex;gap:10px;align-items:center;font-size:13px;color:var(--mut);min-height:32px}
.vol input[type=range]{flex:1;min-width:60px;padding:0!important;border:0!important;background:none!important;accent-color:var(--acc)}
.vol output{width:92px;text-align:right;white-space:nowrap}.vol.own output{color:var(--primary-text-color,#212121)}
.vol button{padding:4px!important;width:30px}.vol button[hidden]{display:block;visibility:hidden}
.trk.fn{padding-bottom:8px;border-bottom:1px solid var(--line)}
.pv{cursor:pointer;touch-action:manipulation;user-select:none}
.pvbar{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin-top:10px}.pvbar button{padding:6px 10px;font-size:13px}
.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin:4px 0 12px}
.bps{columns:2 260px;margin:0;padding-left:20px;line-height:1.8}
.tag .acts{display:flex;gap:6px}
[data-tags]{container-type:inline-size}
.reply{border-top:1px solid var(--line);padding:6px 0 10px}.reply:first-of-type{border:0}
.sw input:disabled{opacity:.45;cursor:default}
@container(max-width:420px){.tag{grid-template-columns:1fr}.tag .acts{order:3;margin-top:4px}}
`;

class TuerpanelPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div id="app"><main>Lade …</main></div><div id="toast"></div>`;
    this.app = this.shadowRoot.getElementById('app');
    this.tab = 'home'; this.edit = -1; this.filter = ''; this.open = new Set(['Startseite', 'snd:base', 'snd:own']); this.sndq = ''; this.focusText = null; this.scene = 'home';
    this.canvas = Object.assign(document.createElement('canvas'), { width: 320, height: 480, className: 'pv' });
    this.canvas.setAttribute('aria-label', 'Vorschau des Displays');
    this.canvas.addEventListener('click', (e) => {
      if (!this.pv) return;
      const r = this.canvas.getBoundingClientRect();
      this.pvDo(() => this.pv.pv_touch(Math.floor((e.clientX - r.left) * 240 / r.width), Math.floor((e.clientY - r.top) * this.pv.pv_units() / r.height)));
    });
    this.lf = { q: '', type: '', who: '', range: '' }; this.verdict = ''; this.pvAudio = false;
    this.msg = { title: '', message: '', seconds: 30, style: 'info', sound: false };
    this.app.addEventListener('click', (e) => this.onClick(e));
    this.app.addEventListener('input', (e) => this.onInput(e));
    this.app.addEventListener('change', (e) => this.onChange(e));
    this.app.addEventListener('submit', (e) => { e.preventDefault(); this.hsSave(); });
    this.app.addEventListener('focusout', () => setTimeout(() => { if (this.stale && !this.shadowRoot.activeElement?.dataset?.tag) this.keepRender(); }, 300));
    this.app.addEventListener('focusin', (e) => { if (e.target.dataset.text) { this.focusText = e.target.dataset.text; this.preview(); } });
  }
  set hass(h) {
    this._hass = h;
    if (!this.started) { this.started = true; this.init(); }
  }
  set narrow(n) { this._narrow = n; const m = this.app.querySelector('[data-a=menu]'); if (m) m.hidden = !n; }
  connectedCallback() { if (this.id && !this.unsub) this.subscribe(); this.runPreview(); }
  disconnectedCallback() { this.drop(); clearInterval(this.pvTimer); }
  drop() { if (this.unsub) { this.unsub.then((u) => u()).catch(() => {}); this.unsub = null; } }
  ws(type, data = {}) { return this._hass.callWS({ type: 'tuerpanel/' + type, ...data }); }

  async init() {
    try {
      await setLanguage(this._hass.locale?.language || this._hass.language).catch(() => {});
      translate(this.app); this.canvas.setAttribute('aria-label', tr('Vorschau des Displays'));
      this.list = await this.ws('list');
      if (!this.list.length) { put(this.app, '<main>Es ist kein Türpanel eingerichtet.</main>'); return; }
      await this.load(this.list[0].entry_id);
    } catch (e) { put(this.app, `<main>Fehler: ${esc(e.message)}</main>`); }
  }
  async load(id) {
    this.drop(); this.id = id; this.hs = { a: '', b: '', show: false, edit: false, err: '', busy: false };
    this.d = await this.ws('get', { entry_id: id });
    this.cfg = clone(this.d.config); this.live = this.d.live; this.rev = this.live.rev; this.edit = -1; this.lf = { q: '', type: '', who: '', range: '' };
    if (EN) {
      const c = this.d.catalog;
      for (const x of [...c.settings, ...c.texts]) {
        EN.set(x.group, x.en.group);
        if (x.group !== 'intern') for (const k of ['label', 'hint', 'options']) if (x.en[k]) x[k] = x.en[k];
      }
      Object.assign(c, c.en);
    }
    this.S = Object.fromEntries(this.d.catalog.settings.map((s) => [s.key, s]));
    this.T = Object.fromEntries(this.d.catalog.texts.map((s) => [s.key, s]));
    if (this.wifi) for (const t of this.d.catalog.texts) if (t.wifi) { t.default = t.wifi; t.en.default = t.en.wifi; }
    if (!this.scenes().some(([k]) => k === this.scene)) this.scene = 'home';
    this.subscribe(); this.render();
  }
  subscribe() {
    this.unsub = this._hass.connection.subscribeMessage((live) => {
      this.live = live;
      if (live.rev !== this.rev && !this.saving) this.pull();
      if (this.hsKey !== undefined && this.hsKey !== this.hsSig()) { this.keepRender(); return; }
      if (this.tagKey !== undefined && this.tagKey !== this.tagSig() && this.app.querySelector('[data-tags]')) {
        const act = this.shadowRoot.activeElement;
        if (act?.dataset?.tag) this.stale = true; else { this.keepRender(); return; }
      }
      this.app.querySelectorAll('[data-live]').forEach((el) => put(el, this['live_' + el.dataset.live](el.dataset.i)));
      this.gate();
      if (this.pvFor && this.pvFor !== this.pvFile) this.preview();
      const hit = this.identOn() ? this.live.ident.tag : 0;
      this.app.querySelectorAll('.tag').forEach((el) => el.classList.toggle('hit', +el.dataset.id === hit));
    }, { type: 'tuerpanel/subscribe', entry_id: this.id });
    this.unsub.catch(() => {});
  }
  gate() {
    this.app.querySelectorAll(NEEDS_LINK).forEach((el) => {
      if (!this.live.online && !el.disabled) { el.disabled = true; el.dataset.gated = '1'; }
      else if (this.live.online && el.dataset.gated) { el.disabled = false; delete el.dataset.gated; }
    });
  }
  L(name, i = '') { return `<div data-live="${name}" data-i="${i}">${this['live_' + name](i)}</div>`; }
  get dirty() { return JSON.stringify(this.cfg) !== JSON.stringify(this.d.config); }
  toast(msg, err) {
    const t = this.shadowRoot.getElementById('toast');
    t.innerHTML = `<div class="toast ${err ? 'err' : ''}" role="status">${esc(tr(msg))}</div>`;
    clearTimeout(this.tt); this.tt = setTimeout(() => (t.innerHTML = ''), err ? 6000 : 3500);
  }
  async cmd(command, slot = 0, msg) {
    try { await this.ws('command', { entry_id: this.id, command, slot }); if (msg) this.toast(msg); return true; }
    catch (e) { this.toast(e.message, true); return false; }
  }
  // Übernimmt Änderungen, die außerhalb dieser Seite gespeichert wurden, etwa durch Automationen.
  async pull() {
    if (this.pulling) { this.again = true; return; }
    this.pulling = true;
    try {
      const id = this.id, r = await this.ws('config', { entry_id: id });
      if (id === this.id && !this.saving && r.rev !== this.rev) {
        this.cfg = merge(this.d.config, this.cfg, r.config);
        this.d.config = r.config; this.rev = r.rev;
        const act = this.shadowRoot.activeElement;
        if (act?.matches?.('input,select')) { this.stale = true; this.savebar(); } else this.keepRender();
      }
    } catch { /* Beim nächsten Ereignis erneut versuchen. */ }
    this.pulling = false;
    if (this.again) { this.again = false; if (this.live.rev !== this.rev) this.pull(); }
  }
  async save() {
    this.saving = true;
    try {
      const r = await this.ws('save', { entry_id: this.id, config: this.cfg, base: this.d.config });
      this.saving = false; this.d.config = r.config; this.rev = r.rev;
      if (this.live.rev !== r.rev) this.pull();
      this.cfg = clone(this.d.config); this.render(); this.toast(this.live.online ? 'Gespeichert. Die Änderungen werden an das Gerät übertragen.' : 'Gespeichert. Die Änderungen werden übertragen, sobald das Gerät wieder verbunden ist.');
      return true;
    } catch (e) { this.saving = false; this.toast(e.message, true); if (this.live.rev !== this.rev) this.pull(); return false; }
  }

  // ---------- Hilfen ----------
  get(path) { return path.split('.').reduce((o, k) => o[k], this.cfg); }
  set(path, v) { const ks = path.split('.'); const last = ks.pop(); ks.reduce((o, k) => o[k], this.cfg)[last] = v; }
  name(id) { const s = this._hass.states[id]; return s ? (s.attributes.friendly_name || id) : id; }
  setting(k) { return this.cfg.settings[k] ?? this.S[k].default; }
  setSetting(k, v) { if (v === this.S[k].default) delete this.cfg.settings[k]; else this.cfg.settings[k] = v; }
  def(k) { return this.setting('lang') ? this.T[k].en.default : this.T[k].default; }
  text(k) { return this.cfg.texts[k] ?? this.def(k); }
  get ext() { return !!this.live.firmware.ext; }
  get wifi() { return !!this.live.firmware.wifi; }
  scenes() {
    if (!this.wifi) return SCENES.filter(([k]) => !['update', 'pairing', 'nonet'].includes(k));
    return SCENES.map((s) => s[0] === 'setup2' ? [...s.slice(0, 3), 'Ersteinrichtung: WLAN verbunden'] : s);
  }
  // Funktionen ab 0.9.0 bleiben sichtbar, solange die Firmware noch unbekannt ist.
  get old() { return !!this.live.firmware.installed && !this.ext; }
  lacks(k) { return (this.live.firmware.missing || []).includes(k); }
  nfcRow() { return this.lacks('nfc_hint') ? '' : `<div class="row">${this.textField('NFC-Hinweis', 'nfc_hint')}<div class="grow">${this.settingRow(this.S.nfc_anim)}</div></div>`; }
  needs() { return this.old ? `<p class="mut small">Benötigt die Firmware ${esc(this.live.firmware.ext_since)} auf dem Gerät.</p>` : ''; }
  replies(cfg = this.d.config) {
    return cfg.bell.replies.map((r, k) => r.on ? [k + 1, cfg.texts['reply' + (k + 1)] ?? (cfg.settings.lang ? this.T['reply' + (k + 1)].en.default : this.T['reply' + (k + 1)].default)] : null).filter(Boolean);
  }
  userName(u) {
    if (u.kind === 'user') return this.d.accounts.find((a) => a.id === u.ref)?.name || 'Unbekanntes Konto';
    if (u.kind === 'person') return this.name(u.ref);
    return u.name;
  }
  shown(u) { return u.name || (this.userName(u) || '').split(/\s+/)[0]; }
  entities(domains) {
    return Object.keys(this._hass.states).filter((id) => domains.includes(id.split('.')[0]) && !this.d.ports.includes(id) && this._hass.entities?.[id]?.platform !== 'tuerpanel')
      .sort((a, b) => this.name(a).localeCompare(this.name(b)));
  }
  picker(attrs, value, domains, empty = 'Keine Auswahl') {
    const ids = this.entities(domains);
    if (value && !ids.includes(value)) ids.unshift(value);
    const groups = {};
    ids.forEach((id) => (groups[id.split('.')[0]] ||= []).push(id));
    return `<select ${attrs}><option value="">${esc(empty)}</option>${Object.keys(groups).sort().map((g) =>
      `<optgroup label="${esc(g)}">${groups[g].map((id) => `<option translate="no" value="${esc(id)}" ${id === value ? 'selected' : ''}>${esc(this.name(id))} (${esc(id)})</option>`).join('')}</optgroup>`).join('')}</select>`;
  }
  field(label, path, type = 'text', extra = '') {
    return `<label class="f grow">${esc(label)}<input type="${type}" data-p="${path}" value="${esc(this.get(path))}" ${type === 'text' ? `maxlength="${this.d.catalog.max_text}"` : ''} ${extra}></label>`;
  }
  sw(label, path, hint = '') {
    return `<label class="sw"><span>${esc(label)}${hint ? `<br><span class="mut small">${esc(hint)}</span>` : ''}</span><input type="checkbox" data-p="${path}" ${this.get(path) ? 'checked' : ''}></label>`;
  }
  chips(path, opts) {
    const cur = this.get(path);
    return `<div class="chips">${opts.map(([v, l]) => `<button class="${cur.includes(v) ? 'on' : ''}" data-a="chip" data-p="${path}" data-v="${v}">${esc(l)}</button>`).join('')}</div>`;
  }
  actions(path) {
    const doms = [...new Set([...this.d.domains.toggle, ...this.d.domains.trigger])];
    return `<div class="list">${this.get(path).map((a, i) => `<div>${this.picker(`data-p="${path}.${i}.entity"`, a.entity, doms)}
      <select class="op" data-p="${path}.${i}.op">${Object.entries(OPS).map(([k, l]) => `<option value="${k}" ${k === a.op ? 'selected' : ''}>${l}</option>`).join('')}</select>
      <button data-a="del" data-p="${path}" data-v="${i}" aria-label="Entfernen">✕</button></div>`).join('')}
      <div>${this.picker(`data-add="${path}" data-kind="action"`, '', doms, 'Aktion hinzufügen …')}</div></div>`;
  }
  notifies(path, domains = this.d.domains.notify, add = 'Empfänger hinzufügen …') {
    return `<div class="list">${this.get(path).map((e, i) => `<div><span class="grow" translate="no">${esc(this.name(e))}</span><button data-a="del" data-p="${path}" data-v="${i}" aria-label="Entfernen">✕</button></div>`).join('')}
      <div>${this.picker(`data-add="${path}"`, '', domains, add)}</div></div>`;
  }
  chanName(i) { const c = this.cfg.channels[i]; return c.label || (c.target ? this.name(c.target) : `${this.setting('lang') ? 'Channel' : 'Kanal'} ${i + 1}`); }

  // ---------- Live-Bereiche ----------
  linkChip() {
    const [cls, label] = LINK[this.live.link.state] || LINK.offline;
    return `<span class="chip ${cls}" role="status"><i></i>${label}</span>`;
  }
  live_link() { return this.linkChip(); }
  live_offline() {
    const k = this.live.link;
    if (k.state !== 'offline' || this.updating) return '';
    const when = (s) => new Date(s).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' });
    return `<div class="note"><div class="row between"><span class="grow"><b>Das Gerät ist seit ${when(k.since)} nicht verbunden.</b>${k.seen ? ` Letzte Nachricht: ${when(k.seen)}.` : ''}<br>
      <span class="small">Bis dahin werden keine Befehle gesendet. Gespeicherte Einstellungen werden automatisch übertragen, sobald sich das Gerät wieder meldet.</span></span>
      <button data-c="sync">Erneut verbinden</button></div></div>`;
  }
  live_sync() {
    const s = this.live.sync;
    if (s.state === 'offline') return '';
    const cls = s.state === 'done' ? 'ok' : s.state === 'error' ? 'err' : '';
    return `<span class="row"><span class="chip ${cls}" title="${esc(s.error)}">${SYNC[s.state] || esc(s.state)}${s.total ? ` ${s.done}/${s.total}` : ''}</span>${s.total ? `<progress max="${s.total}" value="${s.done}"></progress>` : ''}</span>`;
  }
  live_home() {
    const l = this.live, st = l.online ? l.status : null;
    const flag = (ok, a, b) => `<span class="chip ${ok ? 'ok' : 'err'}">${ok ? a : b}</span>`;
    const fw = l.firmware, off = l.version === fw.protocol ? '' : 'disabled';
    return `${this.blockedNote(fw.update)}${this.updating || fw.update?.available || fw.update?.error ? `<div class="note"><div class="row between"><span class="grow">${this.updating ? this.updateState() : fw.update.error ? esc(fw.update.error) : `<b>Firmware ${esc(fw.update.available)} ist verfügbar.</b>`}</span>${this.updating ? '' : this.updateButton()}</div></div>` : ''}
    ${l.version && l.version !== fw.protocol ? `<div class="note">Die Firmware auf dem Gerät passt nicht zu dieser Integration. Bitte installiere die Firmware ${esc(fw.integration)}.</div>` : ''}
    ${st && st.calibrated && !st.rfid.some(Boolean) && !st.pin.some(Boolean) ? '<div class="note">Es ist noch kein Zugang eingerichtet. Lege unter „Benutzer“ eine Person an und hinterlege einen Schlüssel oder eine PIN.</div>' : ''}
    ${fw.hotspot?.state === 'missing' ? '<div class="note">Das Hotspot-Passwort fehlt noch. Du kannst es festlegen, sobald das Gerät verbunden ist.</div>' : ''}
    ${l.sync.error ? `<div class="note">${esc(l.sync.error)}</div>` : ''}
    <div class="grid"><div class="card"><h2>Gerät</h2><div class="chips">${this.linkChip()}
      ${fw.board ? `<span class="chip">${esc(fw.board)}</span>` : ''}${fw.installed ? `<span class="chip">Firmware ${esc(fw.installed)}</span>` : l.version ? `<span class="chip">Protokollversion ${l.version}</span>` : ''}${st ? this.motionChip() : ''}
      ${st ? flag(st.calibrated, 'Touchscreen kalibriert', 'Touchscreen nicht kalibriert') + flag(st.reader, 'RFID-Lesegerät bereit', 'RFID-Lesegerät gestört') + (st.locked ? flag(false, '', 'PIN-Eingabe gesperrt') : '') : ''}</div>
      <div class="row" style="margin-top:14px">${l.online ? '<button data-c="sync" data-m="Die Einstellungen werden abgeglichen.">Einstellungen abgleichen</button>' : ''}<button data-c="wake" ${off}>Display aufwecken</button><button data-c="status" ${off}>Status aktualisieren</button><button data-a="calibrate" ${off}>Touchscreen kalibrieren</button>${st?.locked ? '<button data-c="unblock" data-m="Die PIN-Sperre wurde aufgehoben.">PIN-Sperre aufheben</button>' : ''}</div></div>
    <div class="card"><h2>Klingel</h2><p>${!l.online ? '<span class="mut">Ohne Verbindung nicht verfügbar.</span>' : l.ringing ? '<span class="chip ok">Es klingelt gerade</span>' : '<span class="mut">Im Moment klingelt niemand.</span>'}</p>
      <div class="row"><button class="pri" data-c="coming" ${l.ringing ? '' : 'disabled'}>Zusagen</button><button data-c="decline" ${l.ringing ? '' : 'disabled'}>Absagen</button>${this.ext ? this.replies().map(([k, l2]) => `<button data-c="reply${k}" ${l.ringing ? '' : 'disabled'} translate="no">${esc(l2)}</button>`).join('') : ''}</div>
      <div style="margin-top:10px">${this.muteRow('mute_bell', 'Klingel am Gerät stumm')}</div></div></div>`;
  }
  muteRow(k, label) {
    const on = this.live.muted[k];
    return `<label class="sw"><span>${label}</span><input type="checkbox" data-c="${k}" data-v="${on ? 0 : 1}" ${on ? 'checked' : ''}></label>`;
  }
  live_mute() { return this.muteRow('mute_bell', 'Klingel stumm') + this.muteRow('mute_all', 'Alle Töne stumm'); }
  logRows(n, list = this.live.log) {
    const rows = list.slice(0, n);
    if (!rows.length) return `<p class="mut">${this.live.log.length ? 'Keine passenden Ereignisse.' : 'Bisher gibt es keine Ereignisse.'}</p>`;
    return `<div class="log">${rows.map((e) => `<div><span class="dot ${esc(e.type)}"></span><b>${KIND[e.type] || esc(e.type)}</b><span class="grow" translate="no">${esc(e.name || '')} <span class="mut">${esc(this.detail(e))}</span></span><span class="mut small">${new Date(e.time).toLocaleString(LOCALE)}</span></div>`).join('')}</div>`;
  }
  how(e) { return e.two_factor ? 'RFID + PIN' : METHOD[e.method]; }
  detail(e) { return [e.two_factor ? `${e.tag} + PIN` : e.tag || METHOD[e.method], e.reason_text].filter(Boolean).join(' · '); }
  motionChip() {
    const m = this.live.motion;
    if (!(this.d.config.settings.motion_on ?? this.S.motion_on.default)) return '<span class="chip">Bewegungsmelder aus</span>';
    if (m.on === null) return '<span class="chip">Zustand unbekannt</span>';
    return m.on ? '<span class="chip ok">Bewegung erkannt</span>' : '<span class="chip">Keine Bewegung</span>';
  }
  live_motion() {
    const m = this.live.motion;
    return `<span class="row" aria-live="polite">${this.motionChip()}${m.at ? `<span class="mut small">Zuletzt erkannt: ${new Date(m.at).toLocaleString(LOCALE)}</span>` : ''}</span>`;
  }
  get updating() { return ['sending', 'rebooting'].includes(this.live.firmware.update?.state); }
  updateButton() {
    const u = this.live.firmware.update;
    return u?.available ? `<button class="pri" data-a="update" ${u.ready ? '' : 'disabled'}>Update installieren</button>` : '';
  }
  updateState() {
    const u = this.live.firmware.update;
    if (u.state === 'rebooting') return '<span role="status">Das Gerät startet neu …</span>';
    return `<span class="row" role="status"><span>Update wird übertragen … ${u.progress} %</span><progress max="100" value="${u.progress}"></progress></span>`;
  }
  blockedNote(u) { return u?.blocked ? `<div class="note">Firmware ${esc(u.blocked)} benötigt eine neuere Version der Integration. Bitte aktualisiere zuerst die Türpanel-Integration.</div>` : ''; }
  searchState(u) {
    const s = u.search || {};
    if (s.state === 'searching') return '<p class="mut small" role="status">Suche nach Updates …</p>';
    if (s.state === 'error') return '<p class="mut small">GitHub war bei der letzten Suche nach Updates nicht erreichbar. Die Suche wird automatisch wiederholt.</p>';
    if (s.at) return `<p class="mut small">Zuletzt nach Updates gesucht: ${new Date(s.at).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' })}</p>`;
    return '';
  }
  updateBox() {
    const f = this.live.firmware, u = f.update;
    if (!u) return '';
    if (this.updating) return `<div style="margin-top:14px">${this.updateState()}<p class="mut small">Während des Updates ist das Gerät nicht bedienbar. Lass es eingeschaltet.</p></div>`;
    return `${u.error ? `<p class="warn small">${esc(u.error)}</p>` : u.state === 'done' ? `<p class="small">Das Update auf Version ${esc(u.target)} wurde installiert.</p>` : ''}
      ${u.available ? `<p><span>Firmware ${esc(u.available)} ist verfügbar.</span>${u.notes ? ` <a href="${esc(u.notes)}" target="_blank" rel="noopener noreferrer">Neuerungen ansehen</a>` : ''}</p>` : f.installed && u.state !== 'done' && !u.blocked ? '<p class="mut small">Die Firmware ist auf dem neuesten Stand.</p>' : ''}
      ${this.blockedNote(u)}${this.searchState(u)}
      <div class="row" style="margin-top:12px">${this.updateButton()}<button data-c="check_updates" data-m="Die Suche nach Updates ist abgeschlossen." ${u.search?.state === 'searching' ? 'disabled' : ''}>Nach Updates suchen</button><button data-a="fwfile" ${u.ready ? '' : 'disabled'}>Update-Datei hochladen</button></div>`;
  }
  // ---------- Hotspot-Passwort ----------
  get hsState() { return this.live.firmware.hotspot; }
  // Ohne Passwort bleibt die Verwaltung gesperrt, solange es sich festlegen lässt.
  get hsGate() { const h = this.hsState; return !!h && h.state === 'missing' && h.ready; }
  hsSig() { const h = this.hsState; return h ? `${h.state}${h.ready}` : ''; }
  hsForm(cancel) {
    const h = this.hs, f = (k, l) => `<label class="f">${l}<input type="${h.show ? 'text' : 'password'}" data-hs="${k}" value="${esc(h[k])}" maxlength="63" autocomplete="new-password" autocapitalize="off" spellcheck="false"></label>`;
    return `<form class="hsform" id="hsform">${f('a', 'Neues Passwort')}<div class="mut small">8 bis 63 Zeichen, ohne Umlaute.</div>${f('b', 'Passwort wiederholen')}
      <label class="sw"><span>Passwort anzeigen</span><input type="checkbox" data-hs="show" ${h.show ? 'checked' : ''}></label>
      <p class="warn small" id="hserr" role="alert" ${h.err ? '' : 'hidden'}>${esc(h.err)}</p>
      <div class="row"><button class="pri" type="submit" ${h.busy || !this.hsState.ready ? 'disabled' : ''}>${h.busy ? 'Wird übertragen …' : 'Passwort speichern'}</button>${cancel ? '<button type="button" data-a="hsedit">Abbrechen</button>' : ''}</div></form>`;
  }
  hsCard() {
    const s = this.hsState; if (!s) return '';
    const intro = '<p class="mut">Fällt dein WLAN aus, öffnet das Türpanel ein eigenes WLAN, über das du die Verbindung neu einrichten kannst. Dieses Passwort schützt den Zugang und wird nicht auf dem Display angezeigt.</p>';
    let body;
    if (s.state === 'unsupported') body = `<p class="mut small">Benötigt die Firmware ${esc(s.since)} auf dem Gerät.</p>`;
    else if (s.state === 'pending') body = `<div class="chips"><span class="chip">Wird übertragen</span></div><p class="mut small">Das Passwort wird gespeichert, sobald das Gerät verbunden ist und die Firmware ${esc(s.since)} oder neuer hat.</p>`;
    else if (s.state === 'set') body = `<div class="chips"><span class="chip ok">Festgelegt</span></div>${this.hs.edit ? this.hsForm(true) : `<button data-a="hsedit" ${s.ready ? '' : 'disabled'}>Passwort ändern</button>`}`;
    else body = `${s.state === 'missing' ? '<div class="chips"><span class="chip err">Fehlt</span></div>' : ''}<p class="mut small">Ohne Verbindung nicht verfügbar.</p>`;
    return `<div class="card"><h2>Hotspot-Passwort</h2>${intro}${body}${s.state === 'unsupported' ? '' : '<p class="mut small">Vergessen? Halte bei fehlendem WLAN die BOOT-Taste am Gerät 10 Sekunden gedrückt. Das Display zeigt dann für 10 Minuten ein einmaliges Passwort.</p>'}</div>`;
  }
  async hsSave() {
    const h = this.hs, a = h.a; if (h.busy) return;
    h.err = a.length < 8 || a.length > 63 ? 'Das Passwort muss 8 bis 63 Zeichen lang sein.' : /[^ -~]/.test(a) ? 'Bitte verwende nur Buchstaben ohne Umlaute, Ziffern und übliche Sonderzeichen.' : a !== a.trim() ? 'Das Passwort darf nicht mit einem Leerzeichen beginnen oder enden.' : a !== h.b ? 'Die beiden Passwörter stimmen nicht überein.' : '';
    if (h.err) { const e = this.app.querySelector('#hserr'); e.textContent = tr(h.err); e.hidden = false; return; }
    h.busy = true; this.keepRender();
    try {
      await this.ws('set_hotspot', { entry_id: this.id, password: a });
      Object.assign(h, { a: '', b: '', show: false, edit: false });
      if (this.hsState) this.hsState.state = 'set';
      this.toast('Das Hotspot-Passwort wurde auf dem Gerät gespeichert.');
    } catch (e) { h.err = e.message; }
    h.busy = false; this.keepRender();
  }
  live_fw() {
    const f = this.live.firmware;
    const bad = this.live.version && this.live.version !== f.protocol;
    return `<div class="chips">${f.board ? `<span class="chip">${esc(f.board)}</span>` : ''}<span class="chip">${f.wifi ? 'WLAN' : 'Zigbee'}</span>${f.installed ? `<span class="chip">Display ${f.display === 28 ? (EN ? '2.8' : '2,8') : (EN ? '4.0' : '4,0')} Zoll</span>` : ''}<span class="chip ${bad ? 'err' : f.installed ? 'ok' : ''}">Auf dem Gerät: ${f.installed ? esc(f.installed) : bad ? 'ältere Version' : 'unbekannt'}</span><span class="chip">Integration: ${esc(f.integration)}</span></div>
      ${bad ? `<p class="warn small">Die Firmware auf dem Gerät passt nicht zur Integration. Bitte installiere die Version ${esc(f.integration)}.</p>` : this.old ? `<p class="mut small">Einige neue Funktionen benötigen die Firmware ${esc(f.ext_since)}.</p>` : ''}${this.updateBox()}`;
  }
  live_recent() { return this.logRows(6); }
  filtered() {
    const { q, type, who, range } = this.lf, s = q.trim().toLowerCase();
    let from = 0;
    if (range !== '') { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - Math.max(0, +range - 1)); from = d.getTime(); }
    return this.live.log.filter((e) => (!type || e.type === type) && (!who || e.name === who) && (!from || new Date(e.time) >= from)
      && (!s || [tr(KIND[e.type]), e.name, this.how(e), this.detail(e)].filter(Boolean).join(' ').toLowerCase().includes(s)));
  }
  live_log() {
    const rows = this.filtered(), all = this.live.log.length;
    return `${rows.length !== all ? `<p class="mut small">${rows.length} von ${all} Ereignissen</p>` : ''}${this.logRows(rows.length, rows)}`;
  }
  logWho() { return [...new Set(this.live.log.map((e) => e.name).filter(Boolean))].sort((a, b) => a.localeCompare(b)); }
  exportLog() {
    const rows = this.filtered();
    if (!rows.length) return this.toast('Es gibt keine Ereignisse zum Exportieren.', true);
    // Führende Sonderzeichen entschärfen, damit Tabellenprogramme sie nicht als Formel lesen.
    const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return `"${s.replace(/"/g, '""')}"`; };
    const lines = [['Zeit', 'Ereignis', 'Benutzer', 'Platz', 'Anmeldung', 'Schlüssel', 'Grund'].map((h) => (EN && h === 'Benutzer' ? 'User' : EN && h === 'Schlüssel' ? 'Key' : tr(h))),
      ...rows.map((e) => [new Date(e.time).toLocaleString(LOCALE), tr(KIND[e.type]) || e.type, e.name, e.slot, this.how(e), e.tag, e.reason_text])];
    this.download('\ufeff' + lines.map((l) => l.map(cell).join(EN ? ',' : ';')).join('\r\n'), 'text/csv;charset=utf-8', `tuerpanel-${EN ? 'log' : 'protokoll'}-${new Date().toLocaleDateString('sv')}.csv`);
  }
  download(data, type, name) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([data], { type }));
    link.download = name; link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  tagsOf(i) { return this.live.tags.filter((t) => t.owner === +i + 1); }
  tagName(t) { return t.name || `Schlüssel ${t.id}`; }
  owner(slot) { const u = this.d.config.users[slot - 1]; return u?.kind ? this.userName(u) : tr(`Platz ${slot} (kein Benutzer)`); }
  identOn() { return this.live.ident.active; }
  tagSig() { return this.live.tags.map((t) => t.id + ':' + t.owner).join(); }
  live_cred(i) {
    const st = this.live.status, n = this.tagsOf(i).length;
    const p = { missing: 'Konto oder Person nicht gefunden', inactive: 'Konto deaktiviert' }[this.live.problems[i]];
    return `<span class="chips">${st ? `<span class="chip ${n ? 'ok' : ''}">${n} Schlüssel</span><span class="chip ${st.pin[i] ? 'ok' : ''}">PIN ${st.pin[i] ? '✓' : '–'}</span>` : ''}${this.cfg.users[i].twofa ? '<span class="chip">RFID + PIN</span>' : ''}${this.limitText(i) ? `<span class="chip">${this.limitText(i)}</span>` : ''}${p ? `<span class="chip err">${p}</span>` : ''}</span>`;
  }
  limitText(i) {
    const l = this.live.limits[+i + 1]; if (!l) return '';
    return [l.uses ? `Noch ${l.uses} ${l.uses === 1 ? 'Zutritt' : 'Zutritte'}` : '', l.until ? `${l.uses ? 'bis' : 'Befristet bis'} ${new Date(l.until).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' })}` : ''].filter(Boolean).join(' ');
  }
  live_twowarn(i) {
    const u = this.cfg.users[i], st = this.live.status;
    const w = [];
    if (u.twofa && st && (!st.pin[i] || !this.tagsOf(i).length)) w.push('Ohne hinterlegten Schlüssel und PIN ist kein Zutritt möglich.');
    return w.map((t) => `<p class="warn small" style="margin:4px 0">${t}</p>`).join('');
  }
  live_limit(i) { const t = this.limitText(i); return t ? `<div class="chips"><span class="chip ok">${t}</span></div>` : ''; }
  live_credit(i) {
    const st = this.live.status, has = st?.pin[i];
    return `<div class="row between" style="padding:6px 0"><span>Persönliche PIN ${st ? `<span class="chip ${has ? 'ok' : ''}">${has ? 'hinterlegt' : 'nicht hinterlegt'}</span>` : ''}</span>
      <span class="row"><button data-a="cred" data-v="pin">Am Gerät eingeben</button>${has ? '<button class="danger" data-a="cred" data-v="delete_pin">Löschen</button>' : ''}</span></div>`;
  }
  live_tagmeta(id) {
    const t = this.live.tags.find((x) => x.id === +id); if (!t) return '';
    const when = (s) => new Date(s).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' });
    return `${t.blocked ? '<span class="chip err">Gesperrt</span> ' : ''}<span class="mut small">Nr. ${t.id} · ${t.last ? 'zuletzt benutzt ' + when(t.last) : 'noch nicht benutzt'}</span>`;
  }
  live_tagblock(id) {
    const t = this.live.tags.find((x) => x.id === +id); if (!t) return '';
    return `<button data-a="blocktag" data-v="${t.id}">${t.blocked ? 'Freigeben' : 'Sperren'}</button>`;
  }
  live_ident() {
    const d = this.live.ident, on = this.identOn();
    const t = this.live.tags.find((x) => x.id === d.tag);
    let res = '';
    if (d.tag > 0) res = `<div class="found ok">✓ ${esc(t ? this.tagName(t) : 'Schlüssel ' + d.tag)} von ${esc(this.owner(d.owner))}${t?.blocked ? ' <span class="chip err">Gesperrt</span>' : ''}</div>`;
    else if (d.tag === 0) res = '<div class="found err">✕ Dieser Schlüssel ist nicht hinterlegt.</div>';
    else if (on) res = '<div class="found">Halte jetzt einen Schlüssel an das Gerät …</div>';
    return `<div class="row between"><h2 style="margin:0">Schlüssel identifizieren</h2>${on ? '<button data-c="cancel">Prüfung beenden</button>' : '<button class="pri" data-a="identify">Prüfung starten</button>'}</div>
      <div aria-live="polite">${res}</div>
      <p class="mut small">${on ? 'Die Prüfung läuft. Du kannst mehrere Schlüssel nacheinander vorhalten. Dabei wird kein Zutritt gewährt.' : 'Starte die Prüfung und halte einen Schlüssel an das Gerät. Hier erscheint dann, welcher Schlüssel es ist und wem er gehört.'}</p>`;
  }
  tagRows(list, withOwner) {
    if (!list.length) return `<div data-tags><p class="mut">Es ist noch kein Schlüssel hinterlegt.</p></div>`;
    const hit = this.identOn() ? this.live.ident.tag : 0;
    return `<div data-tags>${list.map((t) => `<div class="tag ${hit === t.id ? 'hit' : ''}" data-id="${t.id}">
      <input data-tag="${t.id}" maxlength="40" value="${esc(t.name)}" placeholder="Schlüssel ${t.id}" aria-label="Name für Schlüssel ${t.id}">
      <span class="acts"><span data-live="tagblock" data-i="${t.id}">${this.live_tagblock(t.id)}</span><button class="danger" data-a="deltag" data-v="${t.id}">Löschen</button></span>
      <div class="meta">${withOwner ? `<b translate="no">${esc(this.owner(t.owner))}</b> · ` : ''}<span data-live="tagmeta" data-i="${t.id}">${this.live_tagmeta(t.id)}</span></div></div>`).join('')}</div>`;
  }
  keepRender() {
    const keep = ['#tagname', '#tagowner', '#pin', '#limn', '#limt', '#sndn', '#sndl'].map((s) => [s, this.app.querySelector(s)?.value]);
    this.render();
    keep.forEach(([s, v]) => { const el = this.app.querySelector(s); if (el && v) el.value = v; });
    const w = this.app.querySelector('#pinwarn'); if (w) w.hidden = this.app.querySelector('#pin').value.trim().length !== 4;
  }
  live_chan(i) { return this.cfg.channels[i].mode === 'toggle' ? `<span class="chip ${this.live.channels[i] ? 'ok' : ''}">${this.live.channels[i] ? 'Ein' : 'Aus'}</span>` : ''; }

  // ---------- Ansichten ----------
  render() {
    this.tagKey = this.tagSig(); this.hsKey = this.hsSig(); this.stale = false;
    const locked = this.hsGate;
    this.app.querySelectorAll('details:not([data-q])').forEach((d) => (d.open ? this.open.add(d.dataset.g) : this.open.delete(d.dataset.g)));
    this.app.innerHTML = `<header><div class="bar"><button data-a="menu" ${this._narrow ? '' : 'hidden'} aria-label="Menü">☰</button><h1 translate="no">${esc(this.d.title)}</h1>
      ${this.list.length > 1 ? `<select data-a="term" style="width:auto">${this.list.map((t) => `<option value="${t.entry_id}" ${t.entry_id === this.id ? 'selected' : ''}>${esc(t.title)}</option>`).join('')}</select>` : ''}${this.L('link')}${this.L('sync')}</div>
      ${locked ? '' : `<nav>${TABS.map(([k, l]) => `<button data-a="tab" data-v="${k}" class="${k === this.tab ? 'on' : ''}">${l}</button>`).join('')}</nav>`}</header>
      <main>${locked ? `<div class="card hs" style="margin:20px auto"><h2>Hotspot-Passwort festlegen</h2><p class="mut">Fällt dein WLAN aus, öffnet das Türpanel ein eigenes WLAN, über das du die Verbindung neu einrichten kannst. Dieses Passwort schützt den Zugang und wird nicht auf dem Display angezeigt.</p><p class="mut">Bis du ein Passwort festlegst, bleibt dieses WLAN ausgeschaltet.</p>${this.hsForm(false)}</div>` : this.L('offline') + this['v_' + this.tab]()}</main><div id="save"></div>`;
    translate(this.app);
    this.gate(); if (!locked) { this.savebar(); this.preview(); }
  }
  savebar() {
    put(this.app.querySelector('#save'), this.dirty ? '<div class="savebar"><span>Ungespeicherte Änderungen</span><button data-a="discard">Verwerfen</button><button class="pri" data-a="save">Speichern</button></div>' : '');
  }
  textField(label, key, ph) {
    return `<label class="f grow">${esc(label)}<input data-raw data-text="${key}" maxlength="${this.d.catalog.max_text}" value="${esc(this.text(key))}" placeholder="${esc(ph || this.def(key))}"></label>`;
  }
  msgCard() {
    const m = this.msg, max = this.d.catalog.max_text;
    return `<div class="card"><h2>Nachricht auf dem Display</h2>${this.needs() || `<div class="row"><label class="f grow">Titel<input data-raw data-msg="title" maxlength="${max}" value="${esc(m.title)}" placeholder="${esc(this.text('msg'))}"></label>
      <label class="f grow" style="flex:2">Nachricht<input data-msg="message" maxlength="${max}" value="${esc(m.message)}"></label></div>
      <div class="row"><label class="f grow">Art<select data-msg="style">${opts(STYLES, m.style)}</select></label><label class="f grow">Anzeigedauer<select data-msg="seconds">${opts(SPANS, m.seconds)}</select></label>
      <label class="sw grow"><span>Ton abspielen</span><input type="checkbox" data-msg="sound" ${m.sound ? 'checked' : ''}></label></div>
      <div class="row"><button class="pri" data-a="sendmsg" ${this.sending ? 'disabled' : ''}>${this.sending ? 'Wird übertragen …' : 'Anzeigen'}</button><button data-c="hide" data-m="Die Nachricht wurde geschlossen.">Schließen</button></div>`}</div>`;
  }
  v_home() { return `${this.L('home')}<div class="card" style="margin-top:16px"><h2>Startseite</h2><div class="row">${this.textField('Titel (z. B. Familienname)', 'brand')}${this.textField('Untertitel', 'brand_sub')}</div>${this.nfcRow()}${this.old ? '' : this.settingRow(this.S.layout)}</div>${this.msgCard()}<div class="card" style="margin-top:16px"><h2>Letzte Ereignisse</h2>${this.L('recent')}</div>`; }

  v_users() {
    if (this.edit >= 0) return this.v_user();
    const st = this.live.status;
    const used = (i) => this.cfg.users[i].kind || st?.rfid[i] || st?.pin[i];
    const free = this.cfg.users.findIndex((u, i) => !used(i));
    const count = this.cfg.users.filter((u) => u.kind).length;
    return `<p class="mut small">${count} von ${this.cfg.users.length} Benutzerplätzen belegt</p><div class="grid">${this.cfg.users.map((u, i) => !u.kind
      ? (used(i) ? `<div class="card user empty" data-a="edit" data-v="${i}">Platz ${i + 1}: Zugangsdaten ohne Benutzer</div>` : i === free ? `<div class="card user empty" data-a="edit" data-v="${i}">+ Benutzer anlegen</div>` : '')
      : `<div class="card user" data-a="edit" data-v="${i}"><div class="row"><div class="av">${esc((this.shown(u)[0] || '?').toUpperCase())}</div>
        <div class="grow"><b translate="no">${esc(this.userName(u))}</b><div class="mut small">Platz ${i + 1} · ${{ user: 'Home-Assistant-Konto', person: 'Person', guest: 'Gast' }[u.kind]}</div></div>
        <span class="chip ${u.enabled ? 'ok' : 'err'}">${u.enabled ? 'Freigegeben' : 'Gesperrt'}</span></div>${this.L('cred', i)}
        <div class="mut small">${esc([u.days.length < 7 ? u.days.map((d) => tr(DAYS[d])).join(' ') : '', u.start ? `${u.start}–${u.end}` : '', u.until ? `gültig bis ${new Date(u.until).toLocaleDateString(LOCALE)}` : '', u.actions.length ? `${u.actions.length} ${u.actions.length === 1 ? 'Aktion' : 'Aktionen'}` : ''].filter(Boolean).join(' · ') || 'Keine zeitlichen Einschränkungen')}</div></div>`).join('')}</div>`;
  }
  v_user() {
    const i = this.edit, u = this.cfg.users[i], p = `users.${i}`;
    const cur = u.kind === 'guest' ? 'guest' : u.kind ? `${u.kind}:${u.ref}` : '';
    const opt = (v, l) => `<option translate="no" value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(l)}</option>`;
    const accs = this.d.accounts.map((a) => opt('user:' + a.id, a.name + (a.admin ? ' (Admin)' : '') + (a.active ? '' : ' ' + tr('(deaktiviert)')))).join('');
    const pers = this.entities(['person']).map((id) => opt('person:' + id, this.name(id))).join('');
    const known = !cur || cur === 'guest' || this.d.accounts.some((a) => 'user:' + a.id === cur) || this._hass.states[u.ref];
    const head = `<div class="row between" style="margin-bottom:12px"><button data-a="back">← Zurück zur Benutzerliste</button>${u.kind ? '<button class="danger" data-a="rmuser">Benutzer entfernen</button>' : ''}</div>`;
    const who = `<div class="card"><h2>Platz ${i + 1}</h2><label class="f">Wer nutzt diesen Platz?<select data-a="who"><option value="" disabled ${cur ? '' : 'selected'}>Bitte auswählen …</option>
      ${known ? '' : opt(cur, tr('Nicht mehr vorhanden'))}<optgroup label="Home-Assistant-Konten">${accs}</optgroup><optgroup label="Personen">${pers}</optgroup><optgroup label="Ohne Konto">${opt('guest', tr('Gast mit eigenem Namen'))}</optgroup></select></label>`;
    const keys = (extra = '') => `<div class="card"><h2>RFID-Schlüssel</h2>${this.tagRows(this.tagsOf(i))}<div class="row" style="margin-top:10px"><input id="tagname" class="grow" style="width:auto" maxlength="40" placeholder="Name, z. B. Blauer Anhänger" aria-label="Name des neuen Schlüssels"><button data-a="cred" data-v="enroll">Schlüssel hinzufügen</button></div><p class="mut small">Ein geänderter Name wird gespeichert, sobald du das Feld verlässt.</p>${extra}</div>`;
    if (!u.kind) return head + who + `</div>${this.tagsOf(i).length ? keys() : ''}<div class="card"><h2>PIN</h2>${this.L('credit', i)}</div>`;
    return `${head}<div class="grid"><div>${who}
      <div class="row">${this.field(u.kind === 'guest' ? 'Name' : 'Anzeigename', p + '.name', 'text', `placeholder="${esc(u.kind === 'guest' ? 'z. B. Besuch' : this.userName(u).split(/\s+/)[0])}"`)}
      ${this.field('Persönliche Begrüßung', p + '.greeting', 'text', `placeholder="${esc(this.text('welcome'))}"`)}</div>
      ${this.sw('Freigegeben', p + '.enabled', 'Ist die Freigabe ausgeschaltet, wird der Zutritt verweigert.')}
      ${this.L('limit', i)}<details data-g="limit" style="margin-top:8px" ${this.open.has('limit') ? 'open' : ''}><summary style="font-size:14px">Befristet freigeben</summary>
      <div class="row"><label class="f grow">Anzahl der Zutritte (0 = unbegrenzt)<input id="limn" type="number" min="0" max="1000" value="1"></label>
      <label class="f grow">Dauer<select id="limt">${LIMITS.map(([m, l]) => `<option value="${m}">${l}</option>`).join('')}</select></label></div>
      <button data-a="limit">Jetzt freigeben</button></details></div>
      ${keys(u.twofa ? '' : this.sw('Anmeldung mit RFID-Schlüssel erlauben', p + '.rfid'))}<div class="card"><h2>PIN</h2>${this.L('credit', i)}<div class="row"><input id="pin" class="grow" style="width:auto" type="password" inputmode="numeric" maxlength="6" autocomplete="new-password" placeholder="Neue PIN (4 oder 6 Ziffern)" aria-label="Neue PIN"><button data-a="setpin">PIN speichern</button></div>
      <div class="note small" id="pinwarn" role="alert" hidden>Eine 4-stellige PIN ist deutlich leichter zu erraten als eine 6-stellige. Es gibt nur 10.000 statt 1.000.000 Möglichkeiten. Verwende nach Möglichkeit 6 Ziffern.</div>
      <p class="mut small">${this.wifi ? 'Die PIN wird nur auf dem Gerät gespeichert, und zwar als Prüfwert. Die Integration speichert sie nicht. Wenn du sie hier eingibst, wird sie verschlüsselt an das Gerät übertragen.' : 'Die PIN wird nur auf dem Gerät gespeichert, und zwar als Prüfwert. Die Integration speichert sie nicht. Wenn du sie hier eingibst, wird sie über MQTT übertragen und kann im Verlauf der Entität „Terminalantwort“ erscheinen. Sicherer ist die Eingabe direkt am Gerät.'}</p>
      ${u.twofa ? '' : this.sw('Anmeldung mit PIN erlauben', p + '.pin')}</div>
      <div class="card"><h2>Berechtigungen</h2>${this.sw('Zutritt erlauben', p + '.access')}
      ${this.needs() || this.sw('Schlüssel und PIN verlangen', p + '.twofa', 'Nach dem Schlüssel fragt das Gerät die PIN ab.') + this.L('twowarn', i)}
      <h3>Freigegebene Kanäle im Steuerungsmenü</h3>${this.chips(p + '.channels', [0, 1, 2].map((c) => [c + 1, this.chanName(c)]))}
      <p class="mut small">${this.setting('light_login') ? 'Nach der Anmeldung sieht dieser Benutzer nur die ausgewählten Kanäle.' : 'Diese Auswahl gilt erst, wenn du unter „Steuerung“ die Anmeldung für das Menü einschaltest.'}</p></div></div>
      <div><div class="card"><h2>Zugangszeiten</h2><h3>Erlaubte Wochentage</h3>${this.chips(p + '.days', DAYS.map((d, n) => [n, d]))}
      <div class="row">${this.field('Von', p + '.start', 'time')}${this.field('Bis', p + '.end', 'time')}</div>
      ${this.field('Zugang gültig bis (einschließlich)', p + '.until', 'date')}
      <label class="f">Nur erlauben, wenn diese Entität eingeschaltet ist${this.picker(`data-p="${p}.condition"`, u.condition, this.d.domains.condition)}</label>
      <p class="mut small">Wird der Zutritt deshalb verweigert, zeigt das Gerät eine passende Meldung.</p>
      <button data-a="whytexts">Meldungen für Einschränkungen bearbeiten</button></div>
      <div class="card"><h2>Wenn dieser Benutzer Zutritt erhält</h2>${this.trackRow('Begrüßungston', `data-p="${p}.track" data-n="1"`, u.track, true)}<h3>Aktionen ausführen</h3>${this.actions(p + '.actions')}<h3>Benachrichtigung senden an</h3>${this.notifies(p + '.notify')}</div></div></div>`;
  }

  v_tags() {
    const users = this.d.config.users.map((u, i) => [u, i + 1]).filter(([u]) => u.kind);
    const list = [...this.live.tags].sort((a, b) => a.owner - b.owner || a.id - b.id);
    return `<div class="card">${this.L('ident')}</div>
      <div class="card"><h2>Alle Schlüssel (${list.length} von ${this.d.catalog.tags})</h2>${this.tagRows(list, true)}
      ${list.length ? '<p class="mut small">Ein geänderter Name wird gespeichert, sobald du das Feld verlässt.</p>' : ''}</div>
      <div class="card"><h2>Schlüssel hinzufügen</h2>${users.length ? `<div class="row"><select id="tagowner" class="grow" style="width:auto" aria-label="Benutzer">${users.map(([, s]) => `<option translate="no" value="${s}">${esc(this.owner(s))}</option>`).join('')}</select>
      <input id="tagname" class="grow" style="width:auto" maxlength="40" placeholder="Name, z. B. Blauer Anhänger" aria-label="Name des neuen Schlüssels"><button data-a="cred" data-v="enroll">Schlüssel hinzufügen</button></div>` : '<p class="mut">Lege zuerst unter „Benutzer“ eine Person an.</p>'}</div>`;
  }

  v_channels() {
    return this.withPreview(`<div class="card">${this.settingRow(this.S.show_light)}${this.settingRow(this.S.light_login)}${this.settingRow(this.S.show_alloff)}
    <p class="mut small">Blendest du alle Kanäle aus, verschwindet die Licht-Taste ebenfalls.</p></div>
    <div class="grid">${this.cfg.channels.map((c, i) => { const p = `channels.${i}`; return `<div class="card"><div class="row between"><h2>Kanal ${i + 1}</h2>${this.L('chan', i)}</div>
      <label class="f">Funktion<select data-p="${p}.mode" data-r="1"><option value="toggle">Ein- und ausschalten</option><option value="trigger" ${c.mode === 'trigger' ? 'selected' : ''}>Einmalig auslösen (z. B. Szene oder Skript)</option></select></label>
      <label class="f">Gesteuertes Gerät${this.picker(`data-p="${p}.target" data-r="1"`, c.target, this.d.domains[c.mode])}</label>
      ${this.field('Anzeigename', p + '.label', 'text', `placeholder="${esc(c.target ? this.name(c.target) : this.chanName(i))}"`)}
      <label class="f">Symbol<select data-p="${p}.icon" data-n="1">${this.d.catalog.icons.map((n, k) => `<option value="${k}" ${k === c.icon ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
      ${this.sw('Im Steuerungsmenü anzeigen', p + '.visible')}${c.mode === 'toggle' ? this.sw('Zustand synchronisieren', p + '.feedback', 'Das Menü zeigt an, ob das gesteuerte Gerät gerade eingeschaltet ist.') : ''}</div>`; }).join('')}</div>`);
  }
  bellText(k) { const v = this.cfg.bell[k]; return ['Türklingel', 'Es klingelt an der Tür.'].includes(v) ? tr(v) : v; }
  v_auto() {
    return `<div class="grid"><div><div class="card"><h2>Wenn es klingelt</h2><h3>Benachrichtigung senden an</h3>${this.notifies('bell.notify')}
      <label class="f">Titel der Benachrichtigung<input data-p="bell.title" maxlength="80" value="${esc(this.bellText('title'))}"></label>
      <label class="f">Nachricht<input data-p="bell.message" maxlength="200" value="${esc(this.bellText('message'))}"></label>
      <h3>Aktionen ausführen</h3>${this.actions('bell.actions')}
      <h3>Zusätzlich auf Lautsprechern klingeln</h3>${this.notifies('bell.players', ['media_player'], 'Lautsprecher hinzufügen …')}
      <label class="f">Adresse der Audiodatei<input data-p="bell.media" maxlength="500" value="${esc(this.cfg.bell.media)}" placeholder="/local/klingel.mp3"></label>
      <p class="mut small">Erlaubt sind Adressen, die mit https://, http://, media-source:// oder /local/ beginnen.</p>
      <button data-a="testmedia">Wiedergabe testen</button></div>
      <div class="card"><h2>Eigene Antworten auf das Klingeln</h2>${this.needs() || this.cfg.bell.replies.map((r, k) => `<div class="reply">${this.sw(`Antwort ${k + 1}`, `bell.replies.${k}.on`)}${r.on ? `<div class="row">${this.textField('Titel', `reply${k + 1}`)}${this.textField('Beschreibung', `reply${k + 1}_d`)}</div>${this.sw('Als Absage anzeigen', `bell.replies.${k}.negative`)}` : ''}</div>`).join('')}</div></div>
      <div><div class="card"><h2>Bei jedem gewährten Zutritt</h2><h3>Aktionen ausführen</h3>${this.actions('access.actions')}
      ${this.sw('Aktionen im Namen des Benutzers ausführen', 'access.as_user', 'Im Logbuch erscheint dann das zugeordnete Home-Assistant-Konto.')}</div>
      <div class="card"><h2>Bei verweigertem Zutritt</h2><h3>Aktionen ausführen</h3>${this.actions('access.denied_actions')}<h3>Benachrichtigung senden an</h3>${this.notifies('access.denied_notify')}</div>
      <div class="card"><h2>Bei Bewegung</h2>${this.L('motion')}<h3>Aktionen ausführen</h3>${this.actions('motion.actions')}<p class="mut small">Die Aktionen laufen einmal, sobald der Melder von Ruhe auf Bewegung wechselt.</p></div></div></div>
      ${this.d.blueprints.length ? `<div class="card" style="margin-top:16px"><div class="row between" style="margin-bottom:12px"><h2 style="margin:0">Vorlagen für Automationen</h2><button data-a="blueprint">Vorlagen öffnen</button></div><ul class="bps">${this.d.blueprints.map((b) => `<li translate="no">${esc(b.name)}</li>`).join('')}</ul></div>` : ''}
      <p class="mut">Für umfangreichere Abläufe kannst du ein Skript auswählen oder eine Automation mit der Ereignis-Entität „Zutritt“ auslösen.</p>`;
  }
  sounds() {
    const all = { ...this.d.catalog.sounds, ...this.cfg.sounds };
    return Object.keys(all).map(Number).sort((a, b) => a - b).map((n) => [n, all[n]]);
  }
  soundGroups(list = this.sounds()) {
    const names = new Map(list), known = new Set();
    const groups = (this.d.catalog.sound_groups || []).map((g) => {
      g.tracks.forEach((n) => known.add(n));
      return { key: g.key, label: EN ? g.en : g.label, list: g.tracks.map((n) => [n, names.get(n)]) };
    });
    const own = list.filter(([n]) => !known.has(n));
    if (own.length) groups.push({ key: 'own', label: tr('Eigene Töne'), list: own });
    return groups;
  }
  soundLib() {
    const q = this.sndq.trim().toLowerCase(), no = (n) => String(n).padStart(4, '0');
    const groups = this.soundGroups().map((g) => ({ ...g, list: !q || g.label.toLowerCase().includes(q) ? g.list : g.list.filter(([n, l]) => `${no(n)} ${l}`.toLowerCase().includes(q)) })).filter((g) => g.list.length);
    if (!groups.length) return '<p class="mut">Keine passenden Töne gefunden.</p>';
    return groups.map((g) => `<details class="libg" data-g="snd:${esc(g.key)}" ${q ? 'data-q open' : this.open.has('snd:' + g.key) ? 'open' : ''}><summary><b translate="no" style="font-weight:500">${esc(g.label)}</b><span class="mut">${g.list.length}</span></summary>${g.list.map(([n, l]) => `<div class="trk lib"><span class="mut">${no(n)}</span><input data-snd="${n}" maxlength="40" value="${esc(l)}" aria-label="Name für Titel ${n}">${this.playButtons(n)}</div>`).join('')}</details>`).join('');
  }
  volume(k) { const v = k ? this.setting(k) : 101; return v > 100 ? this.setting('volume') : v; }
  volText(k) { const v = this.setting(k); return v > 100 ? `Allgemein ${this.volume(k)} %` : v ? `${v} %` : 'Stumm'; }
  playButtons(n, k = '') {
    return `<span class="row">${this.d.catalog.sounds[n] ? `<button data-a="listen" data-k="${k}" data-v="${n}" title="In diesem Browser anhören" aria-label="In diesem Browser anhören">🎧</button>` : ''}<button data-a="play" data-k="${k}" data-v="${n}" title="Auf dem Gerät abspielen" ${n > 0 ? '' : 'disabled'}>▶ Gerät</button></span>`;
  }
  trackRow(label, attrs, v, inherit, k = '') {
    const list = this.sounds();
    if (v > 0 && !list.some(([n]) => n === v)) list.push([v, tr('Eigener Ton')]);
    const o = (n, l) => `<option value="${n}" ${n === v ? 'selected' : ''}>${esc(l)}</option>`;
    const own = k && this.setting(k) <= 100;
    const vol = k && v > 0 ? `<div class="vol ${own ? 'own' : ''}"><span>Lautstärke</span><input type="range" min="0" max="100" step="5" data-s="${k}" value="${this.volume(k)}" aria-label="Lautstärke: ${esc(label)}"><output>${this.volText(k)}</output><button class="link" data-a="volreset" data-v="${k}" ${own ? '' : 'hidden'} title="Allgemeine Lautstärke verwenden" aria-label="Allgemeine Lautstärke verwenden">↺</button></div>` : '';
    return `<div class="trk ${k ? 'fn' : ''}"><span>${esc(label)}</span><select ${attrs} data-trk="1" aria-label="${esc(label)}">${inherit ? o(-1, 'Wie in den allgemeinen Einstellungen') : ''}${o(0, 'Kein Ton')}${this.soundGroups(list).map((g) => `<optgroup label="${esc(g.label)}">${g.list.map(([n, l]) => o(n, `${n} · ${l}`)).join('')}</optgroup>`).join('')}</select>${this.playButtons(v, k || 'vol_ok')}${vol}</div>`;
  }
  v_sound() {
    const all = this.d.catalog.settings.filter((s) => s.group === 'Ton' && !['ring_loop', 'track_ring', 'track_once'].includes(s.key));
    // Beide Wiedergabearten haben einen eigenen Ton und teilen sich die Lautstärke der Klingel.
    const bell = this.S[this.setting('ring_loop') || this.old ? 'track_ring' : 'track_once'];
    return `<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr))"><div><div class="card">${this.L('mute')}</div><div class="card"><h2>Klingel</h2>${this.settingRow(this.S.ring_loop)}${this.trackRow(bell.label, `data-s="${bell.key}"`, this.setting(bell.key), false, 'vol_ring')}</div><div class="card"><h2>Töne zuordnen</h2>${all.filter((s) => s.type === 'track').map((s) => this.settingRow(s)).join('')}
      <div class="row" style="margin-top:12px"><button data-c="stop">■ Wiedergabe stoppen</button></div>
      <p class="mut small">Mit 🎧 hörst du den Ton in diesem Browser, mit „▶ Gerät“ auf dem Türpanel. Ohne eigene Einstellung gilt die allgemeine Lautstärke. Mit ↺ kehrst du dorthin zurück. Persönliche Begrüßungstöne nutzen die Lautstärke von „Zutritt gewährt“.</p></div>
      <div class="card"><h2>Klang</h2>${all.filter((s) => s.type !== 'track' && s.type !== 'volume').map((s) => this.settingRow(s)).join('')}</div></div>
      <div class="card"><h2>Töne auf der SD-Karte</h2>
      <p class="mut small">Das Gerät kann keine Dateien über Funk empfangen. Alle Töne liegen auf der SD-Karte im Ordner <code>/mp3</code>, zum Beispiel <code>0004.mp3</code>. Wenn du dort eigene Dateien ergänzt, kannst du sie hier eintragen und benennen.</p>
      <input type="search" id="sndq" placeholder="Töne durchsuchen …" aria-label="Töne durchsuchen" value="${esc(this.sndq)}" style="margin-bottom:10px">
      <div id="sndlib">${this.soundLib()}</div>
      <div class="row" style="margin-top:12px"><input id="sndn" type="number" min="1" max="999" placeholder="Nr." style="width:80px" aria-label="Titelnummer"><input id="sndl" class="grow" style="width:auto" maxlength="40" placeholder="Name des neuen Tons" aria-label="Name"><button data-a="addsnd">Hinzufügen</button></div></div></div>`;
  }
  settingRow(s) {
    if ((s.id >= this.d.catalog.base_settings && this.old) || this.lacks(s.key)) return '';
    const v = this.setting(s.key), a = `data-s="${s.key}"`;
    const label = `<span>${esc(s.label)}${s.hint ? `<br><span class="mut small">${esc(s.hint)}</span>` : ''}</span>`;
    if (s.type === 'track') return this.trackRow(s.label, a, v, false, s.key.replace('track_', 'vol_'));
    if (s.type === 'bool') return `<label class="sw">${label}<input type="checkbox" ${a} ${v ? 'checked' : ''}></label>`;
    if (s.type === 'color') return `<label class="sw">${label}<input type="color" ${a} value="${toHex(v)}"></label>`;
    if (s.type === 'select') return `<label class="f">${esc(s.label)}<select ${a}>${s.options.map((o, k) => `<option value="${k}" ${k === v ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select></label>`;
    return `<label class="sw">${label}<span class="row" style="flex-wrap:nowrap;flex:none"><input type="number" style="width:90px" ${a} min="${s.min}" max="${s.max}" value="${v}"><span class="mut" style="width:14px">${esc(s.unit || '')}</span></span></label>`;
  }
  withPreview(body) {
    return `<div class="split"><div>${body}</div><div class="side"><div id="pv"></div>
      <label class="f">Ansicht der Vorschau<select data-a="scene">${this.scenes().map(([k, , , l]) => `<option value="${k}" ${k === this.scene ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <p class="mut small" id="pvmsg" style="text-align:center"></p>
      <label class="f">Ergebnis beim Ausprobieren<select data-a="verdict">${VERDICTS.map(([k, l]) => `<option value="${k}" ${k === this.verdict ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <div class="pvbar" id="pvbar">${this.pvBar()}</div></div></div>`;
  }
  v_display() {
    const card = (g, extra = '', skip = [], tail = '') => `<div class="card"><h2>${esc(g)}</h2>${extra}${this.d.catalog.settings.filter((s) => s.group === g && !skip.includes(s.key)).map((s) => this.settingRow(s)).join('')}${tail}</div>`;
    return this.withPreview(
      `<div class="card"><h2>Firmware</h2>${this.L('fw')}</div>${this.hsCard()}
      <div class="card"><h2>Bewegungsmelder</h2>${this.L('motion')}${['motion_on', 'motion_wake', 'motion_hold', 'motion_delay'].map((k) => this.settingRow(this.S[k])).join('')}</div>` +
      card('Startseite', this.settingRow(this.S.layout) + `<div class="row">${this.textField('Titel', 'brand')}${this.textField('Untertitel', 'brand_sub')}</div>` + this.nfcRow(), ['layout', 'nfc_anim', 'light_login', 'show_alloff'],
        this.old ? '' : `<label class="f">Wetter anzeigen${this.picker('data-p="weather"', this.cfg.weather, ['weather'], 'Kein Wetter')}</label>`) +
      card('Farben', `<h3>Farbschemata</h3><div class="chips">${Object.entries(this.d.schemes).map(([k, s]) => `<button data-a="preset" data-v="${k}" class="${s.colors.every((c, i) => c === this.setting(this.colorKeys()[i])) ? 'on' : ''}">${esc(s.label)}</button>`).join('')}</div>`) +
      card('Animationen') +
      card('Display', this.settingRow(this.S.lang) + this.field('Display abdunkeln nach (Sekunden, 0 = nie)', 'dim', 'number', 'min="0" max="300"'), ['lang']) +
      card('Zeiten', this.field('Dauer des Klingelns (Sekunden)', 'ring', 'number', 'min="5" max="90"')) +
      card('Sicherheit') +
      `<div class="card"><h2>Sicherung und Wartung</h2><div class="row"><button data-a="export">Sicherung herunterladen</button><button data-a="import">Sicherung laden</button><button data-c="resync" data-m="Alle Einstellungen werden erneut übertragen.">Alle Einstellungen erneut übertragen</button></div></div>`);
  }
  v_texts() {
    const f = this.filter.toLowerCase();
    const list = this.d.catalog.texts.filter((t) => !(this.old && t.id >= this.d.catalog.base_texts) && !this.lacks(t.key) && (!f || (t.label + this.def(t.key) + tr(t.group) + this.text(t.key)).toLowerCase().includes(f)));
    const nfc = list.findIndex((t) => t.key === 'nfc_hint');
    if (nfc >= 0) list.splice(list.findIndex((t) => t.key === 'brand_sub') + 1 || nfc, 0, ...list.splice(nfc, 1));
    const groups = [...new Set(list.map((t) => t.group))];
    const w = groups.indexOf(WHY_GROUP), a = groups.indexOf('Begrüßung und Zutritt');
    if (w > 0 && a >= 0) groups.splice(a + 1, 0, ...groups.splice(w, 1));
    const row = (t) => {
      const [name, part] = t.label.split(' · ');
      return `${part && !t.key.endsWith('_d') ? `<div class="pair">${esc(name)}</div>` : ''}<div class="txt"><span>${esc((part && !t.key.endsWith('_d')) || !f ? part || name : t.label)}</span><input data-text="${t.key}" aria-label="${esc(t.label)}" maxlength="${this.d.catalog.max_text}" class="${t.key in this.cfg.texts ? 'mod' : ''}" value="${esc(this.text(t.key))}" placeholder="${esc(this.def(t.key))}"><button class="link" data-a="reset" data-v="${t.key}" title="Standardtext wiederherstellen" aria-label="Standardtext wiederherstellen">↺</button></div>`;
    };
    return this.withPreview(`<div class="row" style="margin-bottom:12px"><input class="grow" data-a="filter" placeholder="Texte durchsuchen …" value="${esc(this.filter)}" style="width:auto"><button data-a="resetall">Alle zurücksetzen</button></div>
      <p class="mut small">Jeder Text darf bis zu ${this.d.catalog.max_text} Zeichen lang sein. Lange Texte werden kleiner geschrieben oder umbrochen. Reicht der Platz trotzdem nicht, warnt dich die Vorschau. Der Platzhalter {n} wird durch die Nummer des Benutzerplatzes ersetzt. Mit einem einzelnen Leerzeichen blendest du einen Text aus.</p>` +
      (groups.length ? '' : '<p class="mut">Keine passenden Texte gefunden.</p>') +
      groups.map((g) => `<details class="card" data-g="${esc(g)}" ${f || this.open.has(g) ? 'open' : ''}><summary>${esc(g)}</summary>${list.filter((t) => t.group === g).map(row).join('')}</details>`).join(''));
  }
  colorKeys() { return this.d.catalog.settings.filter((s) => s.type === 'color').map((s) => s.key); }
  v_log() {
    const sel = (k, label, opts) => `<select data-lf="${k}" aria-label="${label}">${opts.map(([v, l, raw]) => `<option ${raw ? 'translate="no"' : ''} value="${esc(v)}" ${v === this.lf[k] ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
    const who = this.logWho(); if (this.lf.who && !who.includes(this.lf.who)) who.push(this.lf.who);
    return `<div class="card"><div class="row between" style="margin-bottom:12px"><h2 style="margin:0">Protokoll</h2><span class="row"><button data-a="csv">Als CSV exportieren</button><button data-c="clear_log" data-m="Das Protokoll wurde geleert.">Protokoll leeren</button></span></div>
      <div class="filters"><input type="search" data-lf="q" placeholder="Suchen …" aria-label="Protokoll durchsuchen" value="${esc(this.lf.q)}">
      ${sel('type', 'Ereignis', [['', 'Alle Ereignisse'], ...Object.entries(KIND)])}${sel('who', 'Benutzer', [['', 'Alle Benutzer'], ...who.map((n) => [n, n, 1])])}${sel('range', 'Zeitraum', RANGES)}</div>${this.L('log')}</div>`;
  }

  // ---------- Vorschau mit dem Renderer der Firmware ----------
  get pvFile() { return this.live.firmware.display === 28 ? 'preview-small.wasm' : 'preview.wasm'; }
  loadPreview() {
    const file = this.pvFor = this.pvFile;
    this.pvLoad ||= fetch(new URL(file + new URL(import.meta.url).search, import.meta.url))
      .then((r) => r.arrayBuffer()).then((b) => WebAssembly.instantiate(b, { wasi_snapshot_preview1: { fd_close: () => 8, fd_seek: () => 8, fd_write: () => 8 } }))
      .then(({ instance }) => {
        if (file !== this.pvFor) return;
        this.pv = instance.exports; this.pv._initialize(); this.pv.pv_init();
        this.canvas.width = this.pv.pv_width(); this.canvas.height = this.pv.pv_height();
        this.codes = new Map([...this.d.catalog.charset].map((ch, i) => [ch, i + 1]));
        this.preview(); this.runPreview();
      })
      .catch(() => { this.pvFailed = true; this.preview(); });
  }
  runPreview() {
    clearInterval(this.pvTimer);
    if (!this.pv || !this.isConnected) return;
    let last = performance.now();
    this.pvTimer = setInterval(() => {
      const now = performance.now(), dt = Math.round(now - last); last += dt;
      if (this.canvas.isConnected) this.drawPreview(Math.min(dt, 200));
    }, 33);
  }
  pvBar() {
    const m = this.pvMode = this.pv ? this.pv.pv_mode() : 0;
    return (m === 2 ? '<button class="pri" data-a="pvans" data-v="1">Zusagen</button><button data-a="pvans" data-v="2">Absagen</button>' + this.replies(this.cfg).map(([k, l]) => `<button data-a="pvans" data-v="${k + 2}" translate="no">${esc(l)}</button>`).join('') : '')
      + '<button data-a="pvcard" data-v="1">Schlüssel vorhalten</button><button data-a="pvcard" data-v="0">Fremder Schlüssel</button>'
      + `<button data-a="pvaudio" aria-pressed="${this.pvAudio}">Ton ${this.pvAudio ? 'an' : 'aus'}</button><button data-a="replay">${m ? 'Zurücksetzen' : 'Erneut abspielen'}</button>`;
  }
  pvDo(fn) { if (!this.pv) return; fn(); this.drawPreview(0); }
  drawPreview(dt) {
    const drawn = this.pv.pv_step(dt);
    const snd = this.pv.pv_sound(), n = snd % 1000;
    if (snd && this.pvAudio && this.d.catalog.sounds[n]) this.listen(n, Math.floor(snd / 1000));
    if (this.pv.pv_mode() !== this.pvMode) { const b = this.app.querySelector('#pvbar'); if (b) put(b, this.pvBar()); }
    if (!drawn) return;
    const { width, height } = this.canvas;
    const px = new Uint8ClampedArray(this.pv.memory.buffer, this.pv.pv_pixels(), width * height * 4);
    this.canvas.getContext('2d').putImageData(new ImageData(px, width, height), 0, 0);
  }
  pvText(id, text) {
    const buf = new Uint8Array(this.pv.memory.buffer, this.pv.pv_input(), this.d.catalog.max_text + 1);
    buf.fill(0);
    [...String(text || '').normalize('NFC')].slice(0, this.d.catalog.max_text).forEach((ch, i) => {
      buf[i] = this.codes.get(ch) ?? this.codes.get(ch.normalize('NFKD')[0]) ?? this.codes.get('?');
    });
    this.pv.pv_text(id);
  }
  listen(n, vol) {
    if (this.audio) this.audio.pause();
    this.audio = new Audio(`/tuerpanel_static/sounds/${String(n).padStart(4, '0')}.mp3`);
    this.audio.volume = Math.max(0.05, Math.min(1, (vol || 40) / 100));
    this.audio.play().catch(() => this.toast('Der Ton konnte nicht abgespielt werden.', true));
  }
  pvRules() {
    const u = this.cfg.users.find((x) => x.kind);
    this.pv.pv_rules(this.verdict ? this.T[this.verdict].id : 0, (u ? u.channels : [1, 2, 3]).reduce((m, c) => m | (1 << (c - 1)), 0));
  }
  preview(keep) {
    const el = this.app.querySelector('#pv'); if (!el) return;
    if (this.canvas.parentNode !== el) el.appendChild(this.canvas);
    if (this.pvFor && this.pvFor !== this.pvFile) { clearInterval(this.pvTimer); this.pv = this.pvLoad = null; this.pvFailed = false; }
    if (!this.pv) {
      if (this.pvFailed) this.app.querySelector('#pvmsg').textContent = tr('Die Vorschau konnte nicht geladen werden.');
      this.loadPreview(); return;
    }
    const { internal } = this.d.catalog;
    this.d.catalog.settings.forEach((s) => this.pv.pv_set(s.id, this.setting(s.key)));
    this.d.catalog.texts.forEach((t) => this.pvText(t.id, this.cfg.texts[t.key]));
    const u = this.cfg.users.find((x) => x.kind);
    this.pvText(internal.user1, u ? this.shown(u) : this.setting('lang') ? 'User' : 'Benutzer');
    this.pvText(internal.greet1, u && this.tab !== 'texts' ? u.greeting : '');
    this.cfg.channels.forEach((c, i) => {
      this.pvText(internal['chan' + (i + 1)], this.chanName(i));
      this.pv.pv_set(this.S['icon' + (i + 1)].id, c.icon);
      this.pv.pv_set(this.S['trigger' + (i + 1)].id, c.mode === 'trigger' ? 1 : 0);
      this.pv.pv_set(this.S['show' + (i + 1)].id, c.visible ? 1 : 0);
    });
    this.cfg.bell.replies.forEach((r, k) => this.pv.pv_set(this.S[`reply${k + 1}_neg`].id, r.negative ? 1 : 0));
    this.pv.pv_set(this.S.twofa0.id, u?.twofa ? 1 : 0);
    const now = new Date(), w = this.cfg.weather && this._hass.states[this.cfg.weather], temp = w ? w.attributes.temperature : null;
    this.pv.pv_info(now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds(), typeof temp === 'number' ? WEATHER[w.state] || 0 : 0, Math.round(temp || 0));
    this.pv.pv_ring(this.cfg.ring);
    this.pv.pv_wifi(this.wifi ? 1 : 0);
    this.pvRules();
    let [, scene, key] = SCENES.find(([k]) => k === this.scene);
    const k = this.tab === 'texts' ? this.focusText : null;
    if (k) {
      const base = this.T[k + '_d'] ? k : k.endsWith('_d') ? k.slice(0, -2) : k;
      scene = TEXT_SCENE[base] ?? (this.T[base + '_d'] ? 11 : 0);
      key = base === 'next' ? 'coming' : base;
    }
    const sel = this.app.querySelector('[data-a=scene]'); if (sel) sel.value = this.scene;
    const cut = keep === true && this.pv.pv_mode() ? this.pv.pv_refresh() : this.pv.pv_show(scene, key ? this.T[key].id : 0);
    const msg = this.app.querySelector('#pvmsg');
    msg.textContent = cut ? tr('Ein Text ist zu lang und wird auf dem Display mit „…“ gekürzt.') : '';
    msg.classList.toggle('warn', !!cut);
    this.drawPreview(0);
  }

  // ---------- Eingaben ----------
  onInput(e) {
    const el = e.target, d = el.dataset;
    if (d.a === 'filter') {
      this.filter = el.value; const pos = el.selectionStart; this.render();
      const n = this.app.querySelector('[data-a=filter]'); n.focus(); n.setSelectionRange(pos, pos); return;
    }
    if (d.hs) {
      if (d.hs === 'show') { this.hs.show = el.checked; this.app.querySelectorAll('#hsform input[maxlength]').forEach((i) => (i.type = el.checked ? 'text' : 'password')); }
      else this.hs[d.hs] = el.value;
      return;
    }
    if (d.msg) { this.msg[d.msg] = el.type === 'checkbox' ? el.checked : d.msg === 'seconds' ? +el.value : el.value; return; }
    if (el.id === 'sndq') {
      const lib = this.app.querySelector('#sndlib');
      lib.querySelectorAll('details:not([data-q])').forEach((x) => (x.open ? this.open.add(x.dataset.g) : this.open.delete(x.dataset.g)));
      this.sndq = el.value; put(lib, this.soundLib()); this.gate(); return;
    }
    if (d.lf) { this.lf[d.lf] = el.value; put(this.app.querySelector('[data-live=log]'), this.live_log()); return; }
    if (el.id === 'pin') { this.app.querySelector('#pinwarn').hidden = el.value.trim().length !== 4; return; }
    if (d.text) {
      const def = this.def(d.text);
      if (!el.value || el.value === def) delete this.cfg.texts[d.text]; else this.cfg.texts[d.text] = el.value;
      el.classList.toggle('mod', d.text in this.cfg.texts);
    } else if (d.snd) {
      const n = d.snd, def = this.d.catalog.sounds[n];
      if (def && (!el.value.trim() || el.value === def)) delete this.cfg.sounds[n]; else this.cfg.sounds[n] = el.value;
    } else if (d.s) {
      const s = this.S[d.s], before = this.scene;
      if (d.s === 'unlock_anim') this.scene = 'good';
      else if (d.s === 'boot_s') this.scene = 'boot';
      else if (d.s === 'light_login') this.scene = el.checked ? 'login' : 'light';
      else if ((d.s.startsWith('show_') && d.s !== 'show_alloff') || d.s === 'layout' || d.s === 'lang' || d.s === 'nfc_anim') this.scene = 'home';
      else if (d.s === 'scramble') this.scene = 'enter';
      else if (d.s === 'show_alloff') this.scene = 'light';
      if (s.type === 'int' && el.value === '') return;
      this.keepPv = before === this.scene && !/^(show_|unlock_anim|boot_s|light_login|layout|lang|scramble|nfc_anim)/.test(d.s);
      this.setSetting(d.s, s.type === 'bool' ? +el.checked : s.type === 'color' ? to565(el.value) : +el.value);
      if (d.s === 'lang' || d.s === 'ring_loop') { this.render(); return; }
      if (s.type === 'volume' || d.s === 'volume') this.app.querySelectorAll('.vol').forEach((row) => {
        const r = row.querySelector('input'), k = r.dataset.s, own = this.setting(k) <= 100;
        if (r !== el) r.value = this.volume(k);
        row.classList.toggle('own', own); row.querySelector('output').textContent = tr(this.volText(k)); row.querySelector('button').hidden = !own;
      });
    } else if (d.p && el.tagName !== 'BUTTON') {
      this.set(d.p, el.type === 'checkbox' ? el.checked : el.type === 'number' || d.n ? +el.value : el.value);
      if (/\.twofa$/.test(d.p)) { if (el.checked) Object.assign(this.get(d.p.slice(0, -6)), { rfid: true, pin: true }); this.render(); return; }
      if (/^bell\.replies\.\d\.on$/.test(d.p)) { this.render(); return; }
      if (d.p === 'weather') { this.scene = 'home'; this.savebar(); this.preview(); return; }
      if (d.r) {
        const ch = this.get(d.p.replace(/\.\w+$/, ''));
        if (ch.target && !this.d.domains[ch.mode].includes(ch.target.split('.')[0])) ch.target = '';
        this.render(); return;
      }
    } else return;
    if (d.s && this.S[d.s].type === 'color') this.app.querySelectorAll('[data-a=preset]').forEach((b) => b.classList.toggle('on', this.d.schemes[b.dataset.v].colors.every((c, i) => c === this.setting(this.colorKeys()[i]))));
    if (d.trk) { this.render(); return; }
    this.savebar(); this.preview(d.s ? this.keepPv : !d.text);
  }
  onChange(e) {
    const el = e.target, d = el.dataset;
    if (d.tag) {
      const t = this.live.tags.find((x) => x.id === +d.tag), name = el.value.trim();
      if (!t || t.name === name) return;
      this.ws('rename_tag', { entry_id: this.id, tag: t.id, name }).then(() => this.toast('Der Name wurde gespeichert.'), (err) => this.toast(err.message, true));
    }
    else if (d.a === 'verdict') { this.verdict = el.value; if (this.pv) this.pvRules(); }
    else if (d.a === 'scene') { this.scene = el.value; this.focusText = null; this.preview(); }
    else if (d.a === 'term') { if (!this.dirty || ask('Möchtest du die ungespeicherten Änderungen verwerfen?')) this.load(el.value); else el.value = this.id; }
    else if (d.a === 'who') {
      const u = this.cfg.users[this.edit], [kind, ref = ''] = el.value.split(':');
      if (!u.kind) u.enabled = true;
      Object.assign(u, { kind, ref }); this.render();
    } else if (d.add && el.value) {
      const arr = this.get(d.add);
      if (d.kind) arr.push({ entity: el.value, op: 'auto' }); else if (!arr.includes(el.value)) arr.push(el.value);
      this.render();
    }
  }
  async onClick(e) {
    const el = e.target.closest('[data-a],[data-c]'); if (!el || (el.matches('select,input') && !el.dataset.c)) return;
    const { a, v, p, c, m } = el.dataset;
    if (c) { if (!(await this.cmd(c, +v || 0, m)) && el.type === 'checkbox') el.checked = !el.checked; return; }
    switch (a) {
      case 'menu': return this.dispatchEvent(new Event('hass-toggle-menu', { bubbles: true, composed: true }));
      case 'tab': this.tab = v; this.edit = -1; this.scene = v === 'channels' ? 'light' : 'home'; window.scrollTo(0, 0); break;
      case 'whytexts': this.tab = 'texts'; this.edit = -1; this.filter = ''; this.open = new Set([WHY_GROUP]); this.scene = 'outtime'; this.focusText = null; window.scrollTo(0, 0); break;
      case 'edit': this.edit = +v; window.scrollTo(0, 0); break;
      case 'back': this.edit = -1; break;
      case 'save': return this.save();
      case 'discard': this.cfg = clone(this.d.config); break;
      case 'chip': { const arr = this.get(p), n = +v; this.set(p, arr.includes(n) ? arr.filter((x) => x !== n) : [...arr, n].sort()); break; }
      case 'del': this.get(p).splice(+v, 1); break;
      case 'preset': this.colorKeys().forEach((k, i) => this.setSetting(k, this.d.schemes[v].colors[i])); break;
      case 'csv': return this.exportLog();
      case 'sendmsg': {
        if (!this.msg.message.trim()) return this.toast('Bitte gib einen Text für die Nachricht ein.', true);
        const id = this.id, busy = (on) => { this.sending = on; const b = this.app.querySelector('[data-a=sendmsg]'); if (b) { b.disabled = on; b.textContent = tr(on ? 'Wird übertragen …' : 'Anzeigen'); this.gate(); } };
        busy(true);
        try { await this.ws('message', { entry_id: id, ...this.msg }); this.toast('Die Nachricht wurde gesendet.'); }
        catch (err) { this.toast(err.message, true); }
        busy(false); return;
      }
      case 'blocktag': {
        const t = this.live.tags.find((x) => x.id === +v);
        if (t) await this.cmd(t.blocked ? 'unblock_tag' : 'block_tag', t.id, t.blocked ? 'Der Schlüssel ist wieder freigegeben.' : 'Der Schlüssel ist gesperrt.');
        return;
      }
      case 'limit': {
        const uses = +this.app.querySelector('#limn').value, minutes = +this.app.querySelector('#limt').value, slot = this.edit + 1;
        if (!Number.isInteger(uses) || uses < 0 || uses > 1000) return this.toast('Bitte gib eine Anzahl zwischen 0 und 1000 ein.', true);
        if (!uses && !minutes) return this.toast('Bitte gib eine Anzahl an Zutritten oder eine Dauer an.', true);
        if (this.dirty && !(await this.save())) return;
        try { await this.ws('limit', { entry_id: this.id, slot, uses, minutes }); await this.pull(); this.toast('Der Benutzer ist befristet freigegeben.'); }
        catch (err) { this.toast(err.message, true); }
        return;
      }
      case 'blueprint':
        if (this.dirty && !ask('Möchtest du die ungespeicherten Änderungen verwerfen?')) return;
        this.cfg = clone(this.d.config); this.savebar();
        history.pushState(null, '', '/config/blueprint/dashboard');
        window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
        return;
      case 'pvcard': return this.pvDo(() => this.pv.pv_card(+v));
      case 'pvans': return this.pvDo(() => this.pv.pv_answer(+v));
      case 'pvaudio': this.pvAudio = !this.pvAudio; if (!this.pvAudio && this.audio) this.audio.pause(); put(this.app.querySelector('#pvbar'), this.pvBar()); return;
      case 'reset': delete this.cfg.texts[v]; break;
      case 'resetall': if (!ask('Möchtest du alle Texte auf die Standardwerte zurücksetzen?')) return; this.cfg.texts = {}; break;
      case 'cred': return this.cred(v);
      case 'identify': {
        el.disabled = true;
        if (!(await this.cmd('identify'))) { el.disabled = false; this.gate(); }
        return;
      }
      case 'deltag': {
        const t = this.live.tags.find((x) => x.id === +v);
        if (t && ask(`Möchtest du „${this.tagName(t)}“ von ${this.owner(t.owner)} löschen?`)) await this.cmd('delete_tag', t.id, 'Der Schlüssel wurde gelöscht.');
        return;
      }
      case 'update':
        if (ask(`Möchtest du die Firmware ${this.live.firmware.update.available} installieren? Schlüssel, PINs und Einstellungen bleiben erhalten. Während des Updates ist das Gerät nicht bedienbar.`)) await this.cmd('update');
        return;
      case 'fwfile': {
        const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.bin';
        inp.onchange = async () => {
          const file = inp.files[0]; if (!file) return;
          if (file.size > 2 * 1024 * 1024) return this.toast('Diese Datei ist keine Update-Datei für das Türpanel.', true);
          if (!ask(`Möchtest du „${file.name}“ auf dem Gerät installieren? Während des Updates ist das Gerät nicht bedienbar.`)) return;
          try {
            const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1] || ''); r.onerror = no; r.readAsDataURL(file); });
            await this.ws('upload_firmware', { entry_id: this.id, data });
          } catch (err) { this.toast(err.message || 'Die Datei konnte nicht gelesen werden.', true); }
        };
        return inp.click();
      }
      case 'hsedit': this.hs = { a: '', b: '', show: false, edit: !this.hs.edit, err: '', busy: false }; if (this.hs.edit) this.scene = 'nonet'; return this.keepRender();
      case 'replay': return this.preview();
      case 'calibrate': if (ask('Möchtest du den Touchscreen neu kalibrieren? Anschließend musst du die vier Punkte auf dem Display antippen.')) await this.cmd('calibrate', 0, 'Die Kalibrierung wurde gestartet.'); return;
      case 'volreset': this.setSetting(v, 101); break;
      case 'play': return this.cmd('preview', Math.max(0, Math.min(100, this.volume(el.dataset.k))) * 1000 + +v);
      case 'listen': return this.listen(v, this.volume(el.dataset.k));
      case 'testmedia': if (this.dirty && !(await this.save())) return; return this.cmd('test_media');
      case 'addsnd': {
        const n = +this.app.querySelector('#sndn').value, l = this.app.querySelector('#sndl').value.trim();
        if (!Number.isInteger(n) || n < 1 || n > 999 || !l) return this.toast('Bitte gib eine Nummer zwischen 1 und 999 und einen Namen ein.', true);
        this.cfg.sounds[n] = l; this.sndq = '';
        const g = 'snd:' + this.soundGroups().find((x) => x.list.some(([m]) => m === n)).key;
        this.open.add(g); this.app.querySelectorAll('details.libg').forEach((x) => { if (x.dataset.g === g) x.open = true; });
        break;
      }
      case 'setpin': {
        const inp = this.app.querySelector('#pin'), pin = inp.value.trim(), slot = this.edit + 1;
        if (!/^([0-9]{4}|[0-9]{6})$/.test(pin)) return this.toast('Die PIN muss aus 4 oder 6 Ziffern bestehen.', true);
        if (pin.length === 4 && !ask('Eine 4-stellige PIN ist weniger sicher als eine 6-stellige. Möchtest du sie trotzdem verwenden?')) return;
        if (this.dirty && !(await this.save())) return;
        const btn = this.app.querySelector('[data-a=setpin]');
        btn.disabled = true; btn.textContent = tr('Wird übertragen …');
        try { await this.ws('set_pin', { entry_id: this.id, slot, pin }); this.app.querySelector('#pin').value = ''; this.app.querySelector('#pinwarn').hidden = true; this.toast('Die PIN wurde auf dem Gerät gespeichert.'); }
        catch (err) { this.toast(err.message, true); }
        const b2 = this.app.querySelector('[data-a=setpin]'); if (b2) { b2.disabled = false; b2.textContent = tr('PIN speichern'); this.gate(); }
        return;
      }
      case 'rmuser': {
        const i = this.edit, st = this.live.status;
        if (!ask('Möchtest du diesen Benutzer entfernen?' + (st && (st.rfid[i] || st.pin[i]) ? ' Seine Schlüssel und seine PIN werden dabei auch vom Gerät gelöscht.' : ''))) return;
        if (st && (st.rfid[i] || st.pin[i]) && !this.live.online) return this.toast('Zum Entfernen muss das Gerät verbunden sein, damit Schlüssel und PIN gelöscht werden können.', true);
        if (st?.rfid[i] && !(await this.cmd('delete_rfid', i + 1))) return;
        if (st?.pin[i] && !(await this.cmd('delete_pin', i + 1))) return;
        this.cfg.users[i] = clone(this.d.empty_user); this.edit = -1;
        return this.save();
      }
      case 'export': return this.download(JSON.stringify(this.cfg, null, 2), 'application/json', 'tuerpanel.json');
      case 'import': {
        const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.json';
        inp.onchange = async () => {
          try { const x = JSON.parse(await inp.files[0].text()); if (![3, 4].includes(x.schema) || ![6, this.d.config.users.length].includes(x.users?.length) || x.channels?.length !== 3) throw 0;
            const base = this.d.config;
            this.cfg = { ...clone(base), ...x, schema: 4, sounds: x.sounds || {}, settings: x.settings || {}, texts: x.texts || {},
              users: base.users.map((_, n) => ({ ...clone(this.d.empty_user), ...x.users[n] })), weather: x.weather || '', bell: { ...base.bell, players: [], media: '', replies: base.bell.replies.map(() => ({ on: false, negative: false })), ...x.bell }, access: { ...base.access, ...x.access }, motion: { ...base.motion, ...x.motion } };
            delete this.cfg.managed; this.render(); }
          catch { this.toast('Diese Datei ist keine gültige Sicherung des Türpanels.', true); }
        };
        return inp.click();
      }
      default: return;
    }
    this.render();
  }
  async cred(v) {
    const slot = this.edit >= 0 ? this.edit + 1 : +this.app.querySelector('#tagowner').value;
    const name = this.app.querySelector('#tagname')?.value.trim() || '';
    if (v.startsWith('delete')) { if (ask(v === 'delete_pin' ? 'Möchtest du diese PIN vom Gerät löschen?' : 'Möchtest du diesen Schlüssel vom Gerät löschen?')) await this.cmd(v, slot, 'Der Löschauftrag wurde an das Gerät gesendet.'); return; }
    if (this.dirty && !(await this.save())) return;
    if (this.cfg.users[slot - 1].enabled && !ask('Dieser Benutzer ist freigegeben. Was jetzt am Gerät eingerichtet wird, ist sofort gültig. Möchtest du fortfahren?')) return;
    if (v !== 'enroll') return this.cmd(v, slot, 'Gib die neue PIN mit 4 oder 6 Ziffern jetzt zweimal am Gerät ein. Eine 6-stellige PIN ist sicherer. Das Gerät muss dafür die Startseite anzeigen.');
    try {
      await this.ws('enroll', { entry_id: this.id, slot, name });
      const inp = this.app.querySelector('#tagname'); if (inp) inp.value = '';
      this.toast('Halte jetzt den Schlüssel an das Gerät. Das Gerät muss dafür die Startseite anzeigen.');
    } catch (err) { this.toast(err.message, true); }
  }
}
customElements.define('tuerpanel-panel', TuerpanelPanel);
