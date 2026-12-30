// Vorschau für Home Assistant: derselbe Renderer wie in der Firmware, als WebAssembly.
// Bauen: sh tools/build_preview.sh
#define PANEL_HOST
#include "../firmware/esphome/panel.h"
using namespace panel;

namespace panel {
template <class T> bool storage(const char *, T &v, bool wr) { if (!wr) v = T{}; return true; }
bool tag_id(const std::string &key, u8 *out) { memset(out, 0, 16); out[0] = key[0]; return true; }
void salt_bytes(u8 *out) { memset(out, 1, 16); }
static u32 seed = 12345;
u32 random32() { return seed = seed * 1103515245u + 12345u; }
}

#define API extern "C" __attribute__((visibility("default")))

static u8 rgba[PW * PH * 4];
static u8 input[MAX_TEXT + 1];
static u32 clock_ms = 1000;
static int scene = 0, arg = 0;
// Bedienbare Vorschau: Das Terminal läuft wie im Betrieb, Home Assistant wird nachgebildet.
static bool live = false;
static u8 lamps = 1, allowed = 7;
static int verdict = 0;  // 0 = Zutritt gewähren, sonst Text-ID der Ablehnung
static bool pin_ok = false;
static int sound = 0;    // Lautstärke * 1000 + Titel

static void reset() {
  ui.abort_job();
  ui.data = Record{};
  ui.blocked = false; ui.request = 0; ui.up_n = 0; ui.output = Event::NONE;
  ui.menu_login = false; ui.session = 0; ui.allowed = 7; ui.duration = 0; ui.pin_slot = 1;
  ui.dim = false; ui.dim_ms = 0; ui.first_run = false; ui.linked = false;
  ui.twofa_slot = ui.twofa_tag = 0; ui.guard = Guard{}; ui.msg_wait = false;
  ui.net_up = true; ui.hotspot = false; ui.guarded = false; ui.rescue = false;
  ui.load_lang();
}

static void show() {
  reset();
  ui.greet_slot = 1; ui.enroll_slot = 1; ui.cal_ok = true; ui.status = 3;
  ui.lights = 1; ui.active_ring_ms = ui.ring_ms;
  switch (scene) {
    case 0: ui.change(View::HOME); ui.data.pins = 1; ui.render(); break;
    case 1: ui.change(View::GOOD); break;
    case 2: ui.change(View::LIGHT); break;
    case 3: ui.change(View::ENTER); ui.digits = 4; ui.render(); break;
    case 4: ui.change(View::LEARN); break;
    case 5: ui.change(View::WAIT); break;
    case 6: ui.change(View::CAL); break;
    case 7: ui.change(View::HOME); ui.data.pins = 0; ui.render(); break;
    case 8: ui.change(View::PINSET); break;
    case 9: memset(ui.pending, '0', 6); ui.change(View::PINREPEAT); break;
    case 18: memset(ui.pending, '0', 4); ui.pending[4] = 0; ui.change(View::PINREPEAT); break;
    case 10: ui.menu_login = true; ui.change(View::ENTER); break;
    case 19: ui.twofa_slot = 1; ui.twofa_tag = 1; ui.change(View::ENTER); break;
    case 12: ui.seen_tag = -1; ui.seen_slot = 0; ui.change(View::IDENT); break;
    case 13: ui.seen_tag = 1; ui.seen_slot = 1; ui.change(View::IDENT); break;
    case 14: ui.linked = ui.first_run = false; ui.change(View::BOOT); break;
    case 22: ui.guarded = true; ui.net_up = false; ui.hotspot = ui.wifi; ui.status = 1; ui.change(View::BOOT); break;
    case 21: ui.pair_code = 482915; ui.change(View::PAIR); break;
    case 20: ui.progress = 60; ui.change(View::UPDATE); break;
    case 16: case 17: ui.net_up = scene == 17; ui.hotspot = ui.wifi && scene == 16; ui.linked = false; ui.first_run = true; ui.status = scene == 16 ? 1 : 3; ui.change(View::BOOT); break;
    case 15: ui.first_run = false; ui.linked = true; ui.change(View::BOOT); break;
    default:
      if (arg == T_MSG) { memcpy(ui.msg[0], ui.txt(T_MSG), MAX_TEXT + 1); ui.msg[1][0] = 0; ui.msg_style = 0; arg = Panel::MSG; }
      ui.notice = arg; ui.notice_n = 1; ui.back = View::HOME;
      ui.change(View::NOTICE);
  }
}

static void start_live() {
  if (live) return;
  live = true;
  ui.audio.n = 0;
  lamps = ui.lights;
  ui.data.pins = 1;
  tag_id("A", ui.data.tags[0].key); ui.data.tags[0].owner = 1;
  ui.cal_ok = true; ui.status = 3;
  memset(ui.entered, '0', ui.digits);
  if (ui.view == View::NOTICE && !ui.duration) ui.duration = ui.ringing() ? ui.active_ring_ms + 1000 : ui.opt(S_NOTICE_S) * 1000u;
  if (ui.view == View::GOOD) ui.duration = ui.opt(S_WELCOME_S) * 1000u;
  if (ui.checking() && !ui.request) ui.start_request(1, 0, 1);
  if (ui.view == View::WAIT) { ui.target = View::ENTER; ui.begin_job(); }
  if (ui.view == View::BOOT) ui.heard = true;
}

static void take_sound() {
  int vol = 0;
  for (int i = 0; i < ui.audio.n; ++i) {
    if (ui.audio.q[i].cmd == 0x06) vol = (ui.audio.q[i].arg * 100 + 15) / 30;
    if (ui.audio.q[i].cmd == 0x12) sound = vol * 1000 + ui.audio.q[i].arg;
  }
  ui.audio.n = 0;
}

static void card(const char *id) {
  std::string key;
  key.push_back(id[0]);
  ui.tag(key, clock_ms);
}

static void run_live() {
  u32 gone = clock_ms - ui.since;
  if (ui.view == View::WAIT && gone >= 700) {
    // In der Vorschau gilt jede PIN mit 4 oder 6 Ziffern.
    ui.work(100000);
    if (ui.target == View::ENTER) {
      memcpy(ui.data.verifier[0], ui.job.result, 32);
      if (!pin_ok) ui.data.verifier[0][0] ^= 1;
    }
  }
  if (ui.checking() && ui.request && gone >= 1000) {
    int r = ui.request, off = ui.req_off(), reply = r;
    if (verdict) {
      reply = r + 8000000;
      const int why[4] = {T_OUTTIME, T_EXPIRED, T_DISABLED, T_CONDITION};
      for (int i = 0; i < 4; ++i) if (verdict == why[i]) reply = proto::DENY_WHY[i] + off;
    } else if (ui.req_kind < 2 && ui.bit(S_TWOFA0, 0) && r < ext::TWOFA) reply = r + 8000000;
    else if (ui.req_kind >= 2) reply = proto::MENU_GRANT + allowed * 400000 + off;
    ui.answer(reply, clock_ms);
  }
  if (ui.view == View::BOOT && !ui.linked && gone >= 2500) { ui.status = 3; ui.heard = true; if (ui.wifi) ui.set_net(true, false); }
  ui.tick(clock_ms, lamps);
  switch (ui.pop()) {
    case Event::CH1: lamps ^= 1; break;
    case Event::CH2: lamps ^= 2; break;
    case Event::CH3: lamps ^= 4; break;
    case Event::ALL_OFF: lamps &= ~ui.switchable(); break;
    default: break;
  }
  ui.up_n = 0;
  take_sound();
}

API int pv_width() { return PW; }
API int pv_height() { return PH; }
API int pv_units() { return H; }
API void pv_init() { ui.setup(clock_ms); }
API u8 *pv_input() { return input; }
API u8 *pv_pixels() { return rgba; }
API void pv_text(int id) { if (id >= 0 && id < TEXT_COUNT) memcpy(ui.cfg.text[id], input, MAX_TEXT + 1); }
API void pv_set(int id, int v) { if (id >= 0 && id < SETTING_COUNT) ui.cfg.set[id] = v; }
API void pv_info(int secs, int weather, int temp) { ui.now = clock_ms; ui.set_clock(secs); ui.weather = weather; ui.temp = temp; ui.weather_at = clock_ms; }
API void pv_wifi(int on) { if (on && !ui.wifi) ui.use_wifi("tuerpanel-a1b2c3"); else if (!on && ui.wifi) { ui.wifi = false; ui.lang = -1; } }
API void pv_ring(int s) { ui.set_ring_seconds(s); }
// Liefert 1, wenn ein Text gekürzt werden musste.
API int pv_show(int s, int a) { live = false; sound = 0; scene = s; arg = a; ui.now = clock_ms; show(); return ui.paint.cut; }

// Lässt dt Millisekunden vergehen. Liefert 1, wenn sich das Bild geändert hat.
API int pv_step(int dt) {
  clock_ms += dt; ui.now = clock_ms;
  if (live) run_live();
  else {
    if (ui.countdown() == 0) show();
    ui.info_tick();
    ui.animate();
  }
  if (!ui.paint.busy()) return 0;
  while (ui.paint.busy())
    ui.paint.tick([](int x, int y, int w, int h, const u8 *d) {
      for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i, d += 2) {
        int v = d[0] << 8 | d[1];
        u8 *p = rgba + 4 * ((y + j) * PW + x + i);
        p[0] = (v >> 11) * 255 / 31; p[1] = ((v >> 5) & 63) * 255 / 63; p[2] = (v & 31) * 255 / 31; p[3] = 255;
      }
    });
  return 1;
}

// ---- Bedienung ----
API void pv_touch(int x, int y) {
  if (ui.view == View::CAL || ui.view == View::FATAL || ui.view == View::UPDATE || ui.view == View::PAIR) return;
  start_live();
  pin_ok = ui.pin_ready();
  ui.touch(x, y, clock_ms);
}
API void pv_card(int known) {
  if (ui.view == View::CAL || ui.view == View::FATAL || ui.view == View::UPDATE || ui.view == View::PAIR) return;
  start_live();
  if (ui.view == View::LEARN) { for (int i = 1; i < TAGS; ++i) ui.data.tags[i] = Tag{}; card("B"); return; }
  card(known ? "A" : "Z");
}
API void pv_answer(int v) { start_live(); ui.answer(v, clock_ms); }
API void pv_rules(int why, int mask) { verdict = why; allowed = mask & 7; }
// 0 = feste Ansicht, 1 = in Bedienung, 2 = es klingelt
API int pv_mode() { return !live ? 0 : ui.ringing() ? 2 : 1; }
API int pv_sound() { int s = sound; sound = 0; return s; }
// Übernimmt geänderte Einstellungen, ohne die laufende Bedienung abzubrechen.
API int pv_refresh() { ui.load_lang(); if (ui.view == View::HOME) { ui.anim_done = false; ui.anim_frame = -1; } ui.render(); return ui.paint.cut; }
