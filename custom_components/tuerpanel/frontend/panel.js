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
const DONATE = '<a class="donate" href="https://buymeacoffee.com/manuel833" target="_blank" rel="noopener noreferrer" title="Projekt auf Buy Me a Coffee unterstützen" aria-label="Projekt auf Buy Me a Coffee unterstützen"><span aria-hidden="true">☕</span><span class="dl">Unterstützen</span></a>';
const TABS = [['home', 'Übersicht'], ['grid', 'Startseite'], ['users', 'Benutzer'], ['tags', 'Schlüssel'], ['prefixes', 'Vorwahlen'], ['channels', 'Steuerung'], ['sound', 'Töne'], ['auto', 'Automationen'], ['display', 'Gerät'], ['hardware', 'Hardware'], ['texts', 'Texte'], ['log', 'Protokoll']];
const SYNC = { idle: 'Bereit', connecting: 'Verbindung wird aufgebaut …', syncing: 'Übertragung läuft …', done: 'Auf dem neuesten Stand', error: 'Übertragung fehlgeschlagen', offline: 'Wartet auf Verbindung' };
const LINK = { online: ['ok', 'Verbunden'], connecting: ['', 'Verbinde …'], offline: ['err', 'Nicht verbunden'] };
// Bedienelemente, die einen Befehl an das Gerät senden.
const NEEDS_LINK = '[data-c]:not([data-c=sync]):not([data-c=check_updates]):not([data-c=clear_log]):not([data-c=mute_bell]):not([data-c=mute_all]),[data-a=calibrate],[data-a=cred],[data-a=identify],[data-a=deltag],[data-a=play],[data-a=setpin],[data-a=setcode],[data-a=entercode],[data-a=sendmsg],[data-a=movetag],[data-a=hwsave],[data-a=hwset],[data-hwset]';
// Bedienelemente, die die Startseite auf dem Gerät voraussetzen.
const NEEDS_READY = '[data-a=identify],[data-a=cred][data-v=enroll],[data-a=cred][data-v=pin],[data-a=setpin],[data-a=setcode],[data-a=entercode]';
const STOP_LABEL = { learn: 'Anlernen abbrechen', pinset: 'PIN-Eingabe abbrechen', ident: 'Prüfung beenden' };
const OPS = { auto: 'Standardaktion', on: 'Einschalten oder öffnen', off: 'Ausschalten oder schließen', toggle: 'Umschalten', pulse: 'Impuls (kurz einschalten)' };
const ALARM = 'alarm_control_panel';
const ALARM_OPS = { disarm: 'Unscharf schalten', arm_away: 'Scharf schalten (abwesend)', arm_home: 'Scharf schalten (zu Hause)', arm_night: 'Scharf schalten (Nacht)' };
const ARMS = [['away', 'Abwesend'], ['home', 'Zu Hause'], ['night', 'Nacht']];
const STATES = { lock: ['ist entriegelt', 'ist verriegelt'], person: ['ist zu Hause', 'ist nicht zu Hause'], [ALARM]: ['ist scharf', 'ist unscharf'], calendar: ['hat einen laufenden Termin', 'hat keinen laufenden Termin'] };
const dom = (id) => (id || '').split('.')[0];
const WEAK = 'Diese PIN ist zu einfach. Bitte wähle eine ohne Folgen und Wiederholungen.';
// Gegenstück zu weak_pin() in protocol.py.
function weakPin(pin) {
  const d = [...pin].map(Number), steps = new Set(d.slice(1).map((x, i) => x - d[i]));
  return (steps.size === 1 && Math.abs([...steps][0]) <= 1) || [2, 3].some((n) => pin.length % n === 0 && pin === pin.slice(0, n).repeat(pin.length / n));
}
const KIND = { granted: 'Zutritt gewährt', denied: 'Zutritt verweigert', login: 'Anmeldung am Menü', bell: 'Es hat geklingelt', bell_answered: 'Klingeln beantwortet', bell_missed: 'Klingeln verpasst', requested: 'Freigabe angefragt', failed: 'Aktion fehlgeschlagen' };
// Ansichten der Vorschau: [Szene, Text-ID, Beschriftung]. Die Szenennummern stehen in tools/preview.cpp.
const SCENES = [['home', 0, '', 'Startseite'], ['good', 1, '', 'Begrüßung'], ['light', 2, '', 'Steuerungsmenü'], ['enter', 3, '', 'PIN-Eingabe'],
  ['ring', 11, 'ring', 'Klingeln'], ['checking', 11, 'checking', 'Prüfung'], ['wait', 5, '', 'PIN-Verarbeitung'], ['denied', 11, 'noaccess', 'Zutritt verweigert'], ['outtime', 11, 'outtime', 'Außerhalb der Zugangszeiten'], ['learn', 4, '', 'Schlüssel anlernen'], ['login', 10, '', 'Anmeldung am Menü'], ['twofa', 19, '', 'PIN nach dem Schlüssel'], ['hint', 22, '', 'PIN-Eingabe vor der ersten Ziffer'], ['choose', 23, '', 'Auswahl nach der Anmeldung'], ['approve', 11, 'approve', 'Warten auf Freigabe'], ['failed', 11, 'failed', 'Aktion fehlgeschlagen'], ['boot', 14, '', 'Startanimation'], ['bootok', 15, '', 'Start: verbunden'], ['setup', 16, '', 'Ersteinrichtung'], ['setup2', 17, '', 'Ersteinrichtung: Zigbee verbunden'], ['pairing', 21, '', 'Kopplungscode'], ['nonet', 30, '', 'Kein WLAN'], ['update', 20, '', 'Firmware-Update']];
const TEXT_SCENE = { welcome: 1, welcome_sub: 1, lights: 2, alloff: 2, nolights: 2, triggered: 2, h_enter: 3, h_enroll: 4, scan: 4, slot: 4, wait: 5, calibrate: 6, first_sub: 7, h_pinset: 8, h_pinrepeat: 9, login_hint: 10, login_sub: 10, pinshort: 18, boot: 14, boot_skip: 14, boot_ok: 15, next: 11, ident: 12, identok: 13, twofa: 19, twofa_sub: 19, msg: 11, choose: 23, choose_main: 23, choose_own: 23 };
const WHY_GROUP = 'Zutrittsbeschränkungen';
const RANGES = [['', 'Gesamter Zeitraum'], ['0', 'Heute'], ['7', 'Letzte 7 Tage'], ['30', 'Letzte 30 Tage']];
const VERDICTS = [['', 'Zutritt gewähren'], ['noaccess', 'Zutritt verweigern'], ['outtime', 'Außerhalb der Zeiten'], ['expired', 'Zugang abgelaufen'], ['disabled', 'Zugang gesperrt'], ['condition', 'Bedingung nicht erfüllt'], ['early', 'Zugang gilt noch nicht'], ['failed', 'Aktion fehlgeschlagen'], ['approve', 'Freigabe anfragen']];
const LIMITS = [[0, 'Ohne Zeitlimit'], [60, '1 Stunde'], [240, '4 Stunden'], [1440, '1 Tag'], [10080, '1 Woche'], [43200, '30 Tage']];
const METHOD = { rfid: 'RFID', pin: 'PIN', unknown: '' };
const STYLES = [['info', 'Hinweis'], ['success', 'Erfolg'], ['warning', 'Warnung']];
const SPANS = [[10, '10 Sekunden'], [30, '30 Sekunden'], [60, '1 Minute'], [300, '5 Minuten'], [1800, '30 Minuten'], [3600, '1 Stunde']];
// Gegenstück zu WEATHER in protocol.py.
const WEATHER = { sunny: 1, 'clear-night': 2, partlycloudy: 3, cloudy: 4, rainy: 5, pouring: 5, snowy: 6, 'snowy-rainy': 6, hail: 6, lightning: 7, 'lightning-rainy': 7, fog: 8, windy: 9, 'windy-variant': 9, exceptional: 4 };
const TILE_KINDS = { pin: 'PIN-Taste', menu: 'Steuerungsmenü', bell: 'Klingel', title: 'Titel', clock: 'Uhrzeit', weather: 'Wetter', info: 'Info' };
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

// ---------- Hardware ----------
// Gegenstück zu hardware.py. Die Pin-Tabellen kommen aus dem Katalog.
const HW_BASE = [['rfid_cs', 'NFC-Lesegerät (RC522)', ['rfid_cs', 'rfid_rst'], 'Versorgung mit 3,3 V. SCK, MOSI und MISO teilt es sich mit dem Display.'],
  ['pir', 'Bewegungsmelder (AM312)', ['pir'], 'Versorgung mit 3,3 V oder 5 V. Der Ausgang des AM312 liefert 3,3 V.'],
  ['audio', 'DFPlayer Mini', ['audio'], 'Versorgung mit 5 V. Zwischen diesem Pin und RX am DFPlayer empfiehlt sich ein Widerstand mit 1 kΩ.']];
const HW_PIN = { rfid_cs: 'NFC SDA/CS', rfid_rst: 'NFC RST', pir: 'Melder OUT', audio: 'DFPlayer RX', sda: 'I²C SDA', scl: 'I²C SCL' };
const HW_FIXED = { sck: 'SCK', mosi: 'MOSI', miso: 'MISO', display_cs: 'Display CS', display_dc: 'Display DC', display_rst: 'Display RST', touch_cs: 'Touch CS', boot: 'BOOT' };
const HW_LOCK = { strap: 'Dieser Pin legt beim Start die Betriebsart fest und bleibt deshalb frei.', serial: 'Dieser Pin gehört zur seriellen Schnittstelle.',
  usb: 'Dieser Pin gehört zum USB-Anschluss.', psram: 'Dieser Pin ist auf vielen Boards für den Speicher reserviert.' };
const HW_NOTE = { tx: 'Beim Start sendet der Chip hier kurz Daten. Für Relais ist ein anderer Pin besser.', psram: 'Auf Modulen mit PSRAM (WROVER) ist dieser Pin belegt.',
  glitch: 'Beim Start gibt dieser Pin kurz ein Signal aus.', led: 'An diesem Pin hängt je nach Board die eingebaute LED.', sdio: 'Dieser Pin legt beim Start das Timing der SD-Schnittstelle fest. Meist ist er frei nutzbar.' };
const HW_POWER = { '5V': 'Versorgung mit 5 V', '3V3': 'Versorgung mit 3,3 V', GND: 'Masse (GND)', EN: 'Reset des Boards', RST: 'Reset des Boards', NC: 'Nicht belegt' };
// Art: [Name, Kurzname, Anschluss, Hinweis zur Verkabelung, Beschriftung der Umkehrung, Messwerte]
const HW_KINDS = {
  button: ['Taster', 'Taster', '', 'Schließe den Taster zwischen diesem Pin und GND an. Ein zusätzlicher Widerstand ist nicht nötig.', 'Taster schaltet gegen 3,3 V', ['button']],
  contact: ['Tür- oder Fensterkontakt', 'Kontakt', '', 'Schließe den Reedkontakt zwischen diesem Pin und GND an. Ist der Kontakt unterbrochen, gilt die Tür als offen.', 'Umkehren: unterbrochen heißt geschlossen', ['contact']],
  relay: ['Relais oder Schaltausgang', 'Relais', 'IN', 'Nimm ein Relaismodul, das mit 3,3 V am Eingang schaltet. Verbinde GND von Modul und ESP. Ein nacktes Relais braucht einen Transistor und eine Schutzdiode. Nach jedem Neustart ist der Ausgang aus.', 'Schaltet bei niedrigem Pegel ein (Low-Level-Trigger)', ['relay']],
  dimmer: ['Dimmbarer Ausgang (PWM)', 'Dimmer', 'PWM', 'Der Pin liefert nur ein Steuersignal mit 3,3 V. Für eine einzelne LED genügt ein Vorwiderstand. Für 12-V- oder 24-V-LED-Streifen und Lüfter brauchst du ein MOSFET-Modul für 3,3 V. Verbinde dabei GND von Netzteil und ESP.', 'Signal umkehren', ['dimmer']],
  analog: ['Analoger Sensor', 'Analogsensor', 'OUT', 'Für Potentiometer, Licht- oder Feuchtesensoren. Versorge den Sensor mit 3,3 V. Am Pin dürfen nie mehr als 3,3 V anliegen.', '', ['analog']],
  ds18b20: ['Temperatursensor DS18B20', 'Temperatursensor', 'DATA', 'Versorgung mit 3,3 V. Zwischen DATA und 3,3 V gehört ein Widerstand mit 4,7 kΩ. Je Pin ein Sensor.', '', ['temp']],
  bme280: ['BME280: Temperatur, Feuchte, Luftdruck', 'BME280', '', 'Misst Temperatur, Luftfeuchte und Luftdruck. Der ähnliche BMP280 wird nicht unterstützt.', '', ['temp', 'hum', 'press']],
  sht3x: ['SHT3x: Temperatur und Feuchte', 'SHT3x', '', 'Misst Temperatur und Luftfeuchte. Passt für SHT30, SHT31 und SHT35.', '', ['temp', 'hum']],
  bh1750: ['BH1750: Helligkeit', 'Helligkeitssensor', '', 'Misst die Helligkeit in Lux.', '', ['lux']],
  ws2812: ['LED-Streifen WS2812', 'LED-Streifen', 'DIN', 'Versorge den Streifen mit 5 V und verbinde GND mit dem ESP. Jede LED braucht bis zu 60 mA, längere Streifen brauchen deshalb ein eigenes Netzteil. Ein Widerstand mit 330 Ω in der Datenleitung und ein Pegelwandler auf 5 V machen das Signal zuverlässiger.', 'Farbreihenfolge RGB statt GRB', ['light']],
};
const HW_OUT = ['relay', 'dimmer', 'ws2812'];
const HW_UNIT = { temp: ' °C', hum: ' %', press: ' hPa', lux: ' lx' };
const HW_KEY_TEXTS = ['denied', 'denied_d', 'h_enroll', 'scan', 'scan_d', 'stored', 'stored_d', 'same', 'same_d', 'ident', 'ident_d', 'identok', 'identok_d', 'tagfull', 'tagfull_d', 'twofa', 'twofa_sub', 'nfc_hint', 'offline', 'offline_d'];
const HW_COLORS = ['#f2b134', '#4fc3f7', '#ba8cff', '#ff8a65', '#4dd0b1', '#f48fb1'];

const CSS = `
:host{display:block;min-height:100vh;background:var(--primary-background-color,#fafafa);color:var(--primary-text-color,#212121);font-family:var(--ha-font-family-body,Roboto,system-ui,sans-serif);font-size:14px;--acc:var(--primary-color,#03a9f4);--card:var(--card-background-color,#fff);--line:var(--divider-color,rgba(127,127,127,.25));--mut:var(--secondary-text-color,#727272);--ok:var(--success-color,#43a047);--err:var(--error-color,#db4437)}
*{box-sizing:border-box}
header{position:sticky;top:0;z-index:5;background:var(--app-header-background-color,var(--card));color:var(--app-header-text-color,inherit);border-bottom:1px solid var(--line)}
.bar{display:flex;align-items:center;gap:12px;height:56px;padding:0 16px}
.donate{display:inline-flex;align-items:center;gap:6px;flex:none;margin-left:auto;padding:5px 12px;border-radius:16px;background:#ffdd00;color:#000;font-size:13px;font-weight:500;line-height:20px;text-decoration:none;white-space:nowrap}.donate:hover{filter:brightness(.95)}.donate:focus-visible{outline:2px solid var(--primary-color,#03a9f4);outline-offset:2px}
.bar h1{font-size:20px;font-weight:400;margin:0;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
nav{display:flex;gap:4px;overflow-x:auto;padding:0 12px}
nav button{border:0;background:none;padding:12px;border-bottom:2px solid transparent;border-radius:0;white-space:nowrap;color:inherit;opacity:.78}
nav button.on{border-color:currentColor;color:inherit;opacity:1;font-weight:500}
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
.user{cursor:pointer}.user:hover{border-color:var(--acc)}.user.empty{border-style:dashed;display:grid;place-items:center;min-height:88px;color:var(--mut)}
.useredit{max-width:760px}
.usertabs{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 16px}
.usertabs button{border-radius:16px;padding:7px 12px}
.usertabs button.on{background:var(--acc);border-color:var(--acc);color:var(--text-primary-color,#fff)}
.userhead{display:flex;gap:12px;align-items:center;margin-bottom:16px}
.userhead h2{margin:0}
.usersbar{display:flex;gap:12px;align-items:flex-end;justify-content:space-between;flex-wrap:wrap;margin-bottom:12px}
.usersbar h2{margin:0}
.note{border-left:4px solid var(--warning-color,#ffa600);padding:10px 14px;background:rgba(255,166,0,.1);border-radius:6px;margin-bottom:16px}
.list>div{display:flex;gap:8px;align-items:center;margin:6px 0 10px;flex-wrap:wrap}.list select.op{flex:1;width:auto}
.log div{display:flex;gap:12px;padding:9px 0;border-bottom:1px solid var(--line);align-items:center;flex-wrap:wrap}.log div:last-child{border:0}
.dot{width:9px;height:9px;border-radius:50%;background:var(--acc)}.dot.granted,.dot.login{background:var(--ok)}.dot.denied,.dot.failed,.dot.bell_missed{background:var(--err)}.dot.bell_answered{background:var(--ok)}.dot.requested{background:var(--warning-color,#ffa600)}
.act{border:1px solid var(--line);border-radius:10px;padding:8px 10px;margin:8px 0}.act>div{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:4px 0}.act select.op{flex:1;width:auto;min-width:150px}
.act label.f{margin:2px 0;min-width:120px}.act .chips{margin:4px 0}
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
@media(max-width:600px){.bar{gap:8px;padding:8px 10px;height:auto;min-height:56px;flex-wrap:wrap}.bar h1{min-width:120px}.donate{padding:5px 9px}.donate .dl{display:none}}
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
.code{border:1px solid var(--line);border-radius:10px;margin:10px 0;padding:0 12px}
.code summary{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 0;font-size:14px;list-style:none}
.code summary::-webkit-details-marker{display:none}.code summary::before{content:'▸';color:var(--mut)}.code[open] summary::before{content:'▾'}
.code summary b{flex:1;min-width:100px;font-weight:500;overflow-wrap:anywhere}.code>div{padding-bottom:12px}
.digit{width:34px;height:34px;font-size:16px}
.gwrap{display:grid;grid-template-columns:320px minmax(0,1fr);gap:28px;align-items:start}
.gleft{position:sticky;top:130px}
@media(max-width:820px){.gwrap{grid-template-columns:1fr;gap:12px}.gleft{position:static;width:100%;max-width:320px;margin:0 auto}}
.stage{position:relative;margin:6px 6px 16px}.stage .pv{width:100%;margin:0}
.over{position:absolute;inset:0}
.over>*{position:absolute;border-radius:16px;margin:0;padding:0}
.over .cell{border:2px dashed rgba(140,150,165,.7);color:#9aa6b5;font-size:24px;background:rgba(127,127,127,.08)}
.over .cell.on,.over .cell:hover{border-color:var(--acc);color:var(--acc)}
.over .tile{border:0;cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
.over .tile:hover{box-shadow:0 0 0 2px rgba(127,127,127,.7)}
.over .tile.on,.over .tile:focus-visible{outline:0;box-shadow:0 0 0 3px var(--acc)}
.over .tile.drag{cursor:grabbing;z-index:2;background:rgba(127,127,127,.25);box-shadow:0 0 0 2px var(--acc)}
.ghost{border:3px solid var(--ok);pointer-events:none;z-index:1}.ghost.bad{border-color:var(--err);background:rgba(219,68,55,.3)}
.hwgrid{display:grid;grid-template-columns:minmax(0,460px) minmax(0,1fr);gap:20px;align-items:start}
.hwside{position:sticky;top:110px}.hwside .board{max-height:none;min-height:0}
@media(max-width:900px){.hwgrid{grid-template-columns:minmax(0,1fr);gap:0}.hwside{position:static}.hwside .board{max-height:none;min-height:0;width:calc(100% + 24px);max-width:none;margin-left:-12px}}
.board{display:block;width:100%;max-width:460px;margin:8px auto;user-select:none}
.board text{font-size:12px;letter-spacing:-.1px;fill:currentColor}.board .num{fill:#e8ecef;font-size:10px;font-weight:600}.board .usb{fill:#111;font-size:10px;font-weight:600}
.pin{cursor:pointer;outline:none}.pin .pad{stroke:#d4af4a;stroke-width:1.6}.pin.off .lbl{fill:var(--mut);font-size:11px}.pin.off .pad{stroke:#555}
.pin.used .lbl{font-weight:600}.pin:hover .pad,.pin:focus-visible .pad{stroke:var(--acc);stroke-width:3}
.pin.chg .lbl{fill:var(--acc)}.pin.chg .pad{stroke:var(--acc);stroke-width:3;stroke-dasharray:3 2}
.pin.dim{opacity:.3}.pin.can .pad{stroke:#fff;stroke-width:3;fill:var(--acc)}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;justify-content:center}.legend span{display:inline-flex;align-items:center;gap:5px}
.legend i,.swatch{display:inline-block;width:11px;height:11px;border-radius:50%;flex:none}
.info{border:1px solid var(--line);border-radius:8px;padding:10px;margin:12px 0}
.diff{width:100%;border-collapse:collapse;font-size:13px}.diff th{text-align:left;color:var(--mut);font-weight:500}.diff td,.diff th{padding:6px 8px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}
.wide{flex-basis:100%}
@container(max-width:420px){.tag{grid-template-columns:1fr}.tag .acts{order:3;margin-top:4px}}
@media(max-width:600px){.useredit .row{align-items:stretch}.tag{grid-template-columns:1fr}.tag .acts{order:3;margin-top:4px;flex-wrap:wrap}.usertabs{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px}.usertabs button{flex:none}}
`;

class TuerpanelPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div id="app"><main>Lade …</main></div><div id="toast"></div>`;
    this.app = this.shadowRoot.getElementById('app');
    this.tab = 'home'; this.edit = -1; this.userTab = 'person'; this.filter = ''; this.open = new Set(['Startseite', 'snd:base', 'snd:own']); this.sndq = ''; this.focusText = null; this.scene = 'home';
    this.canvas = Object.assign(document.createElement('canvas'), { width: 320, height: 480, className: 'pv' });
    this.canvas.setAttribute('aria-label', 'Vorschau des Displays');
    this.canvas.addEventListener('click', (e) => {
      if (!this.pv) return;
      const r = this.canvas.getBoundingClientRect();
      this.pvDo(() => this.pv.pv_touch(Math.floor((e.clientX - r.left) * 240 / r.width), Math.floor((e.clientY - r.top) * this.pv.pv_units() / r.height)));
    });
    this.lf = { q: '', type: '', who: '', range: '' }; this.verdict = ''; this.pvAudio = false;
    this.msg = { title: '', message: '', seconds: 30, style: 'info', sound: false };
    this.sel = -1; this.cell = null; this.trying = false; this.values = {}; this.valuesAt = 0;
    this.app.addEventListener('pointerdown', (e) => this.dragStart(e));
    this.app.addEventListener('keydown', (e) => this.tileKey(e));
    this.app.addEventListener('click', (e) => this.onClick(e));
    this.app.addEventListener('input', (e) => this.onInput(e));
    this.app.addEventListener('change', (e) => this.onChange(e));
    this.app.addEventListener('keydown', (e) => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('g[data-a]')) { e.preventDefault(); this.onClick(e); } });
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
    this.cfg = clone(this.d.config); this.live = this.d.live; this.rev = this.live.rev; this.edit = -1; this.userTab = 'person'; this.sel = -1; this.cell = null; this.trying = false; this.openCodes = new Set(); this.draft = null; this.hwSync(); this.lf = { q: '', type: '', who: '', range: '' };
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
      if (this.hwKey !== this.hwSig()) {
        this.hwSync();
        if (this.shadowRoot.activeElement?.dataset?.hwf === 'name') this.stale = true; else { this.keepRender(); return; }
      }
      if (live.rev !== this.rev && !this.saving) this.pull();
      if (this.hsKey !== undefined && this.hsKey !== this.hsSig()) { this.keepRender(); return; }
      if (this.tagKey !== undefined && this.tagKey !== this.tagSig() && this.app.querySelector('[data-tags]')) {
        const act = this.shadowRoot.activeElement;
        if (act?.dataset?.tag) this.stale = true; else { this.keepRender(); return; }
      }
      this.app.querySelectorAll('[data-live]').forEach((el) => el.dataset.live === 'hwctl' && el.contains(this.shadowRoot.activeElement) || put(el, this['live_' + el.dataset.live](el.dataset.i)));
      this.gate();
      if (this.pvFor && this.pvFor !== this.pvFile) { if (this.tab === 'grid') this.render(); else this.preview(); }
      const hit = this.identOn() ? this.live.ident.tag : 0;
      this.app.querySelectorAll('.tag').forEach((el) => el.classList.toggle('hit', +el.dataset.id === hit));
    }, { type: 'tuerpanel/subscribe', entry_id: this.id });
    this.unsub.catch(() => {});
  }
  holdWhy() {
    if (!this.live?.online) {
      return this.live?.link?.state === 'connecting'
        ? 'Das Gerät verbindet sich gerade. Speichern und andere Geräteaktionen gehen erst, wenn die Verbindung steht.'
        : 'Das Gerät ist nicht verbunden. Speichern und andere Geräteaktionen gehen erst, wenn die Verbindung wieder steht.';
    }
    const b = this.blocker();
    if (b) return b.text;
    if (this.starting) return 'Bitte warte, bis die aktuelle Aktion beendet ist.';
    return '';
  }
  live_hold() {
    const why = this.holdWhy();
    return why ? `<p class="warn small" role="status">${esc(why)}</p>` : '';
  }
  gate() {
    this.app.querySelectorAll(NEEDS_LINK).forEach((el) => {
      if (!this.live.online && !el.disabled) { el.disabled = true; el.dataset.gated = '1'; }
      else if (this.live.online && el.dataset.gated) { el.disabled = false; delete el.dataset.gated; }
    });
    const held = !!this.blocker() || !!this.starting;
    this.app.querySelectorAll(NEEDS_READY).forEach((el) => {
      if (held && !el.disabled) { el.disabled = true; el.dataset.held = '1'; }
      else if (!held && el.dataset.held) { delete el.dataset.held; el.disabled = !this.live.online; if (el.disabled) el.dataset.gated = '1'; }
    });
    const why = this.holdWhy();
    this.app.querySelectorAll(NEEDS_LINK).forEach((el) => {
      if (el.disabled && why) {
        if (el.dataset.holdTitle === undefined) el.dataset.holdTitle = el.getAttribute('title') || '';
        el.title = tr(why);
      } else if (el.dataset.holdTitle !== undefined) {
        if (el.dataset.holdTitle) el.title = el.dataset.holdTitle;
        else el.removeAttribute('title');
        delete el.dataset.holdTitle;
      }
    });
  }
  // Kurze Zustände sperren nichts. Die Integration wartet ihr Ende ab.
  blocker() { const a = this.live.activity; return a && a.text && !a.brief ? a : null; }
  async start(run) {
    const waits = !!this.live.activity?.brief;
    const show = (on) => { this.starting = on; this.waits = waits; this.gate(); this.app.querySelectorAll('[data-live=busy]').forEach((el) => put(el, this.live_busy(el.dataset.i))); this.gate(); };
    show(true);
    try { return await run(); } finally { show(false); }
  }
  live_busy(where) {
    const a = this.live.activity, b = this.blocker();
    // Auf der Seite „Schlüssel“ steht der Hinweis zur laufenden Prüfung bei „Schlüssel hinzufügen“.
    if (this.tab === 'tags' && (where === 'add') !== (b?.state === 'ident')) return '';
    if (this.starting && this.waits && a?.brief) return `<div class="note" role="status"><span>${esc(a.text)}</span> <span>Es geht gleich automatisch weiter …</span></div>`;
    if (!b) return '';
    const stop = where === 'add' ? '' : STOP_LABEL[b.state];
    return `<div class="note" role="status"><div class="row between"><span class="grow"><b>${esc(b.text)}</b>${b.state === 'calibrate' ? '' : '<br><span class="small">Sobald das Gerät wieder die Startseite anzeigt, kannst du hier weitermachen.</span>'}</span>${stop ? `<button data-c="cancel">${stop}</button>` : ''}</div></div>`;
  }
  L(name, i = '') { return `<div data-live="${name}" data-i="${i}">${this['live_' + name](i)}</div>`; }
  get dirty() {
    // Eine bloß ausgewählte Kachel der ursprünglichen Anordnung ist noch keine Änderung.
    const g = this.cfg.grid, o = this.d.config.grid;
    if (!o.tiles.length && g.rows === o.rows && same(g.tiles, this.d.grid.tiles)) return !same({ ...this.cfg, grid: o }, this.d.config);
    return JSON.stringify(this.cfg) !== JSON.stringify(this.d.config);
  }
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
  def(k) { const t = this.setting('lang') ? this.T[k].en : this.T[k]; return (t.noreader && !this.has('reader') ? t.noreader : t.default); }
  text(k) { return this.cfg.texts[k] ?? this.def(k); }
  get ext() { return !!this.live.firmware.ext; }
  get wifi() { return !!this.live.firmware.wifi; }
  scenes() { return this.allScenes().filter(([k]) => this.has('reader') || !['learn', 'twofa'].includes(k)); }
  allScenes() {
    if (!this.wifi) return SCENES.filter(([k]) => !['update', 'pairing', 'nonet'].includes(k));
    return SCENES.map((s) => s[0] === 'setup2' ? [...s.slice(0, 3), 'Ersteinrichtung: WLAN verbunden'] : s);
  }
  // Funktionen ab 0.9.0 bleiben sichtbar, solange die Firmware noch unbekannt ist.
  get old() { return !!this.live.firmware.installed && !this.ext; }
  // Weitere Codes und Vorwahlen bleiben wie die übrigen Erweiterungen sichtbar, solange die Firmware unbekannt ist.
  get noCodes() { return !!this.live.firmware.installed && !this.live.firmware.codes; }
  needsCodes() { return this.noCodes ? `<p class="mut small">Benötigt die Firmware ${esc(this.live.firmware.codes_since)} auf dem Gerät.</p>` : ''; }
  get noPlus() { return !!this.live.firmware.installed && !this.live.firmware.plus; }
  needsPlus() { return this.noPlus ? `<p class="mut small">Benötigt die Firmware ${esc(this.live.firmware.plus_since)} auf dem Gerät.</p>` : ''; }
  lacks(k) { return (this.live.firmware.missing || []).includes(k); }
  nfcRow() { return this.lacks('nfc_hint') || !this.has('reader') ? '' : `<div class="row">${this.textField('NFC-Hinweis', 'nfc_hint')}<div class="grow">${this.settingRow(this.S.nfc_anim)}</div></div>`; }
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
    return Object.keys(this._hass.states).filter((id) => domains.includes(id.split('.')[0]) && !this.d.ports.includes(id) && (this._hass.entities?.[id]?.platform !== 'tuerpanel' || (this.hw.entities || []).includes(id)))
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
  chips(path, opts, raw) {
    const cur = this.get(path);
    return `<div class="chips">${opts.map(([v, l]) => `<button ${raw ? 'translate="no"' : ''} aria-pressed="${cur.includes(v)}" class="${cur.includes(v) ? 'on' : ''}" data-a="chip" data-p="${path}" data-v="${v}">${esc(l)}</button>`).join('')}</div>`;
  }
  actions(path) {
    const doms = [...new Set([...this.d.domains.toggle, ...this.d.domains.trigger])];
    const num = (label, q, v, min) => `<label class="f grow">${label}<input type="number" data-p="${q}" data-opt="1" min="${min}" max="3600" value="${v || (min ? 3 : '')}" placeholder="0"></label>`;
    return `<div>${this.get(path).map((a, i) => {
      const q = `${path}.${i}`, alarm = dom(a.entity) === ALARM;
      const ops = alarm ? ALARM_OPS : Object.fromEntries(Object.entries(OPS).filter(([k]) => k !== 'pulse' || this.d.domains.toggle.includes(dom(a.entity))));
      return `<div class="act"><div>${this.picker(`data-p="${q}.entity" data-re="1"`, a.entity, doms)}</div>
      <div><select class="op" data-p="${q}.op" data-re="1" aria-label="Aktion">${opts(Object.entries(ops), a.op)}</select>
      <button data-a="del" data-p="${path}" data-v="${i}" aria-label="Entfernen">✕</button></div>
      <div>${a.op === 'pulse' ? num('Impulsdauer (Sekunden)', q + '.seconds', a.seconds, 1) : ''}${num('Verzögerung davor (Sekunden)', q + '.delay', a.delay, 0)}${alarm ? this.secret(q + '.code') : ''}</div></div>`;
    }).join('')}
      <div>${this.picker(`data-add="${path}" data-kind="action"`, '', doms, 'Aktion hinzufügen …')}</div></div>`;
  }
  secret(path) { return `<label class="f grow">Code der Alarmanlage (falls nötig)<input type="password" autocomplete="new-password" maxlength="32" data-p="${path}" value="${esc(this.get(path) || '')}"></label>`; }
  // Eine Bedingung: Entität, erwarteter Zustand und bei Kalendern ein Filter für den Titel.
  rule(path, key, remove = '') {
    const r = this.get(path), id = r[key], d = dom(id), [on, off] = STATES[d] || ['ist eingeschaltet', 'ist ausgeschaltet'];
    return `<div class="act"><div>${this.picker(`data-p="${path}.${key}" data-re="1" aria-label="Bedingung"`, id, this.d.domains.condition)}</div>
      ${id ? `<div><select class="op" data-p="${path}.invert" data-b="1" aria-label="Erwarteter Zustand">${opts([[0, on], [1, off]], +r.invert)}</select>${remove}</div>` : ''}
      ${d === 'calendar' ? `<div><label class="f grow">Nur Termine, deren Titel diesen Text enthält<input data-p="${path}.title" maxlength="80" value="${esc(r.title)}" placeholder="Alle Termine"></label></div>` : ''}</div>`;
  }
  rules(path) {
    const u = this.get(path), n = (u.condition ? 1 : 0) + u.rules.length;
    return `<h3>Bedingungen</h3>${this.rule(path, 'condition')}${u.rules.map((_, k) => this.rule(`${path}.rules.${k}`, 'entity', `<button data-a="del" data-p="${path}.rules" data-v="${k}" aria-label="Entfernen">✕</button>`)).join('')}
      ${u.condition && u.rules.length < 8 ? this.picker(`data-add="${path}.rules" data-kind="rule"`, '', this.d.domains.condition, 'Weitere Bedingung hinzufügen …') : ''}
      ${n > 1 ? `<label class="f">Zutritt erlauben, wenn<select data-p="${path}.any" data-b="1">${opts([[0, 'alle Bedingungen erfüllt sind'], [1, 'mindestens eine Bedingung erfüllt ist']], +u.any)}</select></label>` : ''}`;
  }
  windows(path) {
    const list = this.get(path);
    return `${list.map((_, k) => `<div class="act"><div><b class="grow">Weiteres Zeitfenster</b><button data-a="del" data-p="${path}" data-v="${k}" aria-label="Entfernen">✕</button></div>
      ${this.chips(`${path}.${k}.days`, DAYS.map((d, n) => [n, d]))}<div>${this.field('Von', `${path}.${k}.start`, 'time')}${this.field('Bis', `${path}.${k}.end`, 'time')}</div></div>`).join('')}
      ${list.length ? '<p class="mut small">Der Zutritt ist in jedem dieser Zeitfenster erlaubt.</p>' : ''}
      ${list.length < 8 ? `<button data-a="addwin" data-p="${path}">+ Zeitfenster hinzufügen</button>` : ''}`;
  }
  period(path) { return `<div class="row">${this.field('Zugang gültig ab', path + '.since', 'date')}${this.field('Zugang gültig bis (einschließlich)', path + '.until', 'date')}</div>`; }
  chooseSw(path) {
    if (!this.prefixes().length) return '';
    return this.noPlus ? '' : this.sw('Auswahl nach der Anmeldung anzeigen', path + '.choose', 'Das Display zeigt Tasten für die erlaubten Zugänge. So lassen sich Vorwahlen auch mit einem Schlüssel nutzen.');
  }
  approveSw(path) {
    if (this.noPlus) return '';
    return this.sw('Zutritt nur nach Bestätigung', path + '.approve', 'Jemand muss den Zutritt am Handy oder hier in der Verwaltung freigeben.')
      + (this.get(path).approve && !this.cfg.access.approvers.length ? '<p class="warn small">Es ist noch kein Empfänger für Freigaben eingetragen. Bestätigen kannst du dann nur hier in der Verwaltung.</p><button data-a="tab" data-v="auto">Empfänger festlegen</button>' : '');
  }
  targetSel(label, path) {
    const cur = this.get(path).target;
    return `<label class="f">${label}<select data-p="${path}.target" data-n="1" data-re="1">${[-1, ...this.prefixes(), this.ownTarget].map((v) => `<option translate="no" value="${v}" ${cur === v ? 'selected' : ''}>${esc(this.targetName(v))}</option>`).join('')}</select></label>`;
  }
  notifies(path, domains = this.d.domains.notify, add = 'Empfänger hinzufügen …') {
    return `<div class="list">${this.get(path).map((e, i) => `<div><span class="grow" translate="no">${esc(this.name(e))}</span><button data-a="del" data-p="${path}" data-v="${i}" aria-label="Entfernen">✕</button></div>`).join('')}
      <div>${this.picker(`data-add="${path}"`, '', domains, add)}</div></div>`;
  }
  chanName(i) { const c = this.cfg.channels[i]; return c.label || (c.target ? this.name(c.target) : this.hwCoupled(i).map(([, k]) => this.hw.names[k]).find(Boolean) || `${this.setting('lang') ? 'Channel' : 'Kanal'} ${i + 1}`); }

  // ---------- Live-Bereiche ----------
  linkChip() {
    const [cls, label] = LINK[this.live.link.state] || LINK.offline;
    return `<span class="chip ${cls}" role="status"><i></i>${label}</span>`;
  }
  live_link() { return this.linkChip(); }
  live_offline() {
    const k = this.live.link;
    if (this.updating) return '';
    if (k.state === 'connecting') {
      return `<div class="note"><b>Das Gerät verbindet sich gerade.</b><br>
        <span class="small">Bis die Verbindung steht, bleiben PIN speichern, Schlüssel hinzufügen und andere Geräteaktionen gesperrt.</span></div>`;
    }
    if (k.state !== 'offline') return '';
    const when = (s) => new Date(s).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' });
    return `<div class="note"><div class="row between"><span class="grow"><b>Das Gerät ist seit ${when(k.since)} nicht verbunden.</b>${k.seen ? ` Letzte Nachricht: ${when(k.seen)}.` : ''}<br>
      <span class="small">Bis dahin bleiben PIN speichern, Schlüssel hinzufügen und andere Geräteaktionen gesperrt. Gespeicherte Einstellungen werden automatisch übertragen, sobald sich das Gerät wieder meldet.</span></span>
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
    ${this.hw.held ? '<div class="note"><div class="row between"><span class="grow">Deine eigenen Bauteile sind noch ausgeschaltet.</span><button data-a="tab" data-v="hardware">Zur Hardware</button></div></div>' : ''}
    ${st && st.calibrated && !this.has('reader') && !st.pin.some(Boolean) && !this.live.codes.length ? '<div class="note">Es ist noch kein Zugang eingerichtet. Lege unter „Benutzer“ eine Person an und hinterlege eine PIN.</div>' : ''}
    ${st && st.calibrated && this.has('reader') && !st.rfid.some(Boolean) && !st.pin.some(Boolean) && !this.live.codes.length ? '<div class="note">Es ist noch kein Zugang eingerichtet. Lege unter „Benutzer“ eine Person an und hinterlege einen Schlüssel oder eine PIN.</div>' : ''}
    ${fw.hotspot?.state === 'missing' ? '<div class="note">Das Hotspot-Passwort fehlt noch. Du kannst es festlegen, sobald das Gerät verbunden ist.</div>' : ''}
    ${l.sync.error ? `<div class="note">${esc(l.sync.error)}</div>` : ''}
    <div class="grid"><div class="card"><h2>Gerät</h2><div class="chips">${this.linkChip()}
      ${fw.board ? `<span class="chip">${esc(fw.board)}</span>` : ''}${fw.installed ? `<span class="chip">Firmware ${esc(fw.installed)}</span>` : l.version ? `<span class="chip">Protokollversion ${l.version}</span>` : ''}${st && this.has('pir') ? this.motionChip() : ''}
      ${st ? flag(st.calibrated, 'Touchscreen kalibriert', 'Touchscreen nicht kalibriert') + (this.has('reader') ? flag(st.reader, 'RFID-Lesegerät bereit', 'RFID-Lesegerät gestört') : '') + (st.locked ? flag(false, '', 'PIN-Eingabe gesperrt') : '') : ''}</div>
      <div class="row" style="margin-top:14px">${l.online ? '<button data-c="sync" data-m="Die Einstellungen werden abgeglichen.">Einstellungen abgleichen</button>' : ''}<button data-c="wake" ${off}>Display aufwecken</button><button data-c="status" ${off}>Status aktualisieren</button><button data-a="calibrate" ${off}>Touchscreen kalibrieren</button>${st?.locked ? '<button data-c="unblock" data-m="Die PIN-Sperre wurde aufgehoben.">PIN-Sperre aufheben</button>' : ''}</div></div>
    <div class="card"><h2>Klingel</h2><p>${!l.online ? '<span class="mut">Ohne Verbindung nicht verfügbar.</span>' : l.ringing ? '<span class="chip ok">Es klingelt gerade</span>' : '<span class="mut">Im Moment klingelt niemand.</span>'}</p>
      <div class="row"><button class="pri" data-c="coming" ${l.ringing ? '' : 'disabled'}>Zusagen</button><button data-c="decline" ${l.ringing ? '' : 'disabled'}>Absagen</button>${this.ext ? this.replies().map(([k, l2]) => `<button data-c="reply${k}" ${l.ringing ? '' : 'disabled'} translate="no">${esc(l2)}</button>`).join('') : ''}</div>
      ${this.has('audio') ? `<div style="margin-top:10px">${this.muteRow('mute_bell', 'Klingel am Gerät stumm')}</div>` : ''}</div></div>`;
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
  detail(e) { return [e.duress ? tr('Stiller Alarm') : '', e.two_factor ? `${e.tag} + PIN` : e.tag || e.code || METHOD[e.method], e.access, e.approved ? tr('bestätigt') : '', e.answer_text, e.type === 'failed' ? '' : e.reason_text, e.entity ? `${this.name(e.entity)}: ${e.error}` : ''].filter(Boolean).join(' · '); }
  live_approval() {
    const a = this.live.approval; if (!a) return '';
    return `<div class="note" role="alert"><div class="row between"><span class="grow"><b>Freigabe angefragt</b><br><span translate="no">${esc(a.name)}${a.access ? ' · ' + esc(a.access) : ''}</span></span>
      <span class="row"><button class="pri" data-c="approve">Freigeben</button><button data-c="refuse">Ablehnen</button></span></div></div>`;
  }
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
    const lines = [['Zeit', 'Ereignis', 'Benutzer', 'Platz', 'Anmeldung', 'Schlüssel', 'Grund', 'Code', 'Vorwahl'].map((h) => (EN && h === 'Benutzer' ? 'User' : EN && h === 'Schlüssel' ? 'Key' : tr(h))),
      ...rows.map((e) => [new Date(e.time).toLocaleString(LOCALE), tr(KIND[e.type]) || e.type, e.name, e.slot, this.how(e), e.tag, [e.reason_text, e.entity ? `${e.entity}: ${e.error}` : '', e.answer_text, e.duress ? tr('Stiller Alarm') : ''].filter(Boolean).join(' · '), e.code, e.access])];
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
  tagSig() { return this.live.tags.map((t) => t.id + ':' + t.owner).join() + '|' + this.live.codes.map((c) => c.id + ':' + c.owner).join(); }
  // ---------- Weitere Codes und Vorwahlen ----------
  get ownTarget() { return this.cfg.prefixes.length; }
  // Die 0 steht wie auf dem Tastenfeld am Ende.
  prefixes() { return [1, 2, 3, 4, 5, 6, 7, 8, 9, 0].filter((d) => this.cfg.prefixes[d].on); }
  prefixName(d) { return this.cfg.prefixes[d].name.trim() || tr(`Vorwahl ${d}`); }
  prefixChips(path) { return this.chips(path, this.prefixes().map((d) => [d, `${d} · ${this.prefixName(d)}`]), true); }
  codesOf(i) { return this.cfg.codes.map((c, k) => [c, k]).filter(([c]) => c.owner === +i + 1); }
  stored(k) { return this.live.codes.find((c) => c.id === +k + 1); }
  // Codes auf dem Gerät, zu denen die Verwaltung keinen passenden Eintrag kennt.
  orphans(i) { return this.live.codes.filter((c) => c.owner === +i + 1 && this.cfg.codes[c.id - 1].owner !== c.owner); }
  codeName(k) { return this.cfg.codes[k].name.trim() || tr(`Code ${k + 1}`); }
  targetName(t) { return t < 0 ? tr('Gewöhnlicher Zutritt') : t === this.ownTarget ? tr('Nur eigene Aktionen') : this.prefixName(t); }
  orphanRows(i) {
    return this.orphans(i).map((c) => `<div class="row between" style="padding:6px 0"><span>Code ${c.id} ohne Zuordnung</span><button class="danger" data-c="delete_code" data-v="${c.id}" data-m="Der Code wurde gelöscht.">Löschen</button></div>`).join('');
  }
  live_codemeta(k) {
    const c = this.cfg.codes[k], s = this.stored(k);
    const chip = !c.enabled ? '<span class="chip err">Gesperrt</span>' : s ? '<span class="chip ok">hinterlegt</span>' : this.live.status ? '<span class="chip">nicht hinterlegt</span>' : '';
    const what = c.duress ? '<span class="chip err">Stiller Alarm</span>' : `<span class="chip" translate="no">${esc(this.targetName(c.target))}</span>`;
    return `<span class="chips" style="margin:0">${what}${c.uses && !c.duress ? `<span class="chip">Noch ${c.uses} ${c.uses === 1 ? 'Zutritt' : 'Zutritte'}</span>` : ''}${c.approve && !c.duress ? '<span class="chip">Mit Bestätigung</span>' : ''}${chip}</span>`;
  }
  live_codelast(k) {
    const s = this.stored(k); if (!s) return '';
    return `<p class="mut small">${s.last ? 'zuletzt benutzt ' + new Date(s.last).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' }) : 'noch nicht benutzt'}</p>`;
  }
  codeCard(k) {
    const c = this.cfg.codes[k], p = `codes.${k}`, has = this.stored(k);
    return `<details class="code" data-code="${k}" ${this.openCodes.has(k) ? 'open' : ''}><summary><b translate="no" data-title="${k}">${esc(this.codeName(k))}</b><span data-live="codemeta" data-i="${k}">${this.live_codemeta(k)}</span></summary><div>
      ${this.field('Name des Codes', p + '.name', 'text', 'placeholder="z. B. Gartentor"')}
      <div class="row"><input id="cpin${k}" data-cpin="${k}" class="grow" style="width:auto" type="password" inputmode="numeric" maxlength="6" autocomplete="new-password" placeholder="${has ? 'Neue PIN (4 oder 6 Ziffern)' : 'PIN (4 oder 6 Ziffern)'}" aria-label="PIN für diesen Code"><button data-a="setcode" data-v="${k}">PIN speichern</button><button data-a="entercode" data-v="${k}">Am Gerät eingeben</button></div>
      ${this.L('hold')}
      <div class="note small" id="cwarn${k}" role="alert" hidden style="margin-top:10px">Eine 4-stellige PIN ist deutlich leichter zu erraten als eine 6-stellige. Es gibt nur 10.000 statt 1.000.000 Möglichkeiten. Verwende nach Möglichkeit 6 Ziffern.</div>
      ${this.L('codelast', k)}
      ${this.sw('Freigegeben', p + '.enabled')}
      ${this.sw('Stiller Alarmcode', p + '.duress', 'Verhält sich genau wie die persönliche PIN und warnt unbemerkt andere.')}
      ${c.duress ? `<h3>Warnung senden an</h3>${this.notifies(p + '.notify')}<h3>Stille Aktionen</h3>${this.actions(p + '.actions')}
      <p class="mut small">Die Warnung geht auch hinaus, wenn der Zutritt verweigert wird. Im Protokoll und im Zutrittsereignis ist der stille Alarm erkennbar.</p>` : `
      ${this.targetSel('Was dieser Code auslöst', p)}
      <h3>${c.target === this.ownTarget ? 'Aktionen ausführen' : 'Zusätzliche Aktionen'}</h3>${this.actions(p + '.actions')}
      ${this.prefixes().length ? `<h3>Erlaubte Vorwahlen</h3>${this.prefixChips(p + '.prefixes')}${this.chooseSw(p)}` : ''}
      ${this.sw('Anmeldung am Steuerungsmenü erlauben', p + '.menu', 'Es gelten die Kanäle dieses Benutzers.')}${this.approveSw(p)}
      <h3>Einschränkungen</h3><p class="mut small">Diese gelten zusätzlich zu den Zugangszeiten des Benutzers.</p>
      <div class="row">${this.field('Von', p + '.start', 'time')}${this.field('Bis', p + '.end', 'time')}</div>
      ${this.period(p)}
      ${this.field('Verbleibende Zutritte (0 = unbegrenzt)', p + '.uses', 'number', 'min="0" max="1000"')}
      <p class="mut small">Nach dem letzten Zutritt wird der Code gesperrt.</p>
      <h3>Benachrichtigung senden an</h3>${this.notifies(p + '.notify')}`}
      <button class="danger" data-a="delcode" data-v="${k}">Code löschen</button></div></details>`;
  }
  codeBox(i) {
    const list = this.codesOf(i), free = this.freeCode() >= 0;
    if (this.noCodes) return `<div class="card"><h2>Weitere Codes</h2>${this.needsCodes()}</div>`;
    return `<div class="card" data-tags><h2>Weitere Codes</h2><p class="mut small">Jeder weitere Code kann etwas anderes auslösen, etwa nur das Gartentor öffnen. Die persönlichen Aktionen dieses Benutzers führt er nicht aus.</p>
      ${this.cfg.users[i].twofa || this.cfg.access.twofa_all ? '<p class="warn small">Solange Schlüssel und PIN verlangt werden, funktionieren weitere Codes dieses Benutzers nicht.</p>' : ''}
      ${list.map(([, k]) => this.codeCard(k)).join('')}${this.orphanRows(i)}
      <button data-a="addcode" ${free ? '' : 'disabled'}>+ Code hinzufügen</button>${free ? '' : `<p class="mut small">Alle ${this.cfg.codes.length} Plätze für weitere Codes sind belegt.</p>`}</div>`;
  }
  freeCode() { return this.cfg.codes.findIndex((c, k) => !c.owner && !this.stored(k)); }
  userPrefixes(i) {
    const p = `users.${i}`;
    if (this.noCodes) return '';
    return `<h3>Zugänge</h3>${this.sw('Gewöhnlicher Zutritt', p + '.direct', 'Gilt für Schlüssel und die persönliche PIN ohne Vorwahl.')}
      ${this.prefixes().length ? `<h3>Erlaubte Vorwahlen</h3>${this.prefixChips(p + '.prefixes')}${this.chooseSw(p)}` : '<p class="mut small">Unter „Vorwahlen“ legst du weitere Zugänge an, die mit einer Ziffer vor der PIN gewählt werden.</p><button data-a="tab" data-v="prefixes">Vorwahlen öffnen</button>'}`;
  }
  v_prefixes() {
    if (this.noCodes) return `<div class="card"><h2>Vorwahlen</h2>${this.needsCodes()}</div>`;
    const list = this.prefixes(), free = list.length < this.cfg.prefixes.length;
    const users = this.cfg.users.map((u, i) => [u, i]).filter(([u]) => u.kind);
    const card = (d) => {
      const x = this.cfg.prefixes[d], p = `prefixes.${d}`;
      const pick = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0].filter((n) => n === d || !this.cfg.prefixes[n].on).map((n) => `<option value="${n}" ${n === d ? 'selected' : ''}>${n}</option>`).join('');
      return `<div class="card"><div class="row between"><span class="row"><span class="av digit">${d}</span><h2 style="margin:0" translate="no" data-ptitle="${d}">${esc(this.prefixName(d))}</h2></span><button class="danger" data-a="delprefix" data-v="${d}">Entfernen</button></div>
        <div class="row"><label class="f" style="width:90px">Ziffer<select data-digit="${d}">${pick}</select></label>${this.field('Name', p + '.name', 'text', 'placeholder="z. B. Gartentor"')}</div>
        ${this.sw('Freigegeben', p + '.enabled', 'Gesperrte Vorwahlen bleiben eingerichtet, lassen sich aber nicht nutzen.')}
        <h3>Aktionen ausführen</h3>${this.actions(p + '.actions')}
        <h3>Wer diese Vorwahl nutzen darf</h3>${users.length ? `<div class="chips">${users.map(([u, i]) => `<button translate="no" aria-pressed="${u.prefixes.includes(d)}" class="${u.prefixes.includes(d) ? 'on' : ''}" data-a="chip" data-p="users.${i}.prefixes" data-v="${d}">${esc(this.userName(u) || tr('Gast'))}</button>`).join('')}</div>
        ${users.length > 1 ? `<button class="link" data-a="allprefix" data-v="${d}">Alle auswählen</button>` : ''}` : '<p class="mut small">Lege zuerst unter „Benutzer“ eine Person an.</p>'}
        <p class="mut small">Für weitere Codes legst du das beim jeweiligen Code fest.</p>
        <h3>Bedingung</h3>${this.rule(p, 'condition')}
        ${this.trackRow('Ton bei Freigabe', `data-p="${p}.track" data-n="1"`, x.track, true)}</div>`;
    };
    return this.withPreview(`<div class="card"><h2>Vorwahlen</h2><p>Eine Ziffer vor der PIN wählt aus, was geöffnet wird. Ist die 2 das Gartentor, tippst du zuerst die 2 und direkt danach deine PIN.</p>
      <p class="mut small">Das Gerät erkennt die Vorwahl an der Länge der Eingabe. Die PIN ohne Vorwahl öffnet weiterhin den gewöhnlichen Zutritt. Eine Vorwahl führt nur ihre eigenen Aktionen aus und gibt das Freigabesignal des Geräts nicht aus.</p>
      ${this.settingRow(this.S.prefix_hint)}<button class="pri" data-a="addprefix" style="margin-top:8px" ${free ? '' : 'disabled'}>+ Vorwahl hinzufügen</button></div>${list.map(card).join('')}`);
  }
  movePrefix(from, to) {
    const swap = (l) => l.map((d) => (d === from ? to : d)).sort((a, b) => a - b);
    this.cfg.prefixes[to] = this.cfg.prefixes[from]; this.cfg.prefixes[from] = clone(this.d.empty_prefix);
    for (const x of [...this.cfg.users, ...this.cfg.codes, ...this.cfg.keys]) x.prefixes = swap(x.prefixes);
    for (const c of [...this.cfg.codes, ...this.cfg.keys]) if (c.target === from) c.target = to;
  }
  live_cred(i) {
    const st = this.live.status, n = this.tagsOf(i).length;
    const p = { missing: 'Konto oder Person nicht gefunden', inactive: 'Konto deaktiviert' }[this.live.problems[i]];
    return `<span class="chips">${st ? `${this.has('reader') ? `<span class="chip ${n ? 'ok' : ''}">${n} Schlüssel</span>` : ''}<span class="chip ${st.pin[i] ? 'ok' : ''}">PIN ${st.pin[i] ? '✓' : '–'}</span>` : ''}${this.codesOf(i).length ? `<span class="chip">${this.codesOf(i).length === 1 ? '1 weiterer Code' : this.codesOf(i).length + ' weitere Codes'}</span>` : ''}${this.cfg.users[i].twofa ? '<span class="chip">RFID + PIN</span>' : ''}${this.cfg.users[i].approve ? '<span class="chip">Mit Bestätigung</span>' : ''}${this.cfg.users[i].message ? '<span class="chip">Nachricht</span>' : ''}${this.limitText(i) ? `<span class="chip">${this.limitText(i)}</span>` : ''}${p ? `<span class="chip err">${p}</span>` : ''}</span>`;
  }
  limitText(i) {
    const l = this.live.limits[+i + 1]; if (!l) return '';
    return [l.uses ? `Noch ${l.uses} ${l.uses === 1 ? 'Zutritt' : 'Zutritte'}` : '', l.until ? `${l.uses ? 'bis' : 'Befristet bis'} ${new Date(l.until).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' })}` : ''].filter(Boolean).join(' ');
  }
  live_twowarn(i) {
    const u = this.cfg.users[i], st = this.live.status;
    const w = [];
    if (u.twofa && !this.has('reader')) w.push('Ohne Lesegerät ist so kein Zutritt möglich.');
    else if (u.twofa && st && (!st.pin[i] || !this.tagsOf(i).length)) w.push('Ohne hinterlegten Schlüssel und PIN ist kein Zutritt möglich.');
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
      <div class="meta">${withOwner ? `<b translate="no">${esc(this.owner(t.owner))}</b> · ` : ''}<span data-live="tagmeta" data-i="${t.id}">${this.live_tagmeta(t.id)}</span>${this.keyBox(t)}</div></div>`).join('')}</div>`;
  }
  keyBox(t) {
    const k = t.id - 1, x = this.cfg.keys[k], p = `keys.${k}`;
    const users = this.d.config.users.map((u, i) => i + 1).filter((s) => s === t.owner || this.d.config.users[s - 1].kind);
    return `<details class="code" data-code="${100 + k}" ${this.openCodes.has(100 + k) ? 'open' : ''}><summary><b>Zugang und Besitzer</b>${x.own ? `<span class="chip" translate="no">${esc(this.targetName(x.target))}</span>` : ''}</summary><div>
      ${this.needsPlus() || `${this.sw('Eigener Zugang für diesen Schlüssel', p + '.own', 'Ohne eigenen Zugang gilt, was für den Benutzer eingestellt ist.')}
      ${x.own ? `${this.targetSel('Was dieser Schlüssel auslöst', p)}<p class="mut small">Die persönlichen Aktionen des Benutzers führt dieser Schlüssel dann nicht aus.</p>
      <h3>${x.target === this.ownTarget ? 'Aktionen ausführen' : 'Zusätzliche Aktionen'}</h3>${this.actions(p + '.actions')}
      ${this.prefixes().length ? `<h3>Erlaubte Vorwahlen</h3>${this.prefixChips(p + '.prefixes')}${this.chooseSw(p)}` : ''}
      <h3>Benachrichtigung senden an</h3>${this.notifies(p + '.notify')}` : ''}
      ${users.length > 1 ? `<h3>Besitzer</h3><div class="row"><select id="move${t.id}" class="grow" style="width:auto" aria-label="Besitzer">${users.map((s) => `<option translate="no" value="${s}" ${s === t.owner ? 'selected' : ''}>${esc(this.owner(s))}</option>`).join('')}</select><button data-a="movetag" data-v="${t.id}">Übertragen</button></div>` : ''}`}</div></details>`;
  }
  keepRender() {
    const keep = ['#tagname', '#tagowner', '#pin', '#limn', '#limt', '#sndn', '#sndl', ...[...this.app.querySelectorAll('[data-cpin]')].map((x) => '#' + x.id)].map((s) => [s, this.app.querySelector(s)?.value]);
    this.render();
    this.app.querySelectorAll('[data-cpin]').forEach((x) => { const v = keep.find(([s]) => s === '#' + x.id)?.[1]; if (v) this.app.querySelector('#cwarn' + x.dataset.cpin).hidden = v.trim().length !== 4; });
    keep.forEach(([s, v]) => { const el = this.app.querySelector(s); if (el && v) el.value = v; });
    const w = this.app.querySelector('#pinwarn'), pin = this.app.querySelector('#pin'); if (w && pin) w.hidden = pin.value.trim().length !== 4;
  }
  live_chan(i) { return this.cfg.channels[i].mode === 'toggle' ? `<span class="chip ${this.live.channels[i] ? 'ok' : ''}">${this.live.channels[i] ? 'Ein' : 'Aus'}</span>` : ''; }

  // ---------- Ansichten ----------
  render() {
    this.app.querySelectorAll('details[data-code]').forEach((x) => (x.open ? this.openCodes.add(+x.dataset.code) : this.openCodes.delete(+x.dataset.code)));
    this.tagKey = this.tagSig(); this.hwKey = this.hwSig(); this.hsKey = this.hsSig(); this.stale = false;
    const locked = this.hsGate;
    if (!this.tabs().some(([k]) => k === this.tab)) this.tab = 'hardware';
    if (!this.scenes().some(([k]) => k === this.scene)) this.scene = 'home';
    this.app.querySelectorAll('details:not([data-q])').forEach((d) => (d.open ? this.open.add(d.dataset.g) : this.open.delete(d.dataset.g)));
    this.app.innerHTML = `<header><div class="bar"><button data-a="menu" ${this._narrow ? '' : 'hidden'} aria-label="Menü">☰</button><h1 translate="no">${esc(this.d.title)}</h1>
      ${this.list.length > 1 ? `<select data-a="term" style="width:auto">${this.list.map((t) => `<option value="${t.entry_id}" ${t.entry_id === this.id ? 'selected' : ''}>${esc(t.title)}</option>`).join('')}</select>` : ''}${DONATE}${this.L('link')}${this.L('sync')}</div>
      ${locked ? '' : `<nav>${this.tabs().filter(([k]) => k !== 'grid' || !this.old).map(([k, l]) => `<button data-a="tab" data-v="${k}" class="${k === this.tab ? 'on' : ''}">${l}</button>`).join('')}</nav>`}</header>
      <main>${locked ? `<div class="card hs" style="margin:20px auto"><h2>Hotspot-Passwort festlegen</h2><p class="mut">Fällt dein WLAN aus, öffnet das Türpanel ein eigenes WLAN, über das du die Verbindung neu einrichten kannst. Dieses Passwort schützt den Zugang und wird nicht auf dem Display angezeigt.</p><p class="mut">Bis du ein Passwort festlegst, bleibt dieses WLAN ausgeschaltet.</p>${this.hsForm(false)}</div>` : this.L('approval') + this.L('offline') + this['v_' + this.tab]()}</main><div id="save"></div>`;
    translate(this.app);
    this.gate(); if (!locked) { this.savebar(); this.preview(); }
  }
  tabs() { return TABS.filter(([k]) => (k !== 'tags' || this.has('reader') || this.live.tags.length) && (k !== 'sound' || this.has('audio'))); }
  savebar() {
    if (this.tab === 'hardware' && this.hwDirty() && !this.dirty) { put(this.app.querySelector('#save'), `<div class="savebar"><span>Geänderte Hardware</span><button data-a="hwdrop" ${this.hwBusy ? 'disabled' : ''}>Verwerfen</button><button class="pri" data-a="hwreview">Änderungen prüfen</button></div>`); return; }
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
      ${this.has('audio') ? `<label class="sw grow"><span>Ton abspielen</span><input type="checkbox" data-msg="sound" ${m.sound ? 'checked' : ''}></label>` : ''}</div>
      <div class="row"><button class="pri" data-a="sendmsg" ${this.sending ? 'disabled' : ''}>${this.sending ? 'Wird übertragen …' : 'Anzeigen'}</button><button data-c="hide" data-m="Die Nachricht wurde geschlossen.">Schließen</button></div>`}</div>`;
  }
  grantHint() {
    const names = (this.cfg.access.actions || []).map((a) => this.name(a.entity) || a.entity).filter(Boolean);
    const text = names.length
      ? `Dann führt das Türpanel aus: <span translate="no">${esc(names.join(', '))}</span>.`
      : 'Noch keine Aktion eingestellt. Wähle zum Beispiel dein Türschloss oder zum Testen eine Lampe.';
    return `<div class="card" style="margin-top:16px"><h2>Wenn der Code richtig ist</h2><p>${text}</p>
      <button class="pri" data-a="tab" data-v="auto">Was passieren soll einstellen</button></div>`;
  }
  v_home() { return `${this.L('home')}${this.grantHint()}<div class="card" style="margin-top:16px"><h2>Startseite</h2><div class="row">${this.textField('Titel (z. B. Familienname)', 'brand')}${this.textField('Untertitel', 'brand_sub')}</div>${this.nfcRow()}${this.old ? '' : this.layoutRow()}</div>${this.msgCard()}<div class="card" style="margin-top:16px"><h2>Letzte Ereignisse</h2>${this.L('recent')}</div>`; }

  v_users() {
    if (this.edit >= 0) return this.v_user();
    const st = this.live.status;
    const used = (i) => this.cfg.users[i].kind || st?.rfid[i] || st?.pin[i] || this.orphans(i).length;
    const free = this.cfg.users.findIndex((u, i) => !used(i));
    const count = this.cfg.users.filter((u) => u.kind).length;
    const orphans = this.cfg.users.map((u, i) => !u.kind && used(i) ? `<div class="card user empty" data-a="edit" data-v="${i}">Platz ${i + 1}: Zugangsdaten ohne Benutzer</div>` : '').join('');
    return `${count && !this.old && (this.has('reader') || this.cfg.access.twofa_all) ? `<div class="card">${this.sw('Schlüssel und PIN für alle verlangen', 'access.twofa_all', 'Gilt für den Zutritt aller Benutzer. Über den gleichnamigen Schalter kann eine Automation das zum Beispiel nachts einschalten.')}${this.has('reader') ? '' : '<p class="warn small">Ohne Lesegerät ist so kein Zutritt möglich.</p>'}</div>` : ''}
      <div class="usersbar"><div><h2>Benutzer</h2><p class="mut small" style="margin:4px 0 0">${count} von ${this.cfg.users.length} Benutzerplätzen belegt</p></div>
      <button class="pri" data-a="edit" data-v="${free}" ${free < 0 ? 'disabled' : ''}>+ Benutzer anlegen</button></div>
      ${count ? `<div class="grid">${this.cfg.users.map((u, i) => !u.kind ? '' : `<div class="card user" data-a="edit" data-v="${i}"><div class="row"><div class="av">${esc((this.shown(u)[0] || '?').toUpperCase())}</div>
        <div class="grow"><b translate="no">${esc(this.userName(u))}</b><div class="mut small">Platz ${i + 1} · ${{ user: 'Home-Assistant-Konto', person: 'Person', guest: 'Gast' }[u.kind]}</div></div>
        <span class="chip ${u.enabled ? 'ok' : 'err'}">${u.enabled ? 'Freigegeben' : 'Gesperrt'}</span></div>${this.L('cred', i)}
        <div class="mut small">${esc([u.days.length < 7 ? u.days.map((d) => tr(DAYS[d])).join(' ') : '', u.start ? `${u.start}–${u.end}` : '', u.windows.length ? `+${u.windows.length} Zeitfenster` : '', u.since ? `gültig ab ${new Date(u.since).toLocaleDateString(LOCALE)}` : '', u.until ? `gültig bis ${new Date(u.until).toLocaleDateString(LOCALE)}` : '', u.actions.length ? `${u.actions.length} ${u.actions.length === 1 ? 'Aktion' : 'Aktionen'}` : ''].filter(Boolean).join(' · ') || 'Keine zeitlichen Einschränkungen')}</div></div>`).join('')}</div>` : '<div class="card"><p class="mut">Noch niemand angelegt. Lege einen Benutzer an und hinterlege danach eine PIN oder einen Schlüssel.</p></div>'}
      ${orphans ? `<div class="grid" style="margin-top:16px">${orphans}</div>` : ''}`;
  }
  userTabs() {
    const tabs = [['person', 'Person'], ['access', 'Zugang'], ['rights', 'Rechte'], ['times', 'Zeiten'], ['grant', 'Was passiert']];
    if (!tabs.some(([k]) => k === this.userTab)) this.userTab = 'person';
    return `<div class="usertabs" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-a="usertab" data-v="${k}" class="${k === this.userTab ? 'on' : ''}" aria-selected="${k === this.userTab}">${l}</button>`).join('')}</div>`;
  }
  v_user() {
    const i = this.edit, u = this.cfg.users[i], p = `users.${i}`;
    const cur = u.kind === 'guest' ? 'guest' : u.kind ? `${u.kind}:${u.ref}` : '';
    const opt = (v, l) => `<option translate="no" value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(l)}</option>`;
    const accs = this.d.accounts.map((a) => opt('user:' + a.id, a.name + (a.admin ? ' (Admin)' : '') + (a.active ? '' : ' ' + tr('(deaktiviert)')))).join('');
    const pers = this.entities(['person']).map((id) => opt('person:' + id, this.name(id))).join('');
    const known = !cur || cur === 'guest' || this.d.accounts.some((a) => 'user:' + a.id === cur) || this._hass.states[u.ref];
    const head = `<div class="row between" style="margin-bottom:12px"><button data-a="back">← Zurück zur Benutzerliste</button>${u.kind ? '<button class="danger" data-a="rmuser">Benutzer entfernen</button>' : ''}</div>`;
    const who = `<label class="f">Wer nutzt diesen Platz?<select data-a="who"><option value="" disabled ${cur ? '' : 'selected'}>Bitte auswählen …</option>
      ${known ? '' : opt(cur, tr('Nicht mehr vorhanden'))}<optgroup label="Home-Assistant-Konten">${accs}</optgroup><optgroup label="Personen">${pers}</optgroup><optgroup label="Ohne Konto">${opt('guest', tr('Gast mit eigenem Namen'))}</optgroup></select></label>`;
    const keys = (extra = '') => !this.has('reader') ? '' : `<div class="card"><h2>RFID-Schlüssel</h2>${this.tagRows(this.tagsOf(i))}<div class="row" style="margin-top:10px"><input id="tagname" class="grow" style="width:auto" maxlength="40" placeholder="Name, z. B. Blauer Anhänger" aria-label="Name des neuen Schlüssels"><button data-a="cred" data-v="enroll">Schlüssel hinzufügen</button></div>${this.L('hold')}<p class="mut small">Ein geänderter Name wird gespeichert, sobald du das Feld verlässt.</p>${extra}</div>`;
    const pinCard = `<div class="card" data-tags><h2>PIN</h2>${this.L('credit', i)}<div class="row"><input id="pin" class="grow" style="width:auto" type="password" inputmode="numeric" maxlength="6" autocomplete="new-password" placeholder="Neue PIN (4 oder 6 Ziffern)" aria-label="Neue PIN"><button data-a="setpin">PIN speichern</button></div>
      ${this.L('hold')}
      <div class="note small" id="pinwarn" role="alert" hidden>Eine 4-stellige PIN ist deutlich leichter zu erraten als eine 6-stellige. Es gibt nur 10.000 statt 1.000.000 Möglichkeiten. Verwende nach Möglichkeit 6 Ziffern.</div>
      <p class="mut small">${this.wifi ? 'Die PIN bleibt nur auf dem Gerät. 6 Ziffern sind sicherer als 4.' : 'Die PIN bleibt nur auf dem Gerät. Über Zigbee ist die Eingabe direkt am Gerät sicherer, weil sie sonst im Verlauf von „Terminalantwort“ erscheinen kann.'}</p>
      ${u.kind && !u.twofa ? this.sw('Anmeldung mit PIN erlauben', p + '.pin') : ''}${this.orphanRows(i)}</div>`;
    if (!u.kind) return `<div class="useredit">${head}<div class="card"><h2>Neuer Benutzer</h2>${who}<p class="mut small">Wähle ein Konto, eine Person oder einen Gast. Danach kannst du PIN und Schlüssel hinterlegen.</p></div>${this.tagsOf(i).length ? keys() : ''}${pinCard}</div>`;
    const person = `<div class="card"><div class="userhead"><div class="av">${esc((this.shown(u)[0] || '?').toUpperCase())}</div><div class="grow"><h2 translate="no">${esc(this.userName(u))}</h2><div class="mut small">Platz ${i + 1} · ${{ user: 'Home-Assistant-Konto', person: 'Person', guest: 'Gast' }[u.kind]}</div></div><span class="chip ${u.enabled ? 'ok' : 'err'}">${u.enabled ? 'Freigegeben' : 'Gesperrt'}</span></div>
      ${who}
      <div class="row">${this.field(u.kind === 'guest' ? 'Name' : 'Anzeigename', p + '.name', 'text', `placeholder="${esc(u.kind === 'guest' ? 'z. B. Besuch' : this.userName(u).split(/\s+/)[0])}"`)}
      ${this.field('Persönliche Begrüßung', p + '.greeting', 'text', `placeholder="${esc(this.text('welcome'))}"`)}</div>
      ${this.sw('Freigegeben', p + '.enabled', 'Ist die Freigabe ausgeschaltet, wird der Zutritt verweigert.')}
      ${this.L('limit', i)}<details data-g="limit" style="margin-top:8px" ${this.open.has('limit') ? 'open' : ''}><summary style="font-size:14px">Befristet freigeben</summary>
      <div class="row"><label class="f grow">Anzahl der Zutritte (0 = unbegrenzt)<input id="limn" type="number" min="0" max="1000" value="1"></label>
      <label class="f grow">Dauer<select id="limt">${LIMITS.map(([m, l]) => `<option value="${m}">${l}</option>`).join('')}</select></label></div>
      <button data-a="limit">Jetzt freigeben</button></details></div>`;
    const access = `${keys(u.twofa ? '' : this.sw('Anmeldung mit RFID-Schlüssel erlauben', p + '.rfid'))}${pinCard}
      <div class="card"><h2>Wenn der Code richtig ist</h2>
      <p class="mut small">Was dann passiert, stellst du unter Automationen ein. Für diesen Benutzer kannst du unter „Was passiert“ noch etwas Zusätzliches festlegen.</p>
      <div class="row"><button class="pri" data-a="tab" data-v="auto">Was passieren soll einstellen</button><button data-a="usertab" data-v="grant">Nur für diesen Benutzer</button></div></div>
      ${this.codeBox(i)}`;
    const rights = `<div class="card"><h2>Berechtigungen</h2>${this.sw('Zutritt erlauben', p + '.access')}${this.userPrefixes(i)}${this.approveSw(p)}
      ${!this.has('reader') && !u.twofa ? '' : this.needs() || this.sw('Schlüssel und PIN verlangen', p + '.twofa', 'Nach dem Schlüssel fragt das Gerät die PIN ab.') + (u.twofa && !this.noPlus ? this.sw('Auch für das Steuerungsmenü verlangen', p + '.twofa_menu') : '') + this.L('twowarn', i)}
      <h3>Freigegebene Kanäle im Steuerungsmenü</h3>${this.chips(p + '.channels', this.usedChans().map((c) => [c + 1, this.chanName(c)]))}
      <p class="mut small">${this.setting('light_login') ? 'Nach der Anmeldung sieht dieser Benutzer nur die ausgewählten Kanäle.' : this.gridOn && this.shownTiles().some((t) => t.guard) ? 'Diese Auswahl gilt für die geschützten Kacheln auf der Startseite.' : 'Diese Auswahl gilt erst, wenn du unter „Steuerung“ die Anmeldung für das Menü einschaltest.'}</p></div>`;
    const times = `<div class="card"><h2>Zugangszeiten</h2><h3>Erlaubte Wochentage</h3>${this.chips(p + '.days', DAYS.map((d, n) => [n, d]))}
      <div class="row">${this.field('Von', p + '.start', 'time')}${this.field('Bis', p + '.end', 'time')}</div>
      ${this.windows(p + '.windows')}${this.period(p)}${this.rules(p)}
      <p class="mut small">Wird der Zutritt deshalb verweigert, zeigt das Gerät eine passende Meldung.</p>
      <button data-a="whytexts">Meldungen für Einschränkungen bearbeiten</button></div>`;
    const grant = `<div class="card"><h2>Wenn dieser Benutzer Zutritt erhält</h2>
      <p class="mut small">Das gilt nur für diesen Benutzer. Was bei jedem richtigen Code passiert, stellst du unter Automationen ein.</p>
      <button data-a="tab" data-v="auto" style="margin-bottom:8px">Was passieren soll einstellen</button>
      ${this.trackRow('Begrüßungston', `data-p="${p}.track" data-n="1"`, u.track, true)}${this.old ? '' : `<h3>Persönliche Nachricht</h3>${this.field('Erscheint nach der Begrüßung auf dem Display', p + '.message', 'text', 'placeholder="z. B. Bitte die Blumen gießen"')}${this.sw('Nur einmal anzeigen', p + '.message_once')}`}<h3>Zusätzliche Aktionen für diesen Benutzer</h3>${this.actions(p + '.actions')}<h3>Benachrichtigung senden an</h3>${this.notifies(p + '.notify')}</div>`;
    const body = { person, access, rights, times, grant }[this.userTab] || person;
    return `<div class="useredit">${head}${this.L('busy')}${this.userTabs()}${body}</div>`;
  }

  v_tags() {
    const users = this.d.config.users.map((u, i) => [u, i + 1]).filter(([u]) => u.kind);
    const list = [...this.live.tags].sort((a, b) => a.owner - b.owner || a.id - b.id);
    if (!this.has('reader')) return `<div class="note">Das Lesegerät ist unter Hardware ausgeschaltet.</div><div class="card"><h2>Alle Schlüssel (${list.length} von ${this.d.catalog.tags})</h2>${this.tagRows(list, true)}</div>`;
    return `${this.L('busy')}<div class="card">${this.L('ident')}</div>
      <div class="card"><h2>Alle Schlüssel (${list.length} von ${this.d.catalog.tags})</h2>${this.tagRows(list, true)}
      ${list.length ? '<p class="mut small">Ein geänderter Name wird gespeichert, sobald du das Feld verlässt.</p>' : ''}</div>
      <div class="card"><h2>Schlüssel hinzufügen</h2>${users.length ? `${this.L('busy', 'add')}<div class="row"><select id="tagowner" class="grow" style="width:auto" aria-label="Benutzer">${users.map(([, s]) => `<option translate="no" value="${s}">${esc(this.owner(s))}</option>`).join('')}</select>
      <input id="tagname" class="grow" style="width:auto" maxlength="40" placeholder="Name, z. B. Blauer Anhänger" aria-label="Name des neuen Schlüssels"><button data-a="cred" data-v="enroll">Schlüssel hinzufügen</button></div>${this.L('hold')}` : '<p class="mut">Lege zuerst unter „Benutzer“ eine Person an.</p>'}</div>`;
  }

  // Die ersten drei Kanäle gibt es immer, weitere erst, wenn sie gebraucht werden.
  usedChans() { return this.cfg.channels.map((c, i) => i).filter((i) => i < 3 || (!this.noPlus && (this.cfg.channels[i].visible || this.cfg.channels[i].target || this.cfg.grid.tiles.some((t) => t.channel === i + 1)))); }
  v_channels() {
    const used = this.usedChans(), free = this.cfg.channels.findIndex((_, i) => !used.includes(i));
    return this.withPreview(`<div class="card">${this.gridOn ? '<p class="mut small">Ob das Steuerungsmenü auf der Startseite erscheint, legst du im Raster fest.</p>' : this.settingRow(this.S.show_light)}${this.settingRow(this.S.light_login)}${this.settingRow(this.S.show_alloff)}
    <p class="mut small">Blendest du alle Kanäle aus, verschwindet die Licht-Taste ebenfalls.</p>
    ${this.noPlus ? '' : `<p class="mut small">Das Menü zeigt drei Kanäle pro Seite. Bis zu ${this.cfg.channels.length} Kanäle sind möglich.</p><button data-a="addchan" data-v="${free}" ${free < 0 ? 'disabled' : ''}>+ Kanal hinzufügen</button>`}</div>
    <div class="grid">${used.map((i) => { const c = this.cfg.channels[i], p = `channels.${i}`; return `<div class="card" id="chan${i}"><div class="row between"><h2>Kanal ${i + 1}</h2>${this.L('chan', i)}</div>${this.tileOf(i) ? `<p class="mut small">${this.tileOf(i).guard ? 'Liegt als geschützte Kachel auf der Startseite.' : 'Liegt als Kachel auf der Startseite.'}</p>` : ''}
      <label class="f">Funktion<select data-p="${p}.mode" data-r="1"><option value="toggle">Ein- und ausschalten</option><option value="trigger" ${c.mode === 'trigger' ? 'selected' : ''}>Einmalig auslösen (z. B. Szene oder Skript)</option></select></label>
      <label class="f">Gesteuertes Gerät${this.picker(`data-p="${p}.target" data-r="1"`, c.target, this.d.domains[c.mode])}</label>
      ${dom(c.target) === ALARM ? `<div class="row"><label class="f grow">Beim Einschalten scharf schalten<select data-p="${p}.arm">${opts(ARMS, c.arm)}</select></label>${this.secret(p + '.code')}</div>
      <p class="mut small">Ausschalten entschärft die Anlage. „Alles aus“ lässt sie unverändert.</p>${this.setting('light_login') || this.tileOf(i)?.guard ? '' : '<p class="warn small">Ohne Anmeldung für das Steuerungsmenü kann jeder am Gerät die Alarmanlage bedienen.</p>'}` : ''}
      ${this.hwCoupled(i).map(([x, k]) => `<p class="small"><span>Gekoppelter Ausgang:</span> <b translate="no">${esc(this.hwName(x, k, this.hw.names))}</b> <button class="link" data-a="tab" data-v="hardware">Hardware</button></p>`).join('')}
      ${this.field('Anzeigename', p + '.label', 'text', `placeholder="${esc(c.target ? this.name(c.target) : this.chanName(i))}"`)}
      <label class="f">Symbol<select data-p="${p}.icon" data-n="1">${this.d.catalog.icons.map((n, k) => `<option value="${k}" ${k === c.icon ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
      ${this.sw('Im Steuerungsmenü anzeigen', p + '.visible')}${c.mode === 'toggle' ? this.sw('Zustand synchronisieren', p + '.feedback', 'Das Menü zeigt an, ob das gesteuerte Gerät gerade eingeschaltet ist.') : ''}${i >= 3 ? `<button class="danger" data-a="delchan" data-v="${i}">Kanal entfernen</button>` : ''}</div>`; }).join('')}</div>`);
  }
  // ---------- Eigenes Raster ----------
  get noGrid() { return !!this.live.firmware.installed && !this.live.firmware.grid; }
  get gridOn() { return !this.noGrid && this.setting('layout') === this.d.grid.layout; }
  get maxRows() { return this.live.firmware.display === 28 ? 4 : 5; }
  get rows() { return Math.min(this.cfg.grid.rows, this.maxRows); }
  tiles() { return this.cfg.grid.tiles.length ? this.cfg.grid.tiles : this.d.grid.tiles; }
  ownTiles() { if (!this.cfg.grid.tiles.length) this.cfg.grid.tiles = clone(this.d.grid.tiles); return this.cfg.grid.tiles; }
  shownTiles() { return this.tiles().filter((t) => t.y + t.h <= this.rows); }
  tileOf(i) { return this.gridOn ? this.shownTiles().find((t) => t.kind === 'channel' && t.channel === i + 1) : null; }
  layoutRow() {
    return this.settingRow(this.S.layout) + (this.noGrid ? (this.old ? '' : `<p class="mut small">Für ein eigenes Raster braucht das Gerät die Firmware ${esc(this.live.firmware.grid_since)}.</p>`)
      : this.gridOn && this.tab !== 'grid' ? '<button data-a="tab" data-v="grid" style="margin:4px 0 8px">Raster bearbeiten</button>' : '');
  }
  tileName(t) {
    if (t.kind === 'channel') return this.chanName(t.channel - 1);
    if (t.kind === 'sensor') return t.label || this.name(t.entity);
    if (t.kind === 'info') return [1, 2, 4].filter((b) => (t.parts || 7) & b).map((b) => tr({ 1: 'Uhrzeit', 2: 'Datum', 4: 'Wetter' }[b])).join(' · ');
    return tr(TILE_KINDS[t.kind]);
  }
  tileKind(t) { return t.kind === 'channel' ? (this.cfg.channels[t.channel - 1].mode === 'trigger' ? 'Aktion' : 'Schalter') : t.kind === 'sensor' ? 'Wert' : TILE_KINDS[t.kind]; }
  risky(id) {
    const d = dom(id), cls = this._hass.states[id]?.attributes.device_class;
    return ['lock', ALARM, 'siren'].includes(d) || (d === 'cover' && ['garage', 'gate', 'door'].includes(cls));
  }
  guessIcon(id) {
    const d = dom(id), cls = this._hass.states[id]?.attributes.device_class;
    if (d === 'cover') return cls === 'garage' ? 3 : cls === 'gate' || cls === 'door' ? 2 : 8;
    return { light: 0, lock: 7, [ALARM]: 7, siren: 7, fan: 6, media_player: 5, scene: 4, script: 9, button: 9, input_button: 9, automation: 9 }[d] ?? 1;
  }
  // Maße wie in der Firmware, in Einheiten bei 240 Einheiten Breite.
  rowMini(y, list = this.shownTiles()) {
    let any = false;
    for (const t of list) {
      if (y < t.y || y >= t.y + t.h) continue;
      any = true;
      if (!t.mini) return false;
    }
    return any;
  }
  rowH(y, list = this.shownTiles()) {
    if (this.rowMini(y, list)) return 34;
    const H = this.live.firmware.display === 28 ? 320 : 360, n = this.rows;
    let mini = 0;
    for (let i = 0; i < n; i++) mini += this.rowMini(i, list);
    const normal = n - mini;
    return normal ? Math.floor((H - 38 - 8 - (n - 1) * 6 - mini * 34) / normal) : 34;
  }
  rowTop(y, list = this.shownTiles()) {
    let top = 8;
    for (let i = 0; i < y; i++) top += this.rowH(i, list) + 6;
    return top;
  }
  box(t, list = this.shownTiles()) {
    const H = this.live.firmware.display === 28 ? 320 : 360, pc = (v, of) => (v * 100 / of).toFixed(3) + '%';
    let top = this.rowTop(t.y, list), h = 0;
    for (let j = 0; j < t.h; j++) h += this.rowH(t.y + j, list) + (j ? 6 : 0);
    if (t.mini) { top += Math.floor((h - 34) / 2); h = 34; }
    return `left:${pc(10 + t.x * 113, 240)};top:${pc(top, H)};width:${pc(t.w * 113 - 6, 240)};height:${pc(h, H)}`;
  }
  // Setzt Kachel i an eine neue Stelle oder ändert ihre Größe. Verdrängte Kacheln weichen aus.
  arrange(i, x, y, w, h, rows = this.rows) {
    const list = this.tiles(), me = list[i], out = list.map((t) => ({ ...t }));
    if (x < 0 || y < 0 || x + w > 2 || y + h > rows) return null;
    Object.assign(out[i], { x, y, w, h });
    const hit = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    const moved = out.filter((t, k) => k !== i && hit(t, out[i])).sort((a, b) => b.w * b.h - a.w * a.h);
    const fixed = out.filter((t) => !moved.includes(t));
    for (const t of moved) {
      let best = null;
      for (let cy = 0; cy + t.h <= rows; cy++) for (let cx = 0; cx + t.w <= 2; cx++) {
        const c = { x: cx, y: cy, w: t.w, h: t.h };
        if (fixed.some((o) => hit(o, c))) continue;
        // Bevorzugt in den frei gewordenen Bereich, sonst möglichst nah.
        const cost = (hit(c, me) ? 0 : 100) + Math.abs(cx - t.x) + Math.abs(cy - t.y);
        if (!best || cost < best.cost) best = { ...c, cost };
      }
      if (!best) return null;
      Object.assign(t, { x: best.x, y: best.y }); fixed.push(t);
    }
    return out;
  }
  resized(i, w, h) {
    const t = this.tiles()[i];
    for (const y of [t.y, t.y - (h - 1), t.y - 1]) for (const x of [t.x, t.x - (w - 1)]) {
      const r = this.arrange(i, x, y, w, h);
      if (r) return r;
    }
    return null;
  }
  freeCell() {
    const at = this.cell;
    const free = (x, y) => y < this.rows && !this.tiles().some((t) => x >= t.x && x < t.x + t.w && y >= t.y && y < t.y + t.h);
    if (at && free(at[0], at[1])) return at;
    for (let y = 0; y < this.rows; y++) for (let x = 0; x < 2; x++) if (free(x, y)) return [x, y];
    return null;
  }
  // Ist alles belegt, gibt eine größere Kachel ein Feld ab. Der Titel kommt zuletzt dran.
  makeRoom() {
    const list = this.tiles();
    const big = list.map((t, i) => i).filter((i) => list[i].w * list[i].h > 1 && list[i].y + list[i].h <= this.rows)
      .sort((a, b) => (list[a].kind === 'title') - (list[b].kind === 'title') || list[b].w * list[b].h - list[a].w * list[a].h || list[b].h - list[a].h || b - a);
    if (!big.length) return null;
    const out = clone(list), t = out[big[0]];
    if (t.h > 1) { t.h = 1; return { list: out, at: [t.x, t.y + 1] }; }
    t.w = 1; return { list: out, at: [t.x + 1, t.y] };
  }
  overlay() {
    const list = this.tiles(), at = this.sel < 0 ? this.freeCell() : null;
    let html = '';
    for (let y = 0; y < this.rows; y++) for (let x = 0; x < 2; x++) {
      if (list.some((t) => x >= t.x && x < t.x + t.w && y >= t.y && y < t.y + t.h)) continue;
      const on = at && this.cell && at[0] === x && at[1] === y;
      html += `<button class="cell ${on ? 'on' : ''}" style="${this.box({ x, y, w: 1, h: 1 })}" data-a="gcell" data-v="${y * 2 + x}" aria-label="Freies Feld">+</button>`;
    }
    return html + list.map((t, i) => t.y + t.h > this.rows ? '' : `<button class="tile ${i === this.sel ? 'on' : ''}" style="${this.box(t)}${t.round ? ';border-radius:999px' : ''}" data-tile="${i}" aria-pressed="${i === this.sel}" aria-label="${esc(this.tileName(t))}"></button>`).join('') + '<div class="ghost" hidden></div>';
  }
  usedEntities() { return this.tiles().filter((t) => t.kind === 'channel' || t.kind === 'sensor').length; }
  // Kanal für eine neue Kachel: ein vorhandener mit demselben Gerät oder ein freier.
  chanFor(id, mode, except = -1) {
    const taken = (i) => this.tiles().some((t, k) => k !== except && t.kind === 'channel' && t.channel === i + 1);
    const same = this.cfg.channels.findIndex((c) => c.target === id && (c.mode === mode || c.mode === 'toggle' || mode === 'toggle'));
    if (same >= 0) return taken(same) ? -2 : same;
    return this.cfg.channels.findIndex((c, i) => !c.target && !taken(i) && !this.hwCoupled(i).length && (i >= 3 ? !c.visible : true));
  }
  dropChan(i) {
    const c = this.cfg.channels[i];
    // Kanäle, die nur für das Raster angelegt wurden, werden wieder frei.
    if (!c.visible && i >= 3) this.cfg.channels[i] = { target: '', label: '', visible: false, icon: 0, mode: 'toggle', feedback: true, arm: 'away', code: '' };
  }
  bindChan(id, mode, except = -1) {
    const i = this.chanFor(id, mode, except);
    if (i === -2) { this.toast('Dieses Gerät liegt schon im Raster.', true); return -1; }
    if (i < 0) { this.toast('Alle Kanäle sind belegt. Entferne zuerst einen Kanal unter „Steuerung“.', true); return -1; }
    const c = this.cfg.channels[i];
    if (!c.target) Object.assign(c, { target: id, mode, label: '', icon: this.guessIcon(id), feedback: true, arm: 'away', code: '' });
    return i;
  }
  addTile(kind, id = '') {
    const room = this.freeCell() ? null : this.makeRoom(), at = room ? room.at : this.freeCell();
    if (!at) return this.toast('Im Raster ist kein Feld mehr frei.', true);
    const t = { kind, x: at[0], y: at[1], w: 1, h: 1, accent: kind === 'pin', round: false, mini: false, channel: 0, guard: false, entity: '', label: '', parts: kind === 'info' ? 7 : 0 };
    if (kind === 'chan') Object.assign(t, { kind: 'channel', channel: +id + 1, guard: !!this.setting('light_login') });
    else if (kind === 'toggle' || kind === 'trigger') {
      const i = this.bindChan(id, kind); if (i < 0) return this.render();
      Object.assign(t, { kind: 'channel', channel: i + 1, guard: this.risky(id) || !!this.setting('light_login') });
    } else if (kind === 'sensor') t.entity = id;
    else if (kind === 'weather' && !this.cfg.weather) this.cfg.weather = this.entities(['weather'])[0] || '';
    if (kind === 'info' && !this.cfg.weather) this.cfg.weather = this.entities(['weather'])[0] || '';
    if (room) this.place(room.list);
    const list = this.ownTiles();
    list.push(t); this.sel = list.length - 1; this.cell = null;
    this.render();
  }
  // Kanäle, die ohne Entität einen Ausgang am Board schalten.
  coupledPick() {
    const list = [0, 1, 2].filter((i) => !this.cfg.channels[i].target && this.hwCoupled(i).length && !this.tiles().some((t) => t.channel === i + 1));
    return list.length ? `<label class="f">Gekoppelter Ausgang<select data-gadd="chan"><option value="">Bitte auswählen …</option>${list.map((i) => `<option translate="no" value="${i}">${esc(this.chanName(i))}</option>`).join('')}</select></label>` : '';
  }
  addCard() {
    const room = !this.freeCell() && this.makeRoom(), at = this.freeCell() || room, full = this.usedEntities() >= this.d.grid.entities;
    const kinds = this.d.grid.kinds.filter((k) => (k !== 'info' || this.live.firmware.info) && (k === 'info' || !this.tiles().some((t) => t.kind === k)));
    const pick = (label, kind, doms) => `<label class="f">${label}${this.picker(`data-gadd="${kind}"`, '', doms, 'Bitte auswählen …')}</label>`;
    return `<div class="card" id="gadd"><h2>Kachel hinzufügen</h2>${!at ? '<p class="mut">Im Raster ist kein Feld mehr frei. Entferne eine Kachel oder verkleinere eine.</p>' : `
      ${room ? '<p class="mut small">Für die nächste Kachel wird eine größere Kachel verkleinert.</p>' : ''}      ${full ? `<p class="mut">Alle ${this.d.grid.entities} Kacheln für Geräte und Werte sind belegt.</p>` : pick('Gerät schalten', 'toggle', this.d.domains.toggle) + pick('Aktion auslösen', 'trigger', this.d.domains.trigger) + this.coupledPick() + pick('Wert anzeigen', 'sensor', this.d.domains.sensor)}
      ${kinds.length ? `<h3>Funktionen des Türpanels</h3><div class="chips">${kinds.map((k) => `<button data-a="gadd" data-v="${k}">+ ${TILE_KINDS[k]}</button>`).join('')}</div>` : ''}`}</div>`;
  }
  tileCard() {
    const i = this.sel, t = this.tiles()[i], p = `grid.tiles.${i}`;
    let body = '';
    if (t.kind === 'channel') {
      const c = this.cfg.channels[t.channel - 1], q = `channels.${t.channel - 1}`;
      const nobody = t.guard && !this.cfg.users.some((u) => u.kind && u.enabled && u.channels.includes(t.channel));
      body = this.hwCoupled(t.channel - 1).map(([x, k]) => `<p class="small"><span>Gekoppelter Ausgang:</span> <b translate="no">${esc(this.hwName(x, k, this.hw.names))}</b></p>`).join('') + `<label class="f">Gesteuertes Gerät${this.picker('data-gset="target"', c.target, this.d.domains[c.mode])}</label>
        ${this.field('Anzeigename', q + '.label', 'text', `data-raw placeholder="${esc(c.target ? this.name(c.target) : this.chanName(t.channel - 1))}"`)}
        <label class="f">Symbol<select data-p="${q}.icon" data-n="1">${this.d.catalog.icons.map((n, k) => `<option value="${k}" ${k === c.icon ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
        ${dom(c.target) === ALARM ? `<div class="row"><label class="f grow">Beim Einschalten scharf schalten<select data-p="${q}.arm">${opts(ARMS, c.arm)}</select></label>${this.secret(q + '.code')}</div>` : ''}
        ${this.sw('PIN oder Schlüssel verlangen', p + '.guard', 'Bedienen darf nur, wer diesen Kanal in seinen Berechtigungen freigegeben hat. Das gilt auch im Steuerungsmenü.')}
        ${nobody ? '<p class="warn small">Bisher darf kein Benutzer diesen Kanal bedienen.</p>' : ''}
        ${!t.guard && this.risky(c.target) ? '<p class="warn small">Ohne Schutz kann jeder am Gerät diese Kachel bedienen.</p>' : ''}
        ${this.sw('Auch im Steuerungsmenü anzeigen', q + '.visible')}`;
    } else if (t.kind === 'sensor') {
      body = `<label class="f">Entität${this.picker('data-gset="entity"', t.entity, this.d.domains.sensor)}</label>
        ${this.field('Anzeigename', p + '.label', 'text', `data-raw placeholder="${esc(this.name(t.entity))}"`)}
        ${this.wifi ? '' : '<p class="mut small">Über Zigbee wird ein Messwert höchstens einmal pro Minute aktualisiert.</p>'}`;
    } else if (t.kind === 'title') body = `<div class="row">${this.textField('Titel', 'brand')}${this.textField('Untertitel', 'brand_sub')}</div>`;
    else if (t.kind === 'weather') body = `<label class="f">Wetter anzeigen${this.picker('data-p="weather"', this.cfg.weather, ['weather'], 'Kein Wetter')}</label>`;
    else if (t.kind === 'clock') body = '<p class="mut">Die Uhrzeit kommt aus Home Assistant.</p>';
    else if (t.kind === 'info') {
      const parts = t.parts || 7;
      body = `<p class="mut small">Wähle aus, was die Kachel zeigt.</p>${[[1, 'Uhrzeit'], [2, 'Datum'], [4, 'Wetter']].map(([b, l]) =>
        `<label class="sw"><span>${l}</span><input type="checkbox" data-gpart="${b}" ${parts & b ? 'checked' : ''} ${parts === b ? 'disabled' : ''}></label>`).join('')}
        ${parts & 4 ? `<label class="f">Wetter anzeigen${this.picker('data-p="weather"', this.cfg.weather, ['weather'], 'Kein Wetter')}</label>` : ''}
        <p class="mut small">Uhrzeit und Datum kommen aus Home Assistant.</p>
        ${this.live.firmware.info ? '' : `<p class="warn small">Für diese Kachel braucht das Gerät die Firmware ${esc(this.live.firmware.info_since)}.</p>`}`;
    } else {
      body = this.textField('Beschriftung', { pin: 'btn_pin', menu: 'btn_light', bell: 'btn_bell' }[t.kind]);
      if (t.kind === 'menu') body += this.settingRow(this.S.light_login) + (this.cfg.channels.some((c) => c.visible) ? '' : '<p class="warn small">Die Kachel bleibt ausgeblendet, solange kein Kanal im Steuerungsmenü sichtbar ist.</p>');
    }
    const sizes = [['m1', 1, 1, 'Winzig'], ['m2', 2, 1, 'Winzig breit'], [1, 1, 'Klein'], [2, 1, 'Breit'], [1, 2, 'Hoch'], [2, 2, 'Groß']]
      .filter(([v]) => typeof v !== 'string' || ['clock', 'weather', 'info'].includes(t.kind));
    return `<div class="card" id="gtile"><div class="row between"><h2 style="margin:0"><span translate="no" id="gname">${esc(this.tileName(t))}</span></h2><span class="chip">${this.tileKind(t)}</span></div>
      <h3>Größe</h3><div class="chips">${sizes.map(([a, b, c, d]) => { const mini = typeof a === 'string', w = mini ? b : a, h = mini ? c : b, l = mini ? d : c, on = !!t.mini === mini && t.w === w && t.h === h; return `<button data-a="gsize" data-v="${mini ? a : '' + w + h}" class="${on ? 'on' : ''}" aria-pressed="${on}" ${on || this.resized(i, w, h) ? '' : 'disabled'}>${l}</button>`; }).join('')}</div>
      ${['clock', 'weather', 'info'].includes(t.kind) ? '<p class="mut small">Winzig zeigt die Angabe in einer schmalen Leiste, so klein wie auf der klassischen Startseite.</p>' : ''}
      ${body}${this.sw('Rund', p + '.round', 'Ein Feld wird zum Kreis, breite und hohe Kacheln zu einer Kapselform.')}${this.lacks('round0') ? '<p class="warn small">Für runde Kacheln braucht das Gerät die Firmware 0.18.0.</p>' : ''}${t.mini && this.lacks('mini0') ? '<p class="warn small">Für winzige Kacheln braucht das Gerät die Firmware 0.19.0.</p>' : ''}${t.kind === 'title' ? '' : this.sw('In Akzentfarbe hervorheben', p + '.accent')}
      <div class="row between" style="margin-top:12px"><button data-a="gsel" data-v="-1">+ Weitere Kachel</button><button class="danger" data-a="gdel" ${this.tiles().length < 2 ? 'disabled' : ''}>Kachel entfernen</button></div></div>`;
  }
  v_grid() {
    const head = `<div class="card">${this.layoutRow()}</div>`;
    if (!this.gridOn) return head + `<div class="card"><h2>Eigenes Raster</h2><p class="mut">Stelle dir die Startseite aus Kacheln zusammen: Geräte direkt schalten, Aktionen auslösen und Werte anzeigen.</p>${this.noGrid ? '' : '<button class="pri" data-a="gon">Eigenes Raster verwenden</button>'}</div>`;
    if (this.sel >= this.tiles().length) this.sel = -1;
    if (this.sel >= 0) this.ownTiles();
    const lost = this.tiles().length - this.shownTiles().length;
    const mode = (v, l) => `<button data-a="gmode" data-v="${v}" class="${+this.trying === v ? 'on' : ''}" aria-pressed="${+this.trying === v}">${l}</button>`;
    return `<div class="gwrap"><div class="gleft">
      <div class="chips" style="justify-content:center;margin-bottom:16px">${mode(0, 'Anordnen')}${mode(1, 'Ausprobieren')}</div>
      <div class="stage"><div id="pv"></div>${this.trying ? '' : `<div class="over">${this.overlay()}</div>`}</div>
      <p class="mut small" id="pvmsg" style="text-align:center"></p>
      ${this.trying ? `<label class="f">Ergebnis beim Ausprobieren<select data-a="verdict">${VERDICTS.map(([k, l]) => `<option value="${k}" ${k === this.verdict ? 'selected' : ''}>${l}</option>`).join('')}</select></label><div class="pvbar" id="pvbar">${this.pvBar()}</div><p class="mut small">Hier wird nichts wirklich geschaltet.</p>`
        : '<p class="mut small" style="text-align:center">Ziehe eine Kachel an ihren Platz oder wähle sie zum Bearbeiten aus. Mit der Tastatur verschieben die Pfeiltasten.</p>'}
      </div><div>${this.sel >= 0 ? this.tileCard() : this.addCard()}
      <div class="card"><h2>Raster</h2>${this.layoutRow()}
      ${this.maxRows > 4 ? `<label class="f">Zeilen<select data-gset="rows">${opts([[4, '4 Zeilen'], [5, '5 Zeilen']], this.rows)}</select></label>` : ''}
      ${lost ? '<p class="warn small">Einige Kacheln passen nicht auf dieses Display und werden nicht angezeigt.</p><button data-a="gfit">Diese Kacheln entfernen</button>' : ''}
      ${this.settingRow(this.S.show_sky)}${this.nfcRow()}
      ${this.shownTiles().some((t) => t.kind === 'pin') ? '' : `<p class="warn small">${this.has('reader') ? 'Ohne PIN-Taste ist der Zutritt nur noch mit einem Schlüssel möglich.' : 'Ohne PIN-Taste und ohne RFID-Leser ist kein Zutritt möglich.'}</p>`}
      <p class="mut small">${this.usedEntities()} von ${this.d.grid.entities} Kacheln für Geräte und Werte belegt</p>
      <button data-a="greset">Anordnung zurücksetzen</button></div></div></div>`;
  }
  place(list) { if (list) this.cfg.grid.tiles = list; }
  select(i) {
    if (i >= 0) this.ownTiles();
    this.sel = i; this.cell = null;
  }
  gridClick(a, v) {
    switch (a) {
      case 'gon': this.setSetting('layout', this.d.grid.layout); break;
      case 'gmode': this.trying = v === '1'; break;
      case 'gsel': this.select(+v); break;
      case 'gcell': this.sel = -1; this.cell = [v % 2, Math.floor(v / 2)]; this.render(); this.app.querySelector('#gadd select, #gadd button')?.focus(); return;
      case 'gadd': return this.addTile(v);
      case 'gsize': {
        const mini = v[0] === 'm', w = mini ? +v[1] : +v[0], h = mini ? 1 : +v[1], list = this.resized(this.sel, w, h);
        if (list) { list[this.sel].mini = mini; list[this.sel].h = h; this.place(list); }
        break;
      }
      case 'gdel': { const [t] = this.ownTiles().splice(this.sel, 1); if (t.kind === 'channel') this.dropChan(t.channel - 1); this.sel = -1; break; }
      case 'gfit': case 'greset': {
        if (a === 'greset' && !ask('Möchtest du alle Kacheln durch die ursprüngliche Anordnung ersetzen?')) return;
        const keep = a === 'gfit' ? this.shownTiles() : [];
        for (const t of this.tiles()) if (t.kind === 'channel' && !keep.includes(t)) this.dropChan(t.channel - 1);
        this.cfg.grid = { rows: a === 'gfit' ? this.rows : this.cfg.grid.rows, tiles: a === 'gfit' ? keep : clone(this.d.grid.tiles) };
        this.sel = -1; break;
      }
    }
    this.render();
  }
  gridSet(what, v) {
    if (what === 'rows') {
      const rows = +v, list = clone(this.tiles());
      if (rows < this.rows) {
        const out = list.filter((t) => t.y + t.h > rows), keep = list.filter((t) => !out.includes(t));
        for (const t of out) {
          let spot = null;
          for (let y = 0; !spot && y + t.h <= rows; y++) for (let x = 0; !spot && x + t.w <= 2; x++)
            if (!keep.some((o) => x < o.x + o.w && o.x < x + t.w && y < o.y + o.h && o.y < y + t.h)) spot = { x, y };
          if (!spot) { this.toast('Dafür liegen zu viele Kacheln im Raster. Entferne oder verkleinere zuerst eine.', true); return this.render(); }
          keep.push(Object.assign(t, spot));
        }
        if (out.length) this.cfg.grid.tiles = list;
      }
      this.cfg.grid.rows = rows;
    } else if (v) {
      const t = this.ownTiles()[this.sel];
      if (what === 'entity') Object.assign(t, { entity: v, label: '' });
      else {
        const old = t.channel - 1, c = this.cfg.channels[old];
        const other = this.cfg.channels.findIndex((o, k) => k !== old && o.target === v && (o.mode === c.mode || o.mode === 'toggle' || c.mode === 'toggle'));
        if (other >= 0) {
          if (this.bindChan(v, c.mode, this.sel) < 0) return this.render();
          this.dropChan(old); t.channel = other + 1;
        } else Object.assign(c, { target: v, label: '', icon: this.guessIcon(v), arm: 'away', code: '' });
        t.guard = this.risky(v) || !!this.setting('light_login');
      }
    }
    this.render();
  }
  // Ziehen mit Maus und Finger.
  dragStart(e) {
    const el = e.target.closest?.('[data-tile]');
    if (!el || e.button > 0) return;
    const i = +el.dataset.tile, t = this.tiles()[i], over = el.parentNode, r = over.getBoundingClientRect(), ghost = over.querySelector('.ghost');
    const H = this.live.firmware.display === 28 ? 320 : 360, kx = 240 / r.width, ky = H / r.height;
    const drag = this.drag = { moved: false, list: null };
    el.setPointerCapture(e.pointerId);
    const move = (ev) => {
      const dx = ev.clientX - e.clientX, dy = ev.clientY - e.clientY;
      if (!drag.moved && Math.hypot(dx, dy) < 6) return;
      drag.moved = true; el.classList.add('drag');
      el.style.transform = `translate(${dx}px,${dy}px)`;
      const x = Math.max(0, Math.min(2 - t.w, t.x + Math.round(dx * kx / 113)));
      const want = this.rowTop(t.y) + dy * ky;
      let y = t.y, best = 1e9;
      for (let row = 0; row <= this.rows - t.h; row++) { const d = Math.abs(this.rowTop(row) - want); if (d < best) { best = d; y = row; } }
      drag.list = x === t.x && y === t.y ? null : this.arrange(i, x, y, t.w, t.h);
      ghost.hidden = false; ghost.style.cssText = this.box({ ...t, x, y }, drag.list || this.shownTiles());
      ghost.classList.toggle('bad', !drag.list && (x !== t.x || y !== t.y));
      if (drag.at !== x * 10 + y) { drag.at = x * 10 + y; this.preview(false, drag.list); }
    };
    const end = (ev) => {
      el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end);
      this.drag = null;
      if (ev.type === 'pointerup') { if (drag.list) this.place(drag.list); this.select(i); }
      else if (!drag.moved) return;
      this.render();
      this.app.querySelector(`[data-tile="${i}"]`)?.focus({ preventScroll: true });
    };
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
  }
  tileKey(e) {
    const el = e.target.closest?.('[data-tile]'); if (!el) return;
    const i = +el.dataset.tile, t = this.tiles()[i], step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (step) {
      e.preventDefault();
      const list = this.arrange(i, t.x + step[0], t.y + step[1], t.w, t.h);
      if (!list) return;
      this.place(list);
    } else if (e.key !== 'Enter' && e.key !== ' ') return;
    e.preventDefault(); this.select(i); this.render();
    this.app.querySelector(`[data-tile="${i}"]`)?.focus({ preventScroll: true });
  }
  pvGrid(list) {
    const g = this.d.grid, on = this.gridOn, tiles = on ? (list || this.tiles()).filter((t) => t.y + t.h <= this.rows) : [];
    if (!on && this.setting('layout') === g.layout) this.pv.pv_set(this.S.layout.id, 0);
    this.pv.pv_set(this.S.grid5.id, this.rows === 5 ? 1 : 0);
    let k = 0, guard = 0;
    for (let n = 0; n < this.d.catalog.tiles; n++) {
      const t = tiles[n]; let code = 0;
      if (t) {
        let what = t.kind === 'info' ? g.info[(t.parts || 7) - 1] : g.kinds.indexOf(t.kind) + 1;
        if (t.kind === 'channel') { what = g.chan + t.channel - 1; if (t.guard) guard |= 1 << (t.channel - 1); }
        if (t.kind === 'sensor') {
          what = g.sensor + k;
          this.pvText(this.d.catalog.internal['sensor' + (k + 1)], this.tileName(t));
          this.pvText(-1, this.values[t.entity] || ''); this.pv.pv_value(k++);
        }
        code = what | (t.y * 2 + t.x) << 5 | (t.w - 1) << 9 | (t.h - 1) << 10 | (+!!t.accent) << 11;
      }
      this.pv.pv_set(this.S['tile' + n].id, code);
    }
    this.pv.pv_set(this.S.guard0.id, guard);
    if (this.S.round0) this.pv.pv_set(this.S.round0.id, tiles.reduce((m, t, n) => m | (t.round ? 1 << n : 0), 0));
    if (this.S.mini0) this.pv.pv_set(this.S.mini0.id, tiles.reduce((m, t, n) => m | (t.mini ? 1 << n : 0), 0));
    this.pv.pv_lights(on ? this.live.channels.reduce((m, v, i) => m | (v ? 1 << i : 0), 0) : 1);
    const ids = tiles.filter((t) => t.kind === 'sensor').map((t) => t.entity);
    const key = ids.join();
    if (ids.length && (key !== this.valuesFor || Date.now() - this.valuesAt > 30000)) {
      this.valuesFor = key; this.valuesAt = Date.now();
      this.ws('values', { entry_id: this.id, entities: ids }).then((v) => {
        if (Object.entries(v).every(([id, x]) => this.values[id] === x)) return;
        Object.assign(this.values, v); if (!this.drag) this.preview(true);
      }).catch(() => {});
    }
  }

  bellText(k) { const v = this.cfg.bell[k]; return ['Türklingel', 'Es klingelt an der Tür.'].includes(v) ? tr(v) : v; }
  v_auto() {
    return `<div class="grid"><div><div class="card"><h2>Wenn es klingelt</h2><h3>Benachrichtigung senden an</h3>${this.notifies('bell.notify')}
      <label class="f">Titel der Benachrichtigung<input data-p="bell.title" maxlength="80" value="${esc(this.bellText('title'))}"></label>
      <label class="f">Nachricht<input data-p="bell.message" maxlength="200" value="${esc(this.bellText('message'))}"></label>
      ${this.sw('Antworttasten in der Benachrichtigung', 'bell.buttons', 'In der Home-Assistant-App kannst du direkt zusagen oder absagen. Android zeigt höchstens drei Tasten.')}
      <label class="f">Kamerabild anhängen${this.picker('data-p="bell.camera"', this.cfg.bell.camera, ['camera'], 'Keine Kamera')}</label>
      <h3>Aktionen ausführen</h3>${this.actions('bell.actions')}
      <h3>Zusätzlich auf Lautsprechern klingeln</h3>${this.notifies('bell.players', ['media_player'], 'Lautsprecher hinzufügen …')}
      <label class="f">Adresse der Audiodatei<input data-p="bell.media" maxlength="500" value="${esc(this.cfg.bell.media)}" placeholder="/local/klingel.mp3"></label>
      <p class="mut small">Erlaubt sind Adressen, die mit https://, http://, media-source:// oder /local/ beginnen.</p>
      <button data-a="testmedia">Wiedergabe testen</button></div>
      <div class="card"><h2>Eigene Antworten auf das Klingeln</h2>${this.needs() || this.cfg.bell.replies.map((r, k) => `<div class="reply">${this.sw(`Antwort ${k + 1}`, `bell.replies.${k}.on`)}${r.on ? `<div class="row">${this.textField('Titel', `reply${k + 1}`)}${this.textField('Beschreibung', `reply${k + 1}_d`)}</div>${this.sw('Als Absage anzeigen', `bell.replies.${k}.negative`)}` : ''}</div>`).join('')}</div></div>
      <div><div class="card"><h2>Wenn der Code richtig ist</h2><p class="mut small">Diese Aktionen laufen, sobald jemand mit PIN oder Schlüssel hereingelassen wird. Wähle zum Beispiel dein Türschloss oder zum Testen eine Lampe.</p><h3>Aktionen ausführen</h3>${this.actions('access.actions')}
      ${this.prefixes().length ? '<p class="mut small">Diese Aktionen gelten für den gewöhnlichen Zutritt. Vorwahlen führen nur ihre eigenen Aktionen aus.</p>' : ''}
      ${this.sw('Aktionen im Namen des Benutzers ausführen', 'access.as_user', 'Im Logbuch erscheint dann das zugeordnete Home-Assistant-Konto.')}
      ${this.sw('Vor der Freigabe auf die Aktionen warten', 'access.check', 'Schlägt die erste Aktion fehl, meldet das Gerät einen Fehler und ein befristeter Zugang wird nicht verbraucht.')}</div>
      <div class="card"><h2>Freigabe per Bestätigung</h2>${this.needsPlus() || `<p class="mut small">Gilt für Benutzer und Codes, bei denen „Zutritt nur nach Bestätigung“ eingeschaltet ist.</p><h3>Anfrage senden an</h3>${this.notifies('access.approvers')}
      <p class="mut small">Die Tasten zum Freigeben erscheinen in der Home-Assistant-App. Außerdem kannst du hier in der Verwaltung entscheiden.</p>
      ${this.field('Wartezeit auf eine Antwort (Sekunden)', 'access.approve_s', 'number', 'min="15" max="120" step="5"')}`}</div>
      <div class="card"><h2>Bei verweigertem Zutritt</h2><h3>Aktionen ausführen</h3>${this.actions('access.denied_actions')}<h3>Benachrichtigung senden an</h3>${this.notifies('access.denied_notify')}<p class="mut small">Diese Empfänger erfahren auch von fehlgeschlagenen Aktionen.</p></div>
      ${this.has('pir') ? `<div class="card"><h2>Bei Bewegung</h2>${this.L('motion')}<h3>Aktionen ausführen</h3>${this.actions('motion.actions')}<p class="mut small">Die Aktionen laufen einmal, sobald der Melder von Ruhe auf Bewegung wechselt.</p></div>` : ''}</div></div>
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
    if (!this.has('audio')) return '';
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
    if ((s.id >= this.d.catalog.base_settings && this.old) || this.lacks(s.key) || (s.key === 'rfid_on' && !this.has('reader'))) return '';
    let v = this.setting(s.key); const a = `data-s="${s.key}"`;
    if (s.key === 'layout' && this.noGrid) { s = { ...s, options: s.options.slice(0, this.d.grid.layout) }; if (v >= s.options.length) v = 0; }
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
      ${this.has('pir') ? `<div class="card"><h2>Bewegungsmelder</h2>${this.L('motion')}${['motion_on', 'motion_wake', 'motion_hold', 'motion_delay'].map((k) => this.settingRow(this.S[k])).join('')}</div>` : ''}` +
      card('Startseite', this.layoutRow() + `<div class="row">${this.textField('Titel', 'brand')}${this.textField('Untertitel', 'brand_sub')}</div>` + this.nfcRow(), ['layout', 'nfc_anim', 'light_login', 'show_alloff', ...(this.gridOn ? ['show_pin', 'show_light', 'show_bell', 'show_clock'] : [])],
        this.old ? '' : `<label class="f">Wetter anzeigen${this.picker('data-p="weather"', this.cfg.weather, ['weather'], 'Kein Wetter')}</label>`) +
      card('Farben', `<h3>Farbschemata</h3><div class="chips">${Object.entries(this.d.schemes).map(([k, s]) => `<button data-a="preset" data-v="${k}" class="${s.colors.every((c, i) => c === this.setting(this.colorKeys()[i])) ? 'on' : ''}">${esc(s.label)}</button>`).join('')}</div>`) +
      card('Animationen') +
      card('Display', this.settingRow(this.S.lang) + this.field('Display abdunkeln nach (Sekunden, 0 = nie)', 'dim', 'number', 'min="0" max="300"'), ['lang']) +
      card('Zeiten', this.field('Dauer des Klingelns (Sekunden)', 'ring', 'number', 'min="5" max="90"')) +
      card('Sicherheit', '', ['prefix_hint']) +
      `<div class="card"><h2>Sicherung und Wartung</h2><div class="row"><button data-a="export">Sicherung herunterladen</button><button data-a="import">Sicherung laden</button><button data-c="resync" data-m="Alle Einstellungen werden erneut übertragen.">Alle Einstellungen erneut übertragen</button></div></div>`);
  }
  v_texts() {
    const f = this.filter.toLowerCase();
    const list = this.d.catalog.texts.filter((t) => !(this.old && t.id >= this.d.catalog.base_texts) && !this.lacks(t.key) && (this.has('reader') || !HW_KEY_TEXTS.includes(t.key)) && (!f || (t.label + this.def(t.key) + tr(t.group) + this.text(t.key)).toLowerCase().includes(f)));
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
  // ---------- Hardware ----------
  get H() { return this.d.catalog.hardware; }
  get hw() { return this.live.hardware || {}; }
  has(what) { const l = this.hw.layout; return !l || l.pins[{ reader: 'rfid_cs', pir: 'pir', audio: 'audio' }[what]] !== null; }
  hwSig() { const h = this.hw; return JSON.stringify([h.supported, h.crc, h.held, h.rebooting, h.names, !!h.layout, !!this.live.firmware.installed]); }
  get board() { return this.H.boards[this.hw.board]; }
  hwReset() { this.draft = this.hw.layout ? { layout: clone(this.hw.layout), names: clone(this.hw.names), base: this.hw.crc } : null; this.pick = null; this.hwInfo = null; this.hwOld = false; }
  hwSync() {
    // Ein unveränderter Entwurf folgt dem Gerät.
    if (!this.draft || !this.hw.layout || this.draft.base !== this.hw.crc || !this.hwDirty(this.hwSeen)) this.hwReset();
    this.hwSeen = this.hw;
  }
  hwDirty(h = this.hw) { return !!this.draft && !!h?.layout && (!same(this.draft.layout, h.layout) || !same(this.draft.names.map((n) => n.trim()), h.names)); }
  hwName(p, i, names = this.draft.names) { return names[i].trim() || `${tr(HW_KINDS[p.kind][1])} ${i + 1}`; }
  isI2c(k) { return k in this.H.i2c; }
  pinName(g) { const l = this.board.labels[g]; return `GPIO ${g}${l ? ` (${l})` : ''}`; }
  // Alle belegten Anschlüsse einer Belegung: Pin -> {id, label, color}
  hwMap(l, names) {
    const m = {};
    for (const [k, g] of Object.entries(l.pins)) if (g !== null) m[g] = { id: k, label: tr(HW_PIN[k]), color: k === 'sda' || k === 'scl' ? '#e6e6e6' : '#8bd17c' };
    l.parts.forEach((p, i) => { if (p && !this.isI2c(p.kind)) m[p.pin] = { id: 'p' + i, label: this.hwName(p, i, names), color: HW_COLORS[i] }; });
    return m;
  }
  hwNeed(id) {
    if (id === 'sda' || id === 'scl') { const c = this.H.caps; return c.in | c.out | c.pull; }
    return id[0] === 'p' && id !== 'pir' ? this.H.kinds[this.draft.layout.parts[+id.slice(1)].kind].need : this.H.builtin[id];
  }
  hwGet(id) { const l = this.draft.layout; return id in l.pins ? l.pins[id] : l.parts[+id.slice(1)].pin; }
  hwPut(id, g) { const l = this.draft.layout; if (id in l.pins) l.pins[id] = g; else l.parts[+id.slice(1)].pin = g; }
  hwLabel(id) { const l = this.draft.layout; return id in l.pins ? tr(HW_PIN[id]) : this.hwName(l.parts[+id.slice(1)], +id.slice(1)); }
  hwFree(need, id) {
    const used = this.hwMap(this.draft.layout, this.draft.names);
    return this.board.pins.filter(([g, c]) => (c & need) === need && (!used[g] || used[g].id === id)).map(([g]) => g);
  }
  // Vorschlag: bevorzugt den gewünschten Pin, sonst den ersten freien. Analoge Pins bleiben für digitale Teile zuletzt.
  hwSuggest(need, want) {
    const free = this.hwFree(need);
    if (free.includes(want)) return want;
    const caps = Object.fromEntries(this.board.pins), adc = this.H.caps.adc;
    return (need & adc ? free : [...free.filter((g) => !(caps[g] & adc)), ...free.filter((g) => caps[g] & adc)])[0];
  }
  hwWhy(g, need, id) {
    const b = this.board, fixed = Object.keys(b.fixed).find((k) => b.fixed[k] === g);
    if (fixed) return fixed === 'boot' ? 'Hier liegt die BOOT-Taste.' : 'Dieser Pin ist fest für Display und Touch vergeben.';
    if (b.locked[g]) return HW_LOCK[b.locked[g]];
    const cap = Object.fromEntries(b.pins)[g] || 0, used = this.hwMap(this.draft.layout, this.draft.names)[g];
    if (need !== undefined && (cap & need) !== need) return need & this.H.caps.adc ? 'Dieser Pin kann keine analogen Werte messen.' : 'Dieser Pin ist nur ein Eingang ohne internen Pull-up-Widerstand.';
    if (used && used.id !== id) return tr(`Belegt durch ${used.label}.`);
    return '';
  }
  hwPinField(id, label) {
    const cur = this.hwGet(id), note = this.board.notes[cur];
    return `<div class="grow"><label class="f">${esc(label)}<span class="row" style="flex-wrap:nowrap;gap:6px"><select data-hwpin="${id}">${this.hwFree(this.hwNeed(id), id).sort((a, b) => a - b).map((g) => `<option value="${g}" ${g === cur ? 'selected' : ''}>${esc(this.pinName(g))}</option>`).join('')}</select>
      <button data-a="hwpick" data-v="${id}" class="${this.pick === id ? 'pri' : ''}" aria-pressed="${this.pick === id}" title="Pin im Bild wählen" aria-label="Pin im Bild wählen">⌖</button></span></label>
      ${note ? `<p class="mut small" style="margin:0 0 6px">${HW_NOTE[note]}</p>` : ''}</div>`;
  }
  hwBoard() {
    const b = this.board, old = this.hwOld, l = old ? this.hw.layout : this.draft.layout;
    const map = this.hwMap(l, old ? this.hw.names : this.draft.names), before = this.hwMap(this.hw.layout, this.hw.names);
    const fixed = Object.fromEntries(Object.entries(b.fixed).map(([k, g]) => [g, k]));
    const n = b.left.length, step = 24, top = 46, W = 460, x0 = 160, x1 = 300, hgt = top + n * step + 40 + (b.usb === 'top' ? 34 : 64);
    const need = this.pick ? this.hwNeed(this.pick) : undefined;
    const cut = (s) => (s.length > 20 ? s.slice(0, 19) + '…' : s);
    const side = (list, right) => list.map((g, i) => {
      const y = top + i * step + step / 2, x = right ? x1 - 7 : x0 + 7, io = typeof g === 'number';
      const u = io && map[g], f = io && fixed[g], lock = io && b.locked[g];
      const changed = !old && io && (u?.id !== before[g]?.id || (u && u.id[0] === 'p' && u.id !== 'pir' && l.parts[+u.id.slice(1)].kind !== this.hw.layout.parts[+u.id.slice(1)]?.kind));
      const ok = this.pick && io && !this.hwWhy(g, need, this.pick), dim = this.pick && !ok;
      const fill = u ? u.color : f ? '#6b7785' : lock ? '#2c333b' : io ? '#1b2026' : g === 'GND' ? '#555' : g === 'NC' ? '#2c333b' : '#c0504d';
      const text = u ? u.label : f ? HW_FIXED[f] : lock ? tr('gesperrt') : changed ? tr('wird frei') : io ? '' : '';
      const name = io ? (b.labels[g] && b.labels[g].length <= 3 ? b.labels[g] : g) : g;
      const lx = right ? x1 + 18 : x0 - 18, cls = `pin ${u ? 'used' : f || lock || !io ? 'off' : 'free'} ${ok ? 'can' : ''} ${dim ? 'dim' : ''} ${changed ? 'chg' : ''}`;
      return `<g class="${cls}" data-a="hwpin" data-v="${g}" role="button" tabindex="0" aria-label="${esc((io ? this.pinName(g) : g) + (text ? ': ' + text : ''))}">
        <rect x="${right ? x1 - 40 : 0}" y="${y - step / 2}" width="${W - x1 + 40}" height="${step}" fill="transparent"/>
        ${u || f ? `<line x1="${x}" y1="${y}" x2="${right ? lx - 4 : lx + 4}" y2="${y}" stroke="${u ? u.color : '#6b7785'}" stroke-width="${u ? 3 : 1.5}"/>` : ''}
        <circle cx="${x}" cy="${y}" r="5.5" fill="${fill}" class="pad"/><circle cx="${x}" cy="${y}" r="2.2" fill="#05070a" pointer-events="none"/>
        <text x="${right ? x - 10 : x + 10}" y="${y + 4}" text-anchor="${right ? 'end' : 'start'}" class="num">${name}</text>
        <text x="${lx}" y="${y + 4}" text-anchor="${right ? 'start' : 'end'}" class="lbl" translate="no">${esc(cut(text))}</text></g>`;
    }).join('');
    return `<svg class="board" viewBox="0 ${b.usb === 'top' ? 12 : 0} ${W} ${hgt - (b.usb === 'top' ? 12 : 0)}" role="group" aria-label="${esc(b.name)}">
      ${this.hwPcb(b, n, step, top, x0, x1, hgt)}${side(b.left, false)}${side(b.right, true)}</svg>`;
  }
  // Zeichnet die Platine des Boards: Lötstopplack, Stiftleisten, Modul mit Antenne, USB-Buchse und Tasten.
  hwPcb(b, n, step, top, x0, x1, hgt) {
    const mini = b.usb === 'top', ext = mini ? 34 : 64, y0 = mini ? 24 : 14, y1 = hgt - (mini ? 14 : 24), cx = (x0 + x1) / 2, r = (v) => Math.round(v * 10) / 10;
    const pcb = { esp32: '#1b1d21', esp32s3: '#141518', esp32c6: '#141518', esp32h2: '#101114' }[b.key] || '#16181c';
    const silk = (x, y, t, size = 6, fill = '#c9ced4') => `<text x="${r(x)}" y="${r(y)}" text-anchor="middle" style="font-size:${size}px;fill:${fill};font-weight:600;letter-spacing:.3px" pointer-events="none">${t}</text>`;
    const chip = (x, y, w, h, t) => `<rect x="${r(x)}" y="${r(y)}" width="${w}" height="${h}" rx="1" fill="#0b0c0e" stroke="#2a2d31" stroke-width=".6"/>${t ? silk(x + w / 2, y + h / 2 + 1.6, t, 4, '#8b9199') : ''}`;
    const passives = (x, y, k) => Array.from({ length: k }, (_, i) => `<rect x="${r(x + i * 6)}" y="${r(y)}" width="4" height="2.2" fill="#b8a27a"/><rect x="${r(x + i * 6 + 1)}" y="${r(y)}" width="2" height="2.2" fill="#1a1a1a"/>`).join('');
    const button = (x, y, t) => `<rect x="${r(x - 6)}" y="${r(y - 6)}" width="12" height="12" rx="1.5" fill="#c8ccd0" stroke="#8d9298" stroke-width=".6"/><circle cx="${r(x)}" cy="${r(y)}" r="3.4" fill="#3a3d42"/>${silk(x, y + 14, t, 4.5)}`;
    const usbc = (x, y, t) => `<rect x="${r(x - 13)}" y="${r(y)}" width="26" height="16" rx="4" fill="#c3c8cd" stroke="#8d9298" stroke-width=".6"/><rect x="${r(x - 9)}" y="${r(y + 5)}" width="18" height="6" rx="3" fill="#3b3f44"/>${t ? silk(x, y - 4, t, 4.5) : ''}`;
    // Modul mit Blechdeckel und Antenne am Ende gegenüber der USB-Buchse.
    const mw = 58, mh = mini ? 70 : 80, mx = cx - mw / 2, my = mini ? y1 - mh - 8 : y0 + 8;
    const ay = mini ? my + mh - 18 : my, cy0 = mini ? my : my + 18, ch = mh - 18;
    const names = { esp32: ['ESP32', 'WROOM-32'], esp32s3: ['ESP32-S3', 'WROOM-1'], esp32c6: ['ESP32-C6', 'WROOM-1'], esp32h2: ['ESP32-H2', 'MINI-1'] }[b.key] || [b.key, ''];
    const ax = mx + 6, aw = mw - 12, seg = aw / 6;
    const ant = `<rect x="${r(mx)}" y="${r(ay)}" width="${mw}" height="18" fill="#1d1f23"/>` +
      Array.from({ length: 6 }, (_, i) => `<rect x="${r(ax + i * seg)}" y="${r(ay + 4 + (i % 2) * 6)}" width="${r(seg + 0.5)}" height="2.2" fill="#c8a24a"/>` +
        (i < 5 ? `<rect x="${r(ax + (i + 1) * seg - 1)}" y="${r(ay + 4)}" width="2.2" height="8.2" fill="#c8a24a"/>` : '')).join('');
    const module = `<rect x="${r(mx - 1)}" y="${r(my - 1)}" width="${mw + 2}" height="${mh + 2}" fill="#0a0b0d"/>${ant}
      <rect x="${r(mx + 2)}" y="${r(cy0 + 2)}" width="${mw - 4}" height="${ch - 4}" rx="1.5" fill="url(#hwcan)" stroke="#7d8288" stroke-width=".6"/>
      ${silk(cx, cy0 + 15, 'ESPRESSIF', 5.5, '#3d4147')}${silk(cx, cy0 + 26, names[0], 7.5, '#3d4147')}${silk(cx, cy0 + 35, names[1], 4.5, '#4a4f55')}
      <rect x="${r(mx + mw - 14)}" y="${r(cy0 + ch - 13)}" width="8" height="8" fill="#e8eaec"/><rect x="${r(mx + mw - 12.5)}" y="${r(cy0 + ch - 11.5)}" width="2" height="2" fill="#3d4147"/><rect x="${r(mx + mw - 9)}" y="${r(cy0 + ch - 8)}" width="2" height="2" fill="#3d4147"/>`;
    const end = top + n * step;  // unterhalb des letzten Pins
    let body = '';
    if (mini) {
      body = usbc(cx, y0 - 6, '') + module + chip(cx - 24, y0 + 26, 12, 8, '') + passives(cx - 8, y0 + 29, 3) +
        `<circle cx="${r(cx + 22)}" cy="${r(y0 + 30)}" r="2.4" fill="#e23b3b"/>` + button(cx - 16, y0 + 52, 'BOOT') + button(cx + 16, y0 + 52, 'RST');
    } else if (b.key === 'esp32') {
      body = module + `<rect x="${r(cx - 12)}" y="${r(y1 - 10)}" width="24" height="16" rx="1.5" fill="#bfc4c9" stroke="#8d9298" stroke-width=".6"/><rect x="${r(cx - 8)}" y="${r(y1 - 4)}" width="16" height="5" fill="#3b3f44"/>` +
        button(cx - 36, y1 - 22, 'EN') + button(cx + 36, y1 - 22, 'BOOT') + chip(cx - 26, end + 6, 16, 10, 'AMS') + chip(cx + 10, end + 6, 16, 10, '') +
        passives(cx - 24, end + 24, 8) + `<circle cx="${r(cx - 34)}" cy="${r(end + 27)}" r="2.4" fill="#e23b3b"/><circle cx="${r(cx + 34)}" cy="${r(end + 27)}" r="2.4" fill="#3b82f6"/>`;
    } else {
      body = module + usbc(cx - 24, y1 - 10, 'UART') + usbc(cx + 24, y1 - 10, 'USB') + button(cx - 50, y1 - 26, 'RST') + button(cx + 50, y1 - 26, 'BOOT') +
        chip(cx - 8, end + 6, 16, 10, 'LDO') + passives(cx - 27, end + 24, 9) +
        `<rect x="${r(cx + 30)}" y="${r(end + 21)}" width="7" height="7" rx="1" fill="#f4f4f4" stroke="#999" stroke-width=".5"/>` +
        `<circle cx="${r(cx - 38)}" cy="${r(end + 25)}" r="2.4" fill="#e23b3b"/>`;
    }
    const holes = mini ? '' : [[x0 + 22, y0 + 8], [x1 - 22, y0 + 8], [x0 + 22, y1 - 8], [x1 - 22, y1 - 8]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4" fill="#0a0b0d" stroke="#b08d3c" stroke-width="1.2"/>`).join('');
    const strip = (x) => `<rect x="${x}" y="${top - 4}" width="14" height="${n * step + 8}" rx="1.5" fill="#0a0b0c" stroke="#26282c" stroke-width=".6"/>`;
    return `<defs><linearGradient id="hwcan" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e3e6e9"/><stop offset=".5" stop-color="#b9bec4"/><stop offset="1" stop-color="#d6dade"/></linearGradient></defs>
      <rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" rx="${mini ? 6 : 4}" fill="${pcb}" stroke="#05060780"/>
      <rect x="${x0 + 3}" y="${y0 + 3}" width="${x1 - x0 - 6}" height="${y1 - y0 - 6}" rx="3" fill="none" stroke="#ffffff" stroke-opacity=".06"/>
      ${strip(x0)}${strip(x1 - 14)}${holes}${body}`;
  }
  hwDiff() {
    const a = this.hw.layout, b = this.draft.layout, rows = [];
    const at = (g) => (g === null || g === undefined ? tr('aus') : this.pinName(g));
    for (const k of Object.keys(a.pins)) if (a.pins[k] !== b.pins[k]) rows.push([tr(HW_PIN[k]), at(a.pins[k]), at(b.pins[k])]);
    const where = (p) => (!p ? tr('nicht vorhanden') : `${tr(HW_KINDS[p.kind][1])} · ${this.isI2c(p.kind) ? this.H.i2c[p.kind][+p.inv] : this.pinName(p.pin)}`);
    b.parts.forEach((p, i) => {
      const o = a.parts[i];
      if (same(o, p)) return;
      const name = this.hwName(p || o, i, p ? this.draft.names : this.hw.names);
      rows.push([name, where(o), where(o) === where(p) ? tr('Einstellungen geändert') : where(p)]);
    });
    return rows;
  }
  hwRewired() {
    const a = this.hw.layout, b = this.draft.layout;
    return b.parts.some((p, i) => {
      const o = a.parts[i];
      return p && (!o || p.kind !== o.kind || p.pin !== o.pin || (['relay', 'dimmer'].includes(p.kind) && p.inv !== o.inv) || (this.isI2c(p.kind) && (a.pins.sda !== b.pins.sda || a.pins.scl !== b.pins.scl)));
    });
  }
  hwBlock(k) {
    const l = this.draft.layout, need = this.H.kinds[k].need;
    if (!l.parts.includes(null)) return 'Alle Plätze sind belegt.';
    if (this.isI2c(k)) {
      if (l.parts.filter((p) => p?.kind === k).length > 1) return 'Beide Adressen sind belegt.';
      return l.pins.sda === null && this.hwFree(this.hwNeed('sda')).length < 2 ? 'Für I²C werden zwei freie Pins gebraucht.' : '';
    }
    if (k === 'ws2812' && l.parts.filter((p) => p?.kind === k).length >= this.H.strips) return `Höchstens ${this.H.strips} LED-Streifen.`;
    if (!this.board.pins.some(([, c]) => (c & need) === need)) return 'Dieses Board hat keinen freien analogen Eingang.';
    return this.hwFree(need).length ? '' : 'Kein passender Pin frei.';
  }
  hwAdd(k, want) {
    const l = this.draft.layout, i = l.parts.indexOf(null);
    if (i < 0 || this.hwBlock(k)) return;
    const p = { kind: k, pin: 0, inv: false, role: 0, param: k === 'ws2812' ? 8 : 0 };
    if (this.isI2c(k)) {
      p.inv = l.parts.some((o) => o?.kind === k && !o.inv);
      if (l.pins.sda === null) { l.pins.sda = this.hwSuggest(this.hwNeed('sda'), want); l.pins.scl = this.hwSuggest(this.hwNeed('scl')); }
    } else p.pin = this.hwSuggest(this.H.kinds[k].need, want);
    l.parts[i] = p; this.draft.names[i] = ''; this.hwInfo = null; this.hwFold(); this.open.add('hw' + i);
  }
  hwFold() { this.app.querySelectorAll('details[data-g^=hw]').forEach((x) => (x.open = false)); for (const k of [...this.open]) if (/^hw\d/.test(k)) this.open.delete(k); }
  hwPart(p, i) {
    const [title, , conn, hint, inv] = HW_KINDS[p.kind], l = this.draft.layout, a = (f) => `data-hwf="${f}" data-i="${i}"`;
    const sw = (f, label, on, sub = '') => `<label class="sw"><span>${label}${sub ? `<br><span class="mut small">${sub}</span>` : ''}</span><input type="checkbox" ${a(f)} ${on ? 'checked' : ''}></label>`;
    const live = same(p, this.hw.layout.parts[i]) && !this.hw.held;
    let f = '';
    if (this.isI2c(p.kind)) f += `<label class="f">I²C-Adresse<select ${a('addr')}>${this.H.i2c[p.kind].map((x, k) => `<option value="${k}" ${+p.inv === k ? 'selected' : ''} ${l.parts.some((o, j) => j !== i && o?.kind === p.kind && +o.inv === k) ? 'disabled' : ''}>${x}</option>`).join('')}</select></label>`;
    else f += this.hwPinField('p' + i, conn ? `${tr('Pin für')} ${conn}` : 'Anschluss');
    if (p.kind === 'button') f += sw('role', 'Als Klingeltaste verwenden', p.role, 'Ein Druck klingelt wie die Taste auf dem Display.');
    if (p.kind === 'analog') f += `<label class="f">Anzeige<select ${a('role')}><option value="0">Prozent (0 bis 3,3 V)</option><option value="1" ${p.role ? 'selected' : ''}>Spannung in Volt</option></select></label>`;
    if (p.kind === 'relay') f += `<label class="f">Automatisch ausschalten nach Sekunden (0 = nie)<input type="number" min="0" max="60" ${a('param')} value="${p.param}"></label>`;
    if (p.kind === 'ws2812') f += `<label class="f">Anzahl der LEDs<input type="number" min="1" max="${this.H.leds}" ${a('param')} value="${p.param}"></label><p class="mut small">Strombedarf bei voller Helligkeit: bis zu ${(p.param * 0.06).toLocaleString(LOCALE, { maximumFractionDigits: 1 })} A</p>`;
    if (HW_OUT.includes(p.kind)) {
      const ch = this.cfg.channels[p.role - 1];
      f += `<label class="f">Mit Kanal im Steuerungsmenü koppeln<select ${a('role')}><option value="0">Nicht koppeln</option>${[0, 1, 2].map((c) => `<option translate="no" value="${c + 1}" ${p.role === c + 1 ? 'selected' : ''}>${c + 1} · ${esc(this.chanName(c))}</option>`).join('')}</select></label>`;
      if (ch?.mode === 'trigger') f += `<p class="mut small">${p.kind === 'relay' ? 'Dieser Kanal löst einmalig aus. Das Relais schaltet für die eingestellte Zeit oder, bei 0, für die Dauer des Freigabesignals.' : 'Dieser Kanal löst einmalig aus. Jeder Druck schaltet den Ausgang um.'}</p>`;
      if (ch && !ch.visible) f += '<p class="warn small">Dieser Kanal ist unter „Steuerung“ ausgeblendet.</p>';
    }
    if (inv) f += sw('inv', inv, p.inv);
    return `<details class="code" data-g="hw${i}" ${this.open.has('hw' + i) ? 'open' : ''}><summary><i class="swatch" style="background:${this.isI2c(p.kind) ? '#bbb' : HW_COLORS[i]}"></i><b translate="no" data-hwtitle="${i}">${esc(this.hwName(p, i))}</b>
      <span class="chip">${this.isI2c(p.kind) ? 'I²C ' + this.H.i2c[p.kind][+p.inv] : 'GPIO ' + p.pin}</span>${live ? `<span data-live="hwval" data-i="${i}">${this.live_hwval(i)}</span>` : ''}</summary><div>
      <p class="mut small">${title}</p><label class="f">Name<input data-raw ${a('name')} maxlength="40" value="${esc(this.draft.names[i])}" placeholder="${esc(tr(HW_KINDS[p.kind][1]) + ' ' + (i + 1))}"></label>${f}
      <p class="mut small">${hint}</p><button class="danger" data-a="hwdel" data-v="${i}">Bauteil entfernen</button></div></details>`;
  }
  live_hwval(i) {
    const p = this.hw.layout?.parts[i], v = this.hw.values?.[i] || [];
    if (!p || !this.live.online || this.hw.held || this.hw.rebooting) return '';
    if (v[0] === null || v[0] === undefined) return '<span class="chip">Kein Wert</span>';
    const num = (x) => x.toLocaleString(LOCALE);
    const t = { button: v[0] ? 'Gedrückt' : 'Nicht gedrückt', contact: v[0] ? 'Offen' : 'Geschlossen', relay: v[0] ? 'Ein' : 'Aus', dimmer: v[0] ? v[0] + ' %' : 'Aus', ws2812: v[0] ? v[0] + ' %' : 'Aus', analog: num(v[0]) + (p.role ? ' V' : ' %') }[p.kind]
      ?? HW_KINDS[p.kind][5].map((k, n) => num(v[n] ?? 0) + HW_UNIT[k]).join(' · ');
    return `<span class="chip ${v[0] && (HW_OUT.includes(p.kind) || ['button', 'contact'].includes(p.kind)) ? 'ok' : ''}">${t}</span>`;
  }
  live_hwctl(i) {
    const p = this.hw.layout?.parts[i], v = this.hw.values?.[i]?.[0];
    if (!p || !this.live.online || this.hw.held || this.hw.rebooting) return '';
    if (p.kind === 'relay') return `<button data-a="hwset" data-v="${i}" data-n="${v ? 0 : 1}">${v ? 'Ausschalten' : 'Einschalten'}</button>`;
    return `<div class="vol"><input type="range" min="0" max="100" step="5" value="${v || 0}" data-hwset="${i}" aria-label="Helligkeit"><output>${v || 0} %</output></div>`;
  }
  hwLiveCard() {
    const list = this.hw.layout.parts.map((p, i) => [p, i]).filter(([p]) => p);
    if (!list.length || this.hw.held || this.hw.rebooting) return '';
    return `<div class="card"><div class="row between"><h2 style="margin:0">Aktuelle Werte</h2><button class="link" data-c="hw_refresh">Aktualisieren</button></div><div class="log">${list.map(([p, i]) => `<div><b class="grow" translate="no">${esc(this.hwName(p, i, this.hw.names))}</b><span data-live="hwval" data-i="${i}">${this.live_hwval(i)}</span>${HW_OUT.includes(p.kind) ? `<div class="${p.kind === 'relay' ? '' : 'wide'}">${this.L('hwctl', i)}</div>` : ''}</div>`).join('')}</div>
      <p class="mut small">Jedes Bauteil ist auch eine Entität in Home Assistant und lässt sich in Automationen verwenden.</p></div>`;
  }
  hwAdder(want) {
    return `<select data-hwadd="${want ?? ''}" aria-label="Bauteil hinzufügen"><option value="">+ Bauteil hinzufügen …</option>${Object.entries(HW_KINDS).filter(([k]) => want === undefined || this.hwFits(k, want)).map(([k, [t]]) => {
      const why = this.hwBlock(k); return `<option value="${k}" ${why ? 'disabled' : ''}>${esc(tr(t))}${why ? ' – ' + esc(tr(why)) : ''}</option>`; }).join('')}</select>`;
  }
  hwFits(k, g) { const need = this.isI2c(k) ? this.hwNeed('sda') : this.H.kinds[k].need; return ((Object.fromEntries(this.board.pins)[g] || 0) & need) === need; }
  hwInfoBox() {
    if (this.pick) return `<div class="note small" role="status"><div class="row between"><span class="grow">${esc(tr(`Wähle im Bild einen markierten Pin für ${this.hwLabel(this.pick)}.`))}</span><button data-a="hwpick" data-v="${this.pick}">Abbrechen</button></div>${this.hwInfo?.why ? `<div class="warn" style="margin-top:6px">${esc(tr(this.hwInfo.why))}</div>` : ''}</div>`;
    if (!this.hwInfo) return '<p class="mut small">Tippe auf einen Pin, um mehr zu erfahren oder dort ein Bauteil anzuschließen.</p>';
    const g = this.hwInfo.g;
    if (typeof g !== 'number') return `<p class="small" role="status"><b>${g}</b>: <span>${HW_POWER[g]}</span></p>`;
    const u = this.hwMap(this.draft.layout, this.draft.names)[g], why = this.hwWhy(g, undefined, u?.id), note = this.board.notes[g], cap = Object.fromEntries(this.board.pins)[g] || 0;
    const caps = [cap & this.H.caps.out ? 'Ein- und Ausgang' : 'Nur Eingang', cap & this.H.caps.adc ? 'Analogeingang' : ''].filter(Boolean).map(tr).join(' · ');
    return `<div class="info" role="status"><b>${esc(this.pinName(g))}</b> <span class="mut small">${esc(why ? tr(why) : u ? tr(`Belegt durch ${u.label}.`) : caps)}</span>${note ? `<div class="mut small">${HW_NOTE[note]}</div>` : ''}${!why && !u ? `<div style="margin-top:8px">${this.hwAdder(g)}</div>` : ''}</div>`;
  }
  hwChanges() {
    const rows = this.hwDiff(), dirty = this.hwDirty();
    if (!dirty) return '';
    const l = this.draft.layout, lost = l.pins.rfid_cs === null && this.has('reader') ? this.cfg.users.filter((u) => u.kind && (u.twofa || this.cfg.access.twofa_all || !u.pin)) : [];
    return `<div class="card"><h2>Änderungen</h2>${rows.length ? `<table class="diff"><tr><th></th><th>Bisher</th><th>Neu</th></tr>${rows.map((r) => `<tr>${r.map((c, k) => `<td translate="no">${k === 2 ? '<b>' + esc(c) + '</b>' : esc(c)}</td>`).join('')}</tr>`).join('')}</table>` : '<p class="mut small">Es wurden nur Namen geändert.</p>'}
      ${lost.length ? `<p class="warn small">${esc(tr(`Ohne Lesegerät kommen diese Benutzer nicht mehr hinein: ${lost.map((u) => this.userName(u)).join(', ')}`))}</p>` : ''}
      ${rows.length ? `<p class="mut small">Das Gerät prüft die Belegung und startet danach neu.</p>${this.hwRewired() ? '<p class="mut small">Deine eigenen Bauteile bleiben aus, bis du die fertige Verkabelung bestätigt hast.</p>' : ''}${this.L('busy')}` : ''}
      <div class="row"><button class="pri" data-a="hwsave" ${this.hwBusy ? 'disabled' : ''}>${this.hwBusy ? 'Wird übertragen …' : rows.length ? 'Übertragen und neu starten' : 'Namen speichern'}</button><button data-a="hwdrop" ${this.hwBusy ? 'disabled' : ''}>Verwerfen</button></div></div>`;
  }
  v_hardware() {
    const h = this.hw;
    if (!h.supported) return `<div class="card"><h2>Hardware</h2><p class="mut">${this.live.firmware.installed ? `Benötigt die Firmware ${esc(h.since)} auf dem Gerät.` : 'Sobald sich das Gerät gemeldet hat, kannst du hier die Hardware einstellen.'}</p></div>`;
    if (!h.layout || !this.draft) return '<div class="card"><h2>Hardware</h2><p class="mut">Die Hardware des Geräts wird noch gelesen. Bitte warte einen Moment.</p></div>';
    const l = this.draft.layout, b = this.board, count = l.parts.filter(Boolean).length, changed = !same(l, h.layout);
    const def = { pins: { ...b.builtin, sda: null, scl: null }, parts: l.parts.map(() => null) };
    const state = h.rebooting ? '<div class="note" role="status">Das Gerät startet mit der neuen Belegung neu …</div>'
      : h.held ? '<div class="note" role="status"><b>Deine eigenen Bauteile sind noch ausgeschaltet.</b><p class="small">Trenne das Gerät vom Strom, schließe alles wie im Bild an und schalte es wieder ein. Bestätige danach hier.</p><button class="pri" data-c="hw_release" data-m="Die Bauteile sind jetzt eingeschaltet.">Verkabelung ist fertig</button></div>' : '';
    const base = HW_BASE.map(([k, title, ids, hint]) => `<div class="reply"><label class="sw"><span>${title}</span><input type="checkbox" data-hwon="${k}" ${l.pins[k] !== null ? 'checked' : ''}></label>
      ${l.pins[k] !== null ? `<div class="row" style="align-items:start">${ids.map((id) => this.hwPinField(id, HW_PIN[id])).join('')}</div><p class="mut small" style="margin:0">${hint}</p>` : '<p class="mut small" style="margin:0">Ausgeschaltet. Die Pins sind frei für andere Bauteile.</p>'}</div>`).join('');
    return `${state}<div class="hwgrid"><div class="hwside"><div class="card"><div class="row between"><h2 style="margin:0" translate="no">${esc(b.name)}</h2></div>
      ${changed ? `<div class="chips" style="margin-top:10px"><button data-a="hwview" data-v="0" class="${this.hwOld ? '' : 'on'}">Neue Belegung</button><button data-a="hwview" data-v="1" class="${this.hwOld ? 'on' : ''}">Bisherige Belegung</button></div>` : ''}
      <div id="hwinfo">${this.hwOld ? '' : this.hwInfoBox()}</div><div id="hwboard">${this.hwBoard()}</div>
      <div class="legend small mut"><span><i style="background:#8bd17c"></i>Grundausstattung</span><span><i style="background:${HW_COLORS[0]}"></i>Eigene Bauteile</span><span><i style="background:#6b7785"></i>Fest vergeben</span><span><i style="background:#1b2026;border:1px solid #c9a94a"></i>Frei</span>${changed ? '<span><i style="border:2px dashed var(--acc)"></i>Geändert</span>' : ''}</div>
      <p class="mut small">Die Anordnung der Pins kann je nach Hersteller abweichen. Maßgeblich ist die Beschriftung auf deinem Board.</p></div></div>
      <div>${this.hwLiveCard()}<div class="card"><h2>Grundausstattung</h2>${base}<p class="mut small">Die Pins für Display und Touch sind fest vergeben.</p></div>
      <div class="card"><div class="row between"><h2 style="margin:0">Eigene Bauteile</h2><span class="chip">${count} / ${this.H.parts}</span></div>
      ${l.parts.map((p, i) => (p ? this.hwPart(p, i) : '')).join('') || '<p class="mut">Noch keine eigenen Bauteile. Wähle eines aus, ein passender Pin wird vorgeschlagen.</p>'}
      ${l.pins.sda !== null ? `<h3>Gemeinsamer I²C-Bus</h3><div class="row" style="align-items:start">${this.hwPinField('sda', 'SDA')}${this.hwPinField('scl', 'SCL')}</div><p class="mut small">Alle I²C-Sensoren hängen parallel an SDA und SCL. Versorge sie mit 3,3 V. Die meisten Module haben die nötigen Pull-up-Widerstände schon eingebaut.</p>` : ''}
      <div style="margin-top:12px">${count < this.H.parts ? this.hwAdder() : '<p class="mut small">Alle Plätze sind belegt.</p>'}</div>
      ${b.key === 'esp32h2' ? '<p class="mut small">Auf diesem kleinen Board sind nur wenige Pins frei. Schalte nicht benötigte Teile der Grundausstattung aus, um Platz zu schaffen.</p>' : ''}
      <p class="mut small">Alle Pins arbeiten mit 3,3 V. Schließe niemals 5 V direkt an einen GPIO an. Netzspannung gehört in die Hände einer Elektrofachkraft.</p></div>
      <div id="hwchanges">${this.hwChanges()}</div>
      <button data-a="hwdefault" ${same(l, def) ? 'disabled' : ''}>Standardbelegung wiederherstellen</button></div></div>`;
  }
  hwInput(el) {
    const d = el.dataset;
    if (d.hwset !== undefined) { el.nextElementSibling.textContent = el.value + ' %'; return; }
    if (d.hwf !== 'name') return;
    const i = +d.i; this.draft.names[i] = el.value;
    this.app.querySelector(`[data-hwtitle="${i}"]`).textContent = this.hwName(this.draft.layout.parts[i], i);
    put(this.app.querySelector('#hwboard'), this.hwBoard()); put(this.app.querySelector('#hwchanges'), this.hwChanges()); this.gate(); this.savebar();
  }
  hwChange(el) {
    const d = el.dataset, l = this.draft?.layout;
    if (d.hwset !== undefined) return this.hwSet(+d.hwset, +el.value);
    if (!l || d.hwf === 'name') return;
    this.hwOld = false;
    if (d.hwpin) { this.hwPut(d.hwpin, +el.value); this.pick = null; }
    else if (d.hwadd !== undefined) { if (!el.value) return; this.hwAdd(el.value, d.hwadd === '' ? undefined : +d.hwadd); }
    else if (d.hwon) {
      const ids = HW_BASE.find(([k]) => k === d.hwon)[2];
      if (!el.checked) { ids.forEach((id) => (l.pins[id] = null)); if (ids.includes(this.pick)) this.pick = null; }
      else if (ids.some((id) => (l.pins[id] = this.hwSuggest(this.H.builtin[id], this.board.builtin[id])) === undefined)) {
        ids.forEach((id) => (l.pins[id] = null)); this.toast('Dafür sind nicht genug passende Pins frei.', true);
      }
    } else if (d.hwf) {
      const p = l.parts[+d.i];
      if (d.hwf === 'inv') p.inv = el.checked;
      else if (d.hwf === 'addr') p.inv = el.value === '1';
      else if (d.hwf === 'role') p.role = el.type === 'checkbox' ? +el.checked : +el.value;
      else if (d.hwf === 'param') p.param = Math.max(+el.min, Math.min(+el.max, Math.round(+el.value) || 0));
    }
    this.render();
  }
  async hwSet(slot, value) {
    try { await this.ws('hardware_set', { entry_id: this.id, slot, value }); } catch (e) { this.toast(e.message, true); }
  }
  async hwClick(a, v, el) {
    const l = this.draft.layout;
    switch (a) {
      case 'hwset': el.disabled = true; await this.hwSet(+v, +el.dataset.n); el.disabled = false; return;
      case 'hwview': this.hwOld = v === '1'; this.pick = null; break;
      case 'hwdrop': this.hwReset(); break;
      case 'hwreview': this.app.querySelector('#hwchanges').scrollIntoView({ block: 'center', behavior: 'smooth' }); return;
      case 'hwpick':
        this.pick = this.pick === v ? null : v; this.hwInfo = null; this.hwOld = false; this.render();
        if (this.pick && window.innerWidth <= 900) this.app.querySelector('#hwboard').scrollIntoView({ block: 'center', behavior: 'smooth' });
        return;
      case 'hwpin': {
        if (this.hwOld) return;
        const g = /^\d+$/.test(v) ? +v : v;
        if (this.pick) {
          const why = typeof g === 'number' ? this.hwWhy(g, this.hwNeed(this.pick), this.pick) : HW_POWER[g];
          if (why) { this.hwInfo = { why }; break; }
          const id = this.pick; this.hwPut(id, g); this.pick = null; this.hwInfo = null; this.render();
          if (window.innerWidth <= 900) this.app.querySelector(`[data-hwpin="${id}"]`)?.scrollIntoView({ block: 'center' });
          return;
        }
        this.hwInfo = { g };
        const u = this.hwMap(l, this.draft.names)[g];
        if (u && !(u.id in l.pins)) { const x = this.app.querySelector(`[data-g=hw${u.id.slice(1)}]`); if (x) x.open = true; }
        break;
      }
      case 'hwdel':
        l.parts[+v] = null; this.draft.names[+v] = ''; this.pick = null; this.hwInfo = null;
        if (!l.parts.some((p) => p && this.isI2c(p.kind))) l.pins.sda = l.pins.scl = null;
        this.app.querySelector(`[data-g=hw${v}]`)?.removeAttribute('open'); break;
      case 'hwdefault':
        if (!ask('Möchtest du die Standardbelegung wiederherstellen? Alle eigenen Bauteile werden dabei entfernt.')) return;
        this.draft.layout = { pins: { ...this.board.builtin, sda: null, scl: null }, parts: l.parts.map(() => null) };
        this.draft.names = l.parts.map(() => ''); this.pick = null; this.hwInfo = null; break;
      case 'hwsave': {
        const moves = !same(l, this.hw.layout);
        if (moves && !ask('Möchtest du die neue Belegung übertragen? Das Gerät startet danach neu.')) return;
        this.hwBusy = true; this.render();
        try {
          await this.ws('hardware', { entry_id: this.id, layout: l, names: this.draft.names.map((n) => n.trim()), base: this.draft.base });
          this.toast(moves ? 'Die Belegung wurde übertragen.' : 'Die Namen wurden gespeichert.');
          if (moves) { this.hwFold(); window.scrollTo(0, 0); }
        } catch (e) { this.toast(e.message, true); }
        this.hwBusy = false; break;
      }
    }
    this.render();
  }
  hwCoupled(i) { const h = this.hw; return (h.layout?.parts || []).map((p, k) => [p, k]).filter(([p]) => p && HW_OUT.includes(p.kind) && p.role === i + 1); }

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
      + (this.has('reader') ? '<button data-a="pvcard" data-v="1">Schlüssel vorhalten</button><button data-a="pvcard" data-v="0">Fremder Schlüssel</button>' : '')
      + (this.has('audio') ? `<button data-a="pvaudio" aria-pressed="${this.pvAudio}">Ton ${this.pvAudio ? 'an' : 'aus'}</button>` : '') + `<button data-a="replay">${m ? 'Zurücksetzen' : 'Erneut abspielen'}</button>`;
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
    this.pv.pv_rules(this.verdict ? this.T[this.verdict].id : 0, (u ? u.channels : this.cfg.channels.map((_, i) => i + 1)).reduce((m, c) => m | (1 << (c - 1)), 0));
    this.pv.pv_offer(u?.choose ? u.prefixes.filter((d) => this.cfg.prefixes[d].enabled).reduce((m, d) => m | (2 << d), u.direct ? 1 : 0) : 0);
  }
  preview(keep, tiles) {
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
    this.pv.pv_set(this.S.twofa0.id, u && (u.twofa || this.cfg.access.twofa_all) ? 1 : 0);
    this.pv.pv_set(this.S.twofa_menu0.id, u?.twofa && u.twofa_menu ? 1 : 0);
    this.pv.pv_set(this.S.keep0.id, this.cfg.channels.reduce((m, c, i) => m | (dom(c.target) === ALARM ? 1 << i : 0), 0));
    this.pv.pv_set(this.S.prefix0.id, this.prefixes().reduce((m, d) => m | (1 << d), 0));
    this.cfg.prefixes.forEach((x, d) => this.pvText(internal['prefix' + d], x.on ? x.name.trim() : ''));
    const now = new Date(), w = this.cfg.weather && this._hass.states[this.cfg.weather], temp = w ? w.attributes.temperature : null;
    this.pv.pv_date?.(Math.round((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.UTC(2020, 0, 1)) / 86400000));
    this.pv.pv_info(now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds(), typeof temp === 'number' ? WEATHER[w.state] || 0 : 0, Math.round(temp || 0));
    this.pv.pv_ring(this.cfg.ring);
    this.pv.pv_wifi(this.wifi ? 1 : 0);
    this.pv.pv_hw?.(this.has('reader') ? 1 : 0, this.has('audio') ? 1 : 0);
    this.pvRules(); this.pvGrid(tiles);
    let [, scene, key] = SCENES.find(([k]) => k === (this.tab === 'grid' ? 'home' : this.scene));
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
    if (Object.keys(d).some((k) => k.startsWith('hw'))) return this.hwInput(el);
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
    if (d.cpin) { this.app.querySelector('#cwarn' + d.cpin).hidden = el.value.trim().length !== 4; return; }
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
      else if (d.s === 'light_login') {
        if (el.checked) for (const t of this.cfg.grid.tiles) if (t.kind === 'channel') t.guard = true;
        this.scene = el.checked ? 'login' : 'light'; this.setSetting(d.s, +el.checked); this.render(); return; }
      else if ((d.s.startsWith('show_') && d.s !== 'show_alloff') || d.s === 'layout' || d.s === 'lang' || d.s === 'nfc_anim') this.scene = 'home';
      else if (d.s === 'scramble') this.scene = 'enter';
      else if (d.s === 'prefix_hint') this.scene = 'hint';
      else if (d.s === 'show_alloff') this.scene = 'light';
      if (s.type === 'int' && el.value === '') return;
      this.keepPv = before === this.scene && !/^(show_|unlock_anim|boot_s|light_login|layout|lang|scramble|nfc_anim|prefix_hint)/.test(d.s);
      this.setSetting(d.s, s.type === 'bool' ? +el.checked : s.type === 'color' ? to565(el.value) : +el.value);
      if (d.s === 'layout' && this.gridOn) { this.tab = 'grid'; this.sel = -1; this.trying = false; window.scrollTo(0, 0); }
      if (d.s === 'lang' || d.s === 'ring_loop' || d.s === 'layout') { this.render(); return; }
      if (s.type === 'volume' || d.s === 'volume') this.app.querySelectorAll('.vol').forEach((row) => {
        const r = row.querySelector('input'), k = r.dataset.s, own = this.setting(k) <= 100;
        if (r !== el) r.value = this.volume(k);
        row.classList.toggle('own', own); row.querySelector('output').textContent = tr(this.volText(k)); row.querySelector('button').hidden = !own;
      });
    } else if (d.p && el.tagName !== 'BUTTON') {
      this.set(d.p, el.type === 'checkbox' ? el.checked : d.b ? el.value === '1' : el.type === 'number' || d.n ? +el.value : el.value);
      const up = this.get(d.p.replace(/\.\w+$/, ''));
      if (d.opt && d.p.endsWith('.delay') && !+el.value) delete up.delay;
      if (/\.twofa$/.test(d.p)) { Object.assign(up, el.checked ? { rfid: true, pin: true } : { twofa_menu: false }); this.keepRender(); return; }
      if (d.re) {
        if ('op' in up) {
          const alarm = dom(up.entity) === ALARM;
          if (alarm !== (up.op in ALARM_OPS) || (up.op === 'pulse' && !this.d.domains.toggle.includes(dom(up.entity)))) up.op = alarm ? 'disarm' : 'auto';
          if (up.op === 'pulse') up.seconds ||= 3; else delete up.seconds;
          if (!alarm) delete up.code;
        } else if (/\.rules\.\d+\.entity$/.test(d.p) && !up.entity) this.get(d.p.replace(/\.\d+\.entity$/, '')).splice(this.get(d.p.replace(/\.\d+\.entity$/, '')).indexOf(up), 1);
        this.keepRender(); return;
      }
      if (/^bell\.replies\.\d\.on$/.test(d.p) || /^(codes|keys|users)\.\d+\.(enabled|duress|own|approve|choose)$/.test(d.p) && !(/^users/.test(d.p) && /enabled$/.test(d.p))) { this.keepRender(); return; }
      const named = /^(codes|prefixes)\.(\d+)\.name$/.exec(d.p);
      if (named) this.app.querySelector(named[1] === 'codes' ? `[data-title="${named[2]}"]` : `[data-ptitle="${named[2]}"]`).textContent = named[1] === 'codes' ? this.codeName(+named[2]) : this.prefixName(+named[2]);
      if (/^grid\.tiles\.\d+\.(guard|round)$/.test(d.p)) { this.keepRender(); return; }
      if (d.p === 'weather') { this.scene = 'home'; this.savebar(); this.preview(); return; }
      if (d.r) {
        const ch = this.get(d.p.replace(/\.\w+$/, ''));
        if (ch.target && !this.d.domains[ch.mode].includes(ch.target.split('.')[0])) ch.target = '';
        if (dom(ch.target) === ALARM && !ch.icon) ch.icon = 7;
        if (this.risky(ch.target)) for (const t of this.cfg.grid.tiles) if (t.kind === 'channel' && this.cfg.channels[t.channel - 1] === ch) t.guard = true;
        this.render(); return;
      }
    } else return;
    if (d.s && this.S[d.s].type === 'color') this.app.querySelectorAll('[data-a=preset]').forEach((b) => b.classList.toggle('on', this.d.schemes[b.dataset.v].colors.every((c, i) => c === this.setting(this.colorKeys()[i]))));
    if (d.trk) { this.keepRender(); return; }
    const gn = this.tab === 'grid' && this.sel >= 0 && this.app.querySelector('#gname'); if (gn) gn.textContent = this.tileName(this.tiles()[this.sel]);
    this.savebar(); this.preview(d.s ? this.keepPv : !d.text);
  }
  onChange(e) {
    const el = e.target, d = el.dataset;
    if (Object.keys(d).some((k) => k.startsWith('hw'))) return this.hwChange(el);
    if (d.tag) {
      const t = this.live.tags.find((x) => x.id === +d.tag), name = el.value.trim();
      if (!t || t.name === name) return;
      this.ws('rename_tag', { entry_id: this.id, tag: t.id, name }).then(() => this.toast('Der Name wurde gespeichert.'), (err) => this.toast(err.message, true));
    }
    else if (d.gadd) { if (el.value) this.addTile(d.gadd, el.value); }
    else if (d.gset) this.gridSet(d.gset, el.value);
    else if (d.gpart) { const t = this.ownTiles()[this.sel], b = +d.gpart, parts = t.parts || 7; t.parts = el.checked ? parts | b : parts & ~b; if (t.parts & 4 && !this.cfg.weather) this.cfg.weather = this.entities(['weather'])[0] || ''; this.render(); }
    else if (d.digit) { this.movePrefix(+d.digit, +el.value); this.render(); }
    else if (d.a === 'verdict') { this.verdict = el.value; if (this.pv) this.pvRules(); }
    else if (d.a === 'scene') { this.scene = el.value; this.focusText = null; this.preview(); }
    else if (d.a === 'term') { if (!this.dirty || ask('Möchtest du die ungespeicherten Änderungen verwerfen?')) this.load(el.value); else el.value = this.id; }
    else if (d.a === 'who') {
      const u = this.cfg.users[this.edit], [kind, ref = ''] = el.value.split(':');
      if (!u.kind) u.enabled = true;
      Object.assign(u, { kind, ref }); this.render();
    } else if (d.add && el.value) {
      const arr = this.get(d.add);
      if (d.kind === 'rule') arr.push({ entity: el.value, invert: false, title: '' });
      else if (d.kind) arr.push({ entity: el.value, op: dom(el.value) === ALARM ? 'disarm' : 'auto' }); else if (!arr.includes(el.value)) arr.push(el.value);
      this.keepRender();
    }
  }
  async onClick(e) {
    const el = e.target.closest('[data-a],[data-c]'); if (!el || (el.matches('select,input') && !el.dataset.c)) return;
    const { a, v, p, c, m } = el.dataset;
    if (c) { if (!(await this.cmd(c, +v || 0, m)) && el.type === 'checkbox') el.checked = !el.checked; return; }
    if (a?.startsWith('hw')) return this.hwClick(a, v, el);
    if (a?.startsWith('g')) return this.gridClick(a, v);
    switch (a) {
      case 'menu': return this.dispatchEvent(new Event('hass-toggle-menu', { bubbles: true, composed: true }));
      case 'tab': this.tab = v; this.edit = -1; this.userTab = 'person'; this.scene = v === 'channels' ? 'light' : v === 'prefixes' ? 'hint' : 'home'; window.scrollTo(0, 0); break;
      case 'whytexts': this.tab = 'texts'; this.edit = -1; this.userTab = 'person'; this.filter = ''; this.open = new Set([WHY_GROUP]); this.scene = 'outtime'; this.focusText = null; window.scrollTo(0, 0); break;
      case 'edit': this.edit = +v; this.userTab = 'person'; window.scrollTo(0, 0); break;
      case 'usertab': this.userTab = v; window.scrollTo(0, 0); break;
      case 'back': this.edit = -1; this.userTab = 'person'; break;
      case 'save': return this.save();
      case 'discard': this.cfg = clone(this.d.config); this.sel = -1; this.cell = null; break;
      case 'chip': { const arr = this.get(p), n = +v; this.set(p, arr.includes(n) ? arr.filter((x) => x !== n) : [...arr, n].sort((x, y) => x - y)); this.keepRender(); return; }
      case 'addcode': {
        const k = this.freeCode(); if (k < 0) return;
        this.cfg.codes[k] = { ...clone(this.d.empty_code), owner: this.edit + 1 };
        this.openCodes.add(k); this.keepRender();
        this.app.querySelector(`[data-p="codes.${k}.name"]`)?.focus(); return;
      }
      case 'setcode': case 'entercode': return this.codePin(+v, a === 'setcode');
      case 'delcode': {
        const k = +v;
        if (!ask(`Möchtest du den Code „${this.codeName(k)}“ löschen?`)) return;
        if (this.stored(k)) {
          if (!this.live.online) return this.toast('Zum Löschen muss das Gerät verbunden sein.', true);
          el.disabled = true;
          if (!(await this.cmd('delete_code', k + 1))) { el.disabled = false; return; }
        }
        this.cfg.codes[k] = clone(this.d.empty_code);
        this.app.querySelector(`details[data-code="${k}"]`)?.remove(); this.openCodes.delete(k);
        if (this.d.config.codes[k].owner) { await this.save(); return; }
        this.keepRender(); return;
      }
      case 'addprefix': {
        const d = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0].find((n) => !this.cfg.prefixes[n].on); if (d === undefined) return;
        this.cfg.prefixes[d] = { ...clone(this.d.empty_prefix), on: true };
        this.render(); this.app.querySelector(`[data-p="prefixes.${d}.name"]`)?.focus(); return;
      }
      case 'allprefix': for (const u of this.cfg.users) if (u.kind && !u.prefixes.includes(+v)) u.prefixes = [...u.prefixes, +v].sort((x, y) => x - y); break;
      case 'delprefix': {
        const d = +v, hit = this.cfg.codes.filter((c) => c.owner && c.target === d);
        if (!ask(hit.length ? `Möchtest du „${this.prefixName(d)}“ entfernen? Codes, die diese Vorwahl auslösen, werden dabei gesperrt.` : `Möchtest du „${this.prefixName(d)}“ entfernen?`)) return;
        this.cfg.prefixes[d] = clone(this.d.empty_prefix);
        for (const x of [...this.cfg.users, ...this.cfg.codes, ...this.cfg.keys]) x.prefixes = x.prefixes.filter((n) => n !== d);
        for (const c of hit) Object.assign(c, { target: this.ownTarget, enabled: false });
        for (const c of this.cfg.keys) if (c.own && c.target === d) c.target = this.ownTarget;
        break;
      }
      case 'addwin': this.get(p).push({ days: [0, 1, 2, 3, 4, 5, 6], start: '', end: '' }); this.keepRender(); return;
      case 'addchan': this.cfg.channels[+v].visible = true; this.render(); this.app.querySelector('#chan' + v)?.scrollIntoView({ block: 'center' }); return;
      case 'delchan': this.cfg.channels[+v] = { target: '', label: '', visible: false, icon: 0, mode: 'toggle', feedback: true, arm: 'away', code: '' }; this.cfg.grid.tiles = this.cfg.grid.tiles.filter((t) => t.channel !== +v + 1); break;
      case 'movetag': {
        const t = this.live.tags.find((x) => x.id === +v), slot = +this.app.querySelector('#move' + v).value;
        if (!t || slot === t.owner) return this.toast('Bitte wähle einen anderen Besitzer aus.', true);
        if (!ask(`Möchtest du „${this.tagName(t)}“ an ${this.owner(slot)} übertragen?`)) return;
        if (this.dirty && !(await this.save())) return;
        try { await this.ws('move_tag', { entry_id: this.id, tag: t.id, slot }); this.toast('Der Schlüssel wurde übertragen.'); }
        catch (err) { this.toast(err.message, true); }
        return;
      }
      case 'del': this.get(p).splice(+v, 1); this.keepRender(); return;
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
        await this.start(() => this.cmd('identify'));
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
        if (this.setting('strong_pin') && weakPin(pin)) return this.toast(WEAK, true);
        if (pin.length === 4 && !ask('Eine 4-stellige PIN ist weniger sicher als eine 6-stellige. Möchtest du sie trotzdem verwenden?')) return;
        if (this.dirty && !(await this.save())) return;
        const btn = this.app.querySelector('[data-a=setpin]');
        btn.disabled = true; btn.textContent = tr('Wird übertragen …');
        try { await this.start(() => this.ws('set_pin', { entry_id: this.id, slot, pin })); this.app.querySelector('#pin').value = ''; this.app.querySelector('#pinwarn').hidden = true; this.toast('Die PIN wurde auf dem Gerät gespeichert.'); }
        catch (err) { this.toast(err.message, true); }
        const b2 = this.app.querySelector('[data-a=setpin]'); if (b2) { b2.disabled = false; b2.textContent = tr('PIN speichern'); this.gate(); }
        return;
      }
      case 'rmuser': {
        const i = this.edit, st = this.live.status, extra = this.live.codes.filter((c) => c.owner === i + 1), creds = extra.length || (st && (st.rfid[i] || st.pin[i]));
        if (!ask('Möchtest du diesen Benutzer entfernen?' + (creds ? ' Seine Schlüssel und seine PIN werden dabei auch vom Gerät gelöscht.' : ''))) return;
        if (creds && !this.live.online) return this.toast('Zum Entfernen muss das Gerät verbunden sein, damit Schlüssel und PIN gelöscht werden können.', true);
        for (const c of extra) if (!(await this.cmd('delete_code', c.id))) return;
        if (st?.rfid[i] && !(await this.cmd('delete_rfid', i + 1))) return;
        if (st?.pin[i] && !(await this.cmd('delete_pin', i + 1))) return;
        this.cfg.users[i] = clone(this.d.empty_user); this.edit = -1;
        this.cfg.codes = this.cfg.codes.map((c) => (c.owner === i + 1 ? clone(this.d.empty_code) : c));
        return this.save();
      }
      case 'export': return this.download(JSON.stringify(this.cfg, null, 2), 'application/json', 'tuerpanel.json');
      case 'import': {
        const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.json';
        inp.onchange = async () => {
          try { const x = JSON.parse(await inp.files[0].text()); if (![3, 4].includes(x.schema) || ![6, this.d.config.users.length].includes(x.users?.length) || ![3, this.d.config.channels.length].includes(x.channels?.length)) throw 0;
            const base = this.d.config;
            this.cfg = { ...clone(base), ...x, schema: 4, sounds: x.sounds || {}, settings: x.settings || {}, texts: x.texts || {},
              users: base.users.map((_, n) => ({ ...clone(this.d.empty_user), ...x.users[n], ...(x.channels.length === 3 && same(x.users[n]?.channels, [1, 2, 3]) ? { channels: clone(this.d.empty_user.channels) } : {}) })),
              channels: base.channels.map((_, n) => ({ target: '', label: '', visible: n < 3, icon: 0, mode: 'toggle', feedback: true, arm: 'away', code: '', ...x.channels[n] })), keys: base.keys.map((_, n) => ({ ...clone(this.d.empty_key), ...x.keys?.[n] })), prefixes: base.prefixes.map((_, n) => ({ ...clone(this.d.empty_prefix), ...x.prefixes?.[n] })), codes: base.codes.map((_, n) => ({ ...clone(this.d.empty_code), ...x.codes?.[n] })), weather: x.weather || '', grid: { rows: x.grid?.rows || 4, tiles: (x.grid?.tiles || []).map((t) => ({ kind: '', x: 0, y: 0, w: 1, h: 1, accent: false, round: false, mini: false, channel: 0, guard: false, entity: '', label: '', ...t })) }, bell: { ...base.bell, players: [], media: '', buttons: true, camera: '', replies: base.bell.replies.map(() => ({ on: false, negative: false })), ...x.bell }, access: { ...base.access, check: true, twofa_all: false, approvers: [], approve_s: 60, ...x.access }, motion: { ...base.motion, ...x.motion } };
            delete this.cfg.managed; this.render(); }
          catch { this.toast('Diese Datei ist keine gültige Sicherung des Türpanels.', true); }
        };
        return inp.click();
      }
      default: return;
    }
    this.render();
  }
  pinHint() { return this.live.activity ?  'Gib die neue PIN mit 4 oder 6 Ziffern jetzt zweimal am Gerät ein. Eine 6-stellige PIN ist sicherer.' : 'Gib die neue PIN mit 4 oder 6 Ziffern jetzt zweimal am Gerät ein. Eine 6-stellige PIN ist sicherer. Das Gerät muss dafür die Startseite anzeigen.'; }
  async codePin(k, here) {
    const pin = this.app.querySelector('#cpin' + k).value.trim();
    if (here && !/^([0-9]{4}|[0-9]{6})$/.test(pin)) return this.toast('Die PIN muss aus 4 oder 6 Ziffern bestehen.', true);
    if (here && this.setting('strong_pin') && weakPin(pin)) return this.toast(WEAK, true);
    if (here && pin.length === 4 && !ask('Eine 4-stellige PIN ist weniger sicher als eine 6-stellige. Möchtest du sie trotzdem verwenden?')) return;
    if (this.dirty && !(await this.save())) return;
    if (!here) {
      if (this.cfg.users[this.edit].enabled && this.cfg.codes[k].enabled && !ask('Dieser Benutzer ist freigegeben. Was jetzt am Gerät eingerichtet wird, ist sofort gültig. Möchtest du fortfahren?')) return;
      return this.start(() => this.cmd('enter_code', k + 1, this.pinHint()));
    }
    const sel = `[data-a=setcode][data-v="${k}"]`, btn = this.app.querySelector(sel);
    btn.disabled = true; btn.textContent = tr('Wird übertragen …');
    try {
      await this.start(() => this.ws('set_code', { entry_id: this.id, code: k + 1, pin }));
      const inp = this.app.querySelector('#cpin' + k); if (inp) { inp.value = ''; this.app.querySelector('#cwarn' + k).hidden = true; }
      this.toast('Die PIN wurde auf dem Gerät gespeichert.');
    } catch (err) { this.toast(err.message, true); }
    const b2 = this.app.querySelector(sel); if (b2) { b2.disabled = false; b2.textContent = tr('PIN speichern'); this.gate(); }
  }
  async cred(v) {
    const slot = this.edit >= 0 ? this.edit + 1 : +this.app.querySelector('#tagowner').value;
    const name = this.app.querySelector('#tagname')?.value.trim() || '';
    if (v.startsWith('delete')) { if (ask(v === 'delete_pin' ? 'Möchtest du diese PIN vom Gerät löschen?' : 'Möchtest du diesen Schlüssel vom Gerät löschen?')) await this.cmd(v, slot, 'Der Löschauftrag wurde an das Gerät gesendet.'); return; }
    if (this.dirty && !(await this.save())) return;
    if (this.cfg.users[slot - 1].enabled && !ask('Dieser Benutzer ist freigegeben. Was jetzt am Gerät eingerichtet wird, ist sofort gültig. Möchtest du fortfahren?')) return;
    const sure = !!this.live.activity;
    if (v !== 'enroll') return this.start(() => this.cmd(v, slot, this.pinHint()));
    try {
      await this.start(() => this.ws('enroll', { entry_id: this.id, slot, name }));
      const inp = this.app.querySelector('#tagname'); if (inp) inp.value = '';
      this.toast(sure ? 'Halte jetzt den Schlüssel an das Gerät.' : 'Halte jetzt den Schlüssel an das Gerät. Das Gerät muss dafür die Startseite anzeigen.');
    } catch (err) { this.toast(err.message, true); }
  }
}
customElements.define('tuerpanel-panel', TuerpanelPanel);
