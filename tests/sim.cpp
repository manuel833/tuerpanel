// Host-Simulator der Firmware. Liest Befehle zeilenweise und meldet Zustände.
// c++ -std=c++17 -O1 -o sim tests/sim.cpp
#define PANEL_HOST
#include "../firmware/esphome/panel.h"
#include <cstdio>
#include <iostream>
#include <map>
#include <new>
#include <sstream>
#include <vector>
#include <algorithm>
using namespace panel;

std::map<std::string, std::vector<u8>> nvs;
u32 seed = 12345;
namespace panel {
template <class T> bool storage(const char *k, T &v, bool wr) {
  auto &b = nvs[k];
  if (wr) { b.assign((u8 *)&v, (u8 *)&v + sizeof(T)); return true; }
  if (b.empty()) { v = T{}; return true; }
  if (b.size() != sizeof(T)) return false;
  memcpy((void *)&v, b.data(), sizeof(T));
  return true;
}
bool tag_id(const std::string &key, u8 *out) { memset(out, 0, 16); memcpy(out, key.c_str(), std::min<size_t>(16, key.size())); return true; }
void salt_bytes(u8 *out) { memset(out, ++seed & 255, 16); }
u32 random32() { return seed = seed * 1103515245u + 12345u; }
}

u32 t = 3000;
u8 lamps = 0;
bool rang = false, stall = false, pir = false;
u8 screen[PH][PW][3];
long sent = 0;

// Überträgt die gezeichneten Bereiche wie auf dem echten Display.
void flush() {
  ui.paint.tick([](int x, int y, int w, int h, const u8 *d) {
    sent += w * h;
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i, d += 2) {
      int v = d[0] << 8 | d[1];
      u8 *px = screen[y + j][x + i];
      px[0] = (v >> 11) * 255 / 31; px[1] = ((v >> 5) & 63) * 255 / 63; px[2] = (v & 31) * 255 / 31;
    }
  });
}

void step(u32 ms) {
  t += ms;
  if (!stall) ui.work(500);
  ui.sense(pir, t);
  ui.tick(t, lamps);
  int up = ui.next_uplink(t);
  if (up >= 0) printf("up %d\n", up);
  if (rang != ui.ringing()) { rang = ui.ringing(); printf("bell %d\n", rang); }
  u8 f[10];
  if (ui.audio.next(t, f)) {
    u16 sum = f[7] << 8 | f[8]; for (int i = 1; i < 7; ++i) sum += f[i];
    if (f[0] != 0x7E || f[9] != 0xEF || sum) printf("badframe\n");
    printf("df %d %d\n", f[3], f[5] << 8 | f[6]);
  }
  flush();
  switch (ui.pop()) {
    case Event::GRANT: printf("grant\n"); break;
    case Event::CH1: lamps ^= 1; printf("lamps %d\n", lamps); break;
    case Event::CH2: lamps ^= 2; printf("lamps %d\n", lamps); break;
    case Event::CH3: lamps ^= 4; printf("lamps %d\n", lamps); break;
    case Event::ALL_OFF: lamps &= ~ui.switchable(); printf("lamps %d\n", lamps); break;
    default: break;
  }
}
void advance(u32 ms) { while (ms) { u32 d = std::min<u32>(ms, 20); step(d); ms -= d; } }
void tap(int x, int y) { advance(300); ui.wake(t); ui.touch(x, y, t); advance(50); }
void code(const std::string &c) {
  for (char ch : c) { int a = ch - '0', k = 0; while (ui.keys[k] != a) ++k; if (k == 9) k = 10; tap(45 + 75 * (k % 3), Panel::KEY_Y + Panel::KEY_H / 2 + Panel::KEY_H * (k / 3)); }
  tap(195, Panel::KEY_Y + Panel::KEY_H * 7 / 2); advance(200);
}
void boot() {
  ui.~Panel(); new (&ui) Panel();
  ui.setup(t); ui.health(true, true);
}

int main() {
  boot();
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    std::string cmd, arg; int a = 0, b = 0;
    in >> cmd;
    if (cmd == "cal") {
      int pts[4][2] = {{300, 300}, {3700, 300}, {3700, 3700}, {300, 3700}};
      for (auto &p : pts) { advance(500); ui.raw(p[0], p[1], t); }
    } else if (cmd == "ans") { in >> a; ui.answer(a, t); advance(400); }
    else if (cmd == "wait") { in >> a; advance(a); }
    else if (cmd == "tap") { in >> a >> b; tap(a, b); }
    else if (cmd == "box") { in >> a; auto r = ui.home_box(a); printf("box %d %d %d %d\n", r.x, r.y, r.w, r.h); }
    else if (cmd == "code") { in >> arg; code(arg); }
    else if (cmd == "card") { in >> arg; advance(300); ui.wake(t); ui.tag(arg, t); advance(100); }
    else if (cmd == "lamps") { in >> a; lamps = a; advance(50); }
    else if (cmd == "boot") boot();
    else if (cmd == "start") { in >> a; ui.~Panel(); new (&ui) Panel(); ui.setup(t); ui.start_boot(); ui.health(true, a); }
    else if (cmd == "fresh") { nvs.clear(); ui.~Panel(); new (&ui) Panel(); ui.setup(t); ui.start_boot(); ui.health(true, false); }
    else if (cmd == "raw") { in >> a >> b; ui.raw(a, b, t); advance(100); }
    else if (cmd == "alive") { in >> a; ui.alive_ms = a; }
    else if (cmd == "frames") {
      // Vergleicht jeden teilweise gezeichneten Animationsschritt mit einem vollständigen Neuaufbau.
      in >> a; static u8 before[sizeof(screen)]; int bad = 0;
      for (int k = 0; k < a / 20; ++k) {
        sent = 0; advance(20); if (!sent || ui.anim_last != t) continue; memcpy(before, screen, sizeof(screen)); ui.render(); flush();
        if (memcmp(before, screen, sizeof(screen))) bad++;
      }
      printf("frames %d\n", bad);
    }
    else if (cmd == "join") ui.health(true, true);
    else if (cmd == "wifi") { ui.use_wifi("tuerpanel-a1b2c3"); ui.load_lang(); ui.render(); flush(); printf("pass %s\n", ui.net_pass); }
    else if (cmd == "net") { in >> a >> b; ui.set_net(a, b); advance(100); }
    else if (cmd == "same") { static u8 before[sizeof(screen)]; while (ui.paint.busy()) flush(); memcpy(before, screen, sizeof(screen)); ui.render(); while (ui.paint.busy()) flush(); printf("same %d\n", memcmp(before, screen, sizeof(screen)) ? 0 : 1); }
    else if (cmd == "again") { ui.mark_paired(1); ui.start_boot(); }
    else if (cmd == "pair") { in >> a; if (a == -2) ui.end_pair(t); else ui.show_pair(a, t); advance(100); }
    else if (cmd == "unpair") { ui.set_unpaired(true, t); advance(100); }
    else if (cmd == "guard") { in >> a; ui.set_guarded(a); advance(100); }
    else if (cmd == "own") { std::getline(in >> std::ws, arg); printf("own %d\n", ui.set_own((const u8 *)arg.data(), arg.size()) ? 1 : 0); }
    else if (cmd == "ap") printf("ap %s %s\n", ui.ap_pass() ? ui.ap_pass() : "-", *ui.shown_pass() ? ui.shown_pass() : "-");
    else if (cmd == "rescue") { printf("rescue %d\n", ui.start_rescue(t) ? 1 : 0); advance(100); }
    else if (cmd == "help") { ui.show_net(t); advance(100); }
    else if (cmd == "upd") { in >> a; if (a < 0) ui.end_update(t); else if (ui.view == View::UPDATE) ui.set_progress(a, t); else if (ui.can_update()) ui.begin_update(t); advance(100); }
    else if (cmd == "keys") { printf("keys "); for (u8 k : ui.keys) printf("%d", k); printf("\n"); }
    else if (cmd == "moved") { in >> a; sent = 0; advance(a); printf("moved %ld\n", sent); }
    else if (cmd == "ops") { ui.render(); printf("ops %d\n", ui.paint.used); flush(); }
    else if (cmd == "pir") { in >> a; pir = a; advance(100); }
    else if (cmd == "dim") printf("dim %d\n", ui.dim ? 1 : 0);
    else if (cmd == "oldcfg") {
      // Gespeicherte Einstellungen im Stand 0.5.0.
      ui.cfg.store(); BaseConfig c; storage("cfg", c, false);
      for (int i = S_VOL_RING; i < SETTING_SLOTS; ++i) c.set[i] = 0;
      nvs.erase("cfg2"); storage("cfg", c, true); boot();
    }
    else if (cmd == "old") {
      // Bestand im Format bis 0.4.2 anlegen.
      nvs.erase("creds2"); OldRecord o; tag_id("A", o.keys[1]);
      o.pins = 1 << 2; o.failed = 1; storage("creds", o, true); boot();
    }
    else if (cmd == "cut") { ui.render(); printf("cut %d\n", ui.paint.cut ? 1 : 0); flush(); }
    else if (cmd == "stall") { in >> a; stall = a; }
    else if (cmd == "kdf") {
      in >> arg >> a; Kdf k; u8 salt[16], out[32];
      for (int i = 0; i < 16; ++i) salt[i] = i * 17;
      k.begin((const u8 *)arg.c_str(), salt, a); k.step(a); k.result(out);
      printf("kdf "); for (u8 c : out) printf("%02x", c); printf("\n");
    }
    else if (cmd == "redraw") {
      // Misst die übertragenen Pixel und vergleicht mit einem vollständigen Neuaufbau.
      static u8 before[sizeof(screen)];
      flush(); memcpy(before, screen, sizeof(screen));
      ui.render(); sent = 0; flush();
      printf("redraw %ld %d\n", sent, memcmp(before, screen, sizeof(screen)) ? 1 : 0);
    }
    else if (cmd == "cost") {
      in >> a; ui.answer(a, t); sent = 0; flush(); printf("cost %ld\n", sent);
    }
    else if (cmd == "left") printf("left %d\n", ui.countdown());
    else if (cmd == "state") printf("state %d %d %u %d %u\n", (int)ui.view, (int)ui.notice, ui.request, ui.session, ui.cfg.hash());
    else if (cmd == "shot") {
      in >> arg;
      while (ui.paint.busy()) flush();
      FILE *f = fopen(arg.c_str(), "wb");
      fprintf(f, "P6 %d %d 255\n", PW, PH);
      fwrite(screen, 1, sizeof(screen), f);
      fclose(f);
    }
    printf(".\n");
    fflush(stdout);
  }
}
