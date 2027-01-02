#pragma once
#include "panel_art.h"
#include "panel_config.h"
#include <cmath>
#include <cstring>
#include <initializer_list>

namespace panel {
using namespace art;
using u8 = uint8_t;
using u16 = uint16_t;
using u32 = uint32_t;

// Texte liegen intern als Zeichencodes 1..127 vor, 0 beendet.
inline int code_len(const u8 *s, int max = MAX_TEXT) { int n = 0; while (n < max && s[n]) ++n; return n; }

inline int encode_utf8(const char *src, u8 *dst, int max = MAX_TEXT) {
  int n = 0;
  const u8 *p = (const u8 *)src;
  while (*p && n < max) {
    u32 cp = *p++;
    if (cp >= 0xE0) { cp = ((cp & 15) << 12) | ((p[0] & 63) << 6) | (p[1] & 63); p += 2; }
    else if (cp >= 0xC0) { cp = ((cp & 31) << 6) | (p[0] & 63); p += 1; }
    u8 code = '?' - 31;
    if (cp >= 32 && cp < 127) code = cp - 31;
    else for (int i = 0; i < 32; ++i) if (EXTRA_CHARS[i] == cp) { code = 96 + i; break; }
    dst[n++] = code;
  }
  dst[n] = 0;
  return n;
}

inline u16 blend(u16 bg, u16 fg, int a) {  // a: 0..16
  if (a <= 0) return bg;
  if (a >= 16) return fg;
  u32 b = (bg | (u32(bg) << 16)) & 0x07E0F81F, f = (fg | (u32(fg) << 16)) & 0x07E0F81F;
  u32 r = ((((f - b) * a) >> 4) + b) & 0x07E0F81F;
  return u16(r | (r >> 16));
}

// Ganzzahlige Wurzel. Der ESP32-H2 hat keine FPU, deshalb rechnet der Renderer mit Festkomma (1/16 Pixel).
inline int isqrt(u32 v) {
  u32 r = 0, bit = 1u << 30;
  while (bit > v) bit >>= 2;
  while (bit) {
    if (v >= r + bit) { v -= r + bit; r = (r >> 1) + bit; } else r >>= 1;
    bit >>= 2;
  }
  return int(r);
}

// Die Oberfläche wird in Einheiten mit 240 Einheiten Breite entworfen.
// Schriften, Symbole und Hintergrund liegen bereits in voller Auflösung vor.
#ifdef PANEL_SMALL
// 2,8"-Display: 240x320 Pixel, eine Einheit je Pixel.
constexpr bool SMALL = true;
constexpr int W = 240, H = 320, PW = 240, PH = 320;
constexpr float K = 1.0f;
inline int px(int v) { return v; }
inline int units(int v) { return v; }
#else
// 4,0"-Display: 240x360 Einheiten werden mit 4/3 auf 320x480 Pixel gezeichnet.
constexpr bool SMALL = false;
constexpr int W = 240, H = 360, PW = 320, PH = 480;
constexpr float K = 4.0f / 3.0f;
inline int px(int v) { return v >= 0 ? (v * 4 + 1) / 3 : -((-v * 4 + 1) / 3); }
inline int units(int v) { return (v * 3 + 3) / 4; }
#endif
// Wählt ein Maß je nach Display.
constexpr int pick(int large, int small) { return SMALL ? small : large; }

inline int text_px(const Font &f, const u8 *s, int n) {
  int w = 0;
  for (int i = 0; i < n; ++i) w += f.glyphs[s[i] - 1].adv;
  return w;
}
inline int text_width(const Font &f, const u8 *s, int n) { return units(text_px(f, s, n)); }

enum Align { LEFT, CENTER, RIGHT };

struct Op {
  u8 kind, r;
  int16_t x, y, w, h;
  u16 color;
  const void *ptr;
  const u8 *data;
  int16_t a0, a1, b0, b1;
};

// Zeichnet eine Liste von Formen und Texten in Streifen zu acht Zeilen.
struct Painter {
  static constexpr int MAX_OPS = 110, POOL = 700;
  Op ops[MAX_OPS];
  u8 pool[POOL];
  int used = 0, pooled = 0, line = PH, limit = PH, x0 = 0, x1 = PW;
  u16 bg = 0x10C5;
  int dim = 0;  // 0 aus, 1..4 Stufen
  const u8 *sp = nullptr; int count = 0; bool run = false; u16 val = 0;
  alignas(4) u16 pixels[PW * 8]{};
  // Prüfsummen der angezeigten Kacheln (16x8). Nur geänderte Kacheln gehen an das Display.
  u32 tiles[PH / 8][PW / 16]{};
  bool known = false;
  bool cut = false;  // Ein Text musste gekürzt werden.
  bool flip = false;  // Bild um 180° drehen.

  bool busy() const { return line < limit; }
  void reset() {
    used = pooled = 0; cut = false; sp = s_sky.data; count = 0;
    line = 0; limit = PH; x0 = 0; x1 = PW;
  }
  // Beschränkt das Zeichnen auf einen Ausschnitt, auf ganze Kacheln ausgerichtet.
  void clip(int from, int to, int left, int right) {
    from = px(from); to = px(to); left = px(left); right = px(right);
    line = from < 0 ? 0 : from & ~7; limit = to > PH ? PH : (to + 7) & ~7;
    x0 = left < 0 ? 0 : left & ~15; x1 = right > PW ? PW : (right + 15) & ~15;
  }
  void push(Op o) { if (used < MAX_OPS) ops[used++] = o; }
  void sprite() { push({0, 0, 0, 0, int16_t(s_sky.w), int16_t(s_sky.h), 0, nullptr, nullptr, 0, 0, 0, 0}); }
  void box(int x, int y, int w, int h, int r, u16 c) {
    if (r * 2 > w) r = w / 2;
    if (r * 2 > h) r = h / 2;
    push({1, u8(r), int16_t(x), int16_t(y), int16_t(w), int16_t(h), c, nullptr, nullptr, 0, 0, 0, 0});
  }
  void rect(int x, int y, int w, int h, int r, u16 c) { box(px(x), px(y), px(x + w) - px(x), px(y + h) - px(y), px(r), c); }
  // Trapez um die Mitte cx, halbe Breite top oben und bottom unten.
  void taper(int cx, int y, int h, int top, int bottom, u16 c) { push({6, 0, int16_t(px(cx)), int16_t(px(y)), int16_t(px(top)), int16_t(px(y + h) - px(y)), c, nullptr, nullptr, int16_t(px(bottom)), 0, 0, 0}); }
  void circle(int x, int y, int r, u16 c) { r = px(r); box(px(x) - r, px(y) - r, 2 * r, 2 * r, r, c); }
  void icon(const Mask &m, int cx, int cy, u16 c) { push({2, 0, int16_t(px(cx) - m.w / 2), int16_t(px(cy) - m.h / 2), m.w, m.h, c, nullptr, m.data, 0, 0, 0, 0}); }

  // Linie mit runden Enden und Dicke th.
  void seg(float ax, float ay, float bx, float by, float th, u16 c) {
    push({4, u8(th * 8 * K), int16_t(ax * 16 * K), int16_t(ay * 16 * K), int16_t(bx * 16 * K), int16_t(by * 16 * K), c, nullptr, nullptr, 0, 0, 0, 0});
  }
  // Kreisbogen. Winkel in Grad, 0 = oben, im Uhrzeigersinn.
  void arc(int cx, int cy, int r, int th, float from, float sweep, u16 c) {
    if (sweep <= 0) return;
    Op o{5, u8(th * 8 * K), int16_t(px(cx)), int16_t(px(cy)), int16_t(px(r)), 0, c, nullptr, nullptr, 0, 0, 0, 0};
    if (sweep < 360) {
      float s = from * 0.0174533f, e = (from + sweep) * 0.0174533f;
      o.h = sweep > 180 ? 2 : 1;
      o.a0 = int16_t(sinf(s) * 256); o.a1 = int16_t(-cosf(s) * 256);
      o.b0 = int16_t(sinf(e) * 256); o.b1 = int16_t(-cosf(e) * 256);
    }
    push(o);
  }

  // Eine Zeile, vertikal auf cy zentriert. Zu lange Texte werden gekürzt.
  void text(const Font &f, const u8 *s, int n, int x, int cy, int maxw, u16 c, Align a = LEFT) {
    text_at(f, s, n, px(x), px(cy), px(maxw), c, a);
  }
  void text_at(const Font &f, const u8 *s, int n, int x, int cy, int maxw, u16 c, Align a) {
    if (n <= 0 || pooled + n + 2 > POOL) return;
    u8 *dst = pool + pooled;
    memcpy(dst, s, n);
    int w = text_px(f, dst, n);
    if (w > maxw) {
      cut = true;
      const u8 dots = 96 + 27;  // …
      int dw = f.glyphs[dots - 1].adv;
      while (n > 0 && w + dw > maxw) w -= f.glyphs[dst[--n] - 1].adv;
      dst[n++] = dots; w += dw;
    }
    pooled += n;
    if (a == CENTER) x -= w / 2; else if (a == RIGHT) x -= w;
    push({3, 0, int16_t(x), int16_t(cy + f.mid), int16_t(w), int16_t(n), c, &f, dst, 0, 0, 0, 0});
  }
  void fit(std::initializer_list<const Font *> fonts, const u8 *s, int x, int cy, int maxw, u16 c, Align a = CENTER) {
    int n = code_len(s);
    const Font *pick = nullptr;
    for (auto f : fonts) { pick = f; if (text_px(*f, s, n) <= px(maxw)) break; }
    text(*pick, s, n, x, cy, maxw, c, a);
  }
  // Länge der nächsten Zeile. Wörter, die allein zu breit sind, werden getrennt.
  // Ab hier in Pixeln.
  static int wrap(const Font &f, const u8 *s, int n, int maxw, bool *split = nullptr) {
    int end = 0, brk = -1, w = 0;
    while (end < n && (w += f.glyphs[s[end] - 1].adv) <= maxw) { if (s[end] == 1) brk = end; ++end; }
    if (end == n || s[end] == 1) return end ? end : 1;
    if (brk > 0) return brk;
    if (split) *split = true;
    return end ? end : 1;
  }
  // Anzahl der Zeilen oder 0, wenn der Text nicht sauber in maxlines passt.
  static int count_lines(const Font &f, const u8 *s, int n, int maxw, int maxlines) { return count_px(f, s, n, px(maxw), maxlines); }
  static int count_px(const Font &f, const u8 *s, int n, int maxw, int maxlines) {
    int pos = 0, lines = 0; bool split = false;
    while (pos < n) {
      pos += wrap(f, s + pos, n - pos, maxw, &split);
      if (split || ++lines > maxlines) return 0;
      while (pos < n && s[pos] == 1) ++pos;
    }
    return lines;
  }
  void lines_at(const Font &f, const u8 *s, int n, int x, int cy, int maxw, u16 c, int lines, Align a) {
    int pos = 0;
    for (int l = 0; l < lines && pos < n; ++l) {
      int end = l < lines - 1 ? wrap(f, s + pos, n - pos, maxw) : n - pos;
      text_at(f, s + pos, end, x, cy + l * f.line, maxw, c, a);
      pos += end;
      while (pos < n && s[pos] == 1) ++pos;
    }
  }
  // Absatz, dessen erste Zeile bei cy liegt.
  void para(const Font &f, const u8 *s, int cx, int cy, int maxw, u16 c, int lines = 3) {
    lines_at(f, s, code_len(s), px(cx), px(cy), px(maxw), c, lines, CENTER);
  }
  // Größte Schrift, die einzeilig passt. Sonst Umbruch in den Schriften ab Index wrap_from,
  // vertikal um cy zentriert (top: cy ist die erste Zeile). Liefert die Zeilenzahl.
  int block(std::initializer_list<const Font *> fonts, int wrap_from, const u8 *s, int x, int cy, int maxw, u16 c,
            int maxlines = 2, Align a = CENTER, bool top = false) {
    int n = code_len(s);
    if (!n) return 0;
    x = px(x); cy = px(cy); maxw = px(maxw);
    for (auto f : fonts) if (text_px(*f, s, n) <= maxw) { text_at(*f, s, n, x, cy, maxw, c, a); return 1; }
    const Font *pick = nullptr; int lines = 0, i = 0;
    for (auto f : fonts) {
      if (i++ < wrap_from) continue;
      pick = f;
      if ((lines = count_px(*f, s, n, maxw, maxlines))) break;
    }
    if (!lines) lines = maxlines;
    lines_at(*pick, s, n, x, top ? cy : cy - (lines - 1) * pick->line / 2, maxw, c, lines, a);
    return lines;
  }

  static int nib(const u8 *d, int i) { return (i & 1) ? d[i >> 1] & 15 : d[i >> 1] >> 4; }
  static void mask_row(u16 *row, const u8 *d, int w, int my, int x0, u16 c) {
    for (int i = 0; i < w; ++i) {
      int x = x0 + i;
      if (x < 0 || x >= PW) continue;
      int a = nib(d, my * w + i);
      if (a) row[x] = blend(row[x], c, a + (a >> 3));
    }
  }
  void draw(const Op &o, int y, u16 *row) {
    switch (o.kind) {
      case 0:
        if (y >= o.h) return;
        for (int x = 0; x < PW; ++x) {
          if (!count) { u8 cmd = *sp++; run = cmd >= 128; count = (cmd & 127) + 1; if (run) { val = sp[0] | (sp[1] << 8); sp += 2; } }
          --count;
          if (!run) { val = sp[0] | (sp[1] << 8); sp += 2; }
          row[x] = val;
        }
        return;
      case 1: {
        int ly = y - o.y;
        if (ly < 0 || ly >= o.h) return;
        int r = o.r, dy = 0;
        if (ly < r) dy = (r - ly) * 16 - 8; else if (ly >= o.h - r) dy = (ly - (o.h - r)) * 16 + 8;
        int l = o.x < x0 ? x0 : o.x, e = o.x + o.w > x1 ? x1 : o.x + o.w;
        for (int x = l; x < e; ++x) {
          int dx = 0;
          if (dy) {
            int i = x - o.x;
            if (i < r) dx = (r - i) * 16 - 8; else if (i >= o.w - r) dx = (i - (o.w - r)) * 16 + 8;
          }
          if (dx) {
            int d2 = dx * dx + dy * dy, in = r * 16 - 8, out = r * 16 + 8;
            if (d2 >= out * out) continue;
            row[x] = d2 <= in * in ? o.color : blend(row[x], o.color, out - isqrt(d2));
          } else row[x] = o.color;
        }
        return;
      }
      case 4: {
        int th = o.r, py = y * 16;
        int top = o.y < o.h ? o.y : o.h, bot = o.y < o.h ? o.h : o.y;
        if (py < top - th - 8 || py > bot + th + 8) return;
        int l = ((o.x < o.w ? o.x : o.w) - th) / 16 - 1, r = ((o.x < o.w ? o.w : o.x) + th) / 16 + 1;
        if (l < x0) l = x0;
        if (r >= x1) r = x1 - 1;
        int vx = (o.w - o.x) / 4, vy = (o.h - o.y) / 4, len = vx * vx + vy * vy;
        int in = th > 8 ? (th - 8) * (th - 8) : 0, out = (th + 8) * (th + 8);
        for (int x = l; x <= r; ++x) {
          int px = x * 16 - o.x, qy = py - o.y;
          int k = len ? ((px / 4) * vx + (qy / 4) * vy) * 256 / len : 0;
          k = k < 0 ? 0 : k > 256 ? 256 : k;
          int dx = px - (o.w - o.x) * k / 256, dy = qy - (o.h - o.y) * k / 256;
          int d2 = dx * dx + dy * dy;
          if (d2 >= out) continue;
          row[x] = d2 <= in ? o.color : blend(row[x], o.color, th + 8 - isqrt(d2));
        }
        return;
      }
      case 5: {
        int th = o.r, rad = o.w * 16, dy = (y - o.y) * 16 + 8, out = rad + th + 8, in = rad - th - 8;
        if (dy > out || dy < -out) return;
        int span = isqrt(out * out - dy * dy) / 16 + 1;
        int hole = (in > 0 && dy < in && dy > -in) ? isqrt(in * in - dy * dy) / 16 - 1 : -1;
        int full = th > 8 ? th - 8 : 0;
        for (int x = o.x - span; x <= o.x + span; ++x) {
          if (hole > 0 && x == o.x - hole) x = o.x + hole;
          if (x < x0 || x >= x1) continue;
          int dx = (x - o.x) * 16 + 8;
          if (o.h) {
            bool after = o.a0 * dy - o.a1 * dx >= 0, before = dx * o.b1 - dy * o.b0 >= 0;
            if (o.h == 1 ? !(after && before) : !(after || before)) continue;
          }
          int d = isqrt(dx * dx + dy * dy) - rad;
          if (d < 0) d = -d;
          if (d >= th + 8) continue;
          row[x] = d <= full ? o.color : blend(row[x], o.color, th + 8 - d);
        }
        return;
      }
      case 6: {
        int ly = y - o.y;
        if (ly < 0 || ly >= o.h) return;
        int half = o.w * 16 + (o.a0 - o.w) * 16 * (2 * ly + 1) / (2 * o.h);
        int l = o.x - half / 16 - 1, e = o.x + half / 16 + 1;
        if (l < x0) l = x0;
        if (e >= x1) e = x1 - 1;
        for (int x = l; x <= e; ++x) {
          int d = (x - o.x) * 16 + 8;
          if (d < 0) d = -d;
          row[x] = blend(row[x], o.color, half - d + 8);
        }
        return;
      }
      case 2:
        if (y >= o.y && y < o.y + o.h) mask_row(row, o.data, o.w, y - o.y, o.x, o.color);
        return;
      case 3: {
        if (y < o.y - 56 || y > o.y + 20 || o.x >= x1 || o.x + o.w + 10 < x0) return;
        const Font &f = *(const Font *)o.ptr;
        int x = o.x;
        for (int i = 0; i < o.h; ++i) {
          const Glyph &g = f.glyphs[o.data[i] - 1];
          int gy = y - (o.y + g.y);
          if (gy >= 0 && gy < g.h) mask_row(row, f.data + g.off, g.w, gy, x + g.x, o.color);
          x += g.adv;
        }
        return;
      }
    }
  }
  template <class Put> void tick(Put put) {
    int w = x1 - x0;
    bool full = x0 == 0 && x1 == PW && line == 0 && limit == PH;
    while (line < limit) {
      int end = line + 8 < limit ? line + 8 : limit;
      for (int y = line; y < end; ++y) {
        u16 *row = pixels + PW * (y - line);
        for (int i = x0; i < x1; ++i) row[i] = bg;
        for (int i = 0; i < used; ++i) draw(ops[i], y, row);
        u16 *dst = pixels + w * (y - line);
        for (int i = x0; i < x1; ++i) {
          u16 v = row[i];
          switch (dim) {
            case 1: v = (v >> 1) & 0x7BEF; break;
            case 2: v = (v >> 2) & 0x39E7; break;
            case 3: v = (v >> 3) & 0x18E3; break;
            case 4: v = 0; break;
          }
          dst[i - x0] = __builtin_bswap16(v);
        }
      }
      int first = -1, last = -1;
      for (int tx = x0 / 16; tx < x1 / 16; ++tx) {
        u32 h = 2166136261u;
        for (int r = 0; r < 8; ++r) {
          const u16 *p = pixels + r * w + tx * 16 - x0;
          for (int i = 0; i < 16; i += 2) h = (h ^ (u32(p[i]) | u32(p[i + 1]) << 16)) * 16777619u;
        }
        if (!known || tiles[line / 8][tx] != h) { if (first < 0) first = tx; last = tx; }
        tiles[line / 8][tx] = h;
      }
      if (first >= 0) {
        int tw = (last - first + 1) * 16;
        if (tw < w) for (int r = 0; r < 8; ++r) memmove(pixels + r * tw, pixels + r * w + first * 16 - x0, tw * 2);
        int x = first * 16, y = line;
        if (flip) {
          // 180°: Ziel liegt gegenüber, die Pixel laufen rückwärts.
          u16 *p = pixels;
          for (int i = 0, n = tw * 8; i < n / 2; ++i) { u16 t = p[i]; p[i] = p[n - 1 - i]; p[n - 1 - i] = t; }
          x = PW - x - tw; y = PH - y - 8;
        }
        put(x, y, tw, 8, (const u8 *)pixels);
      }
      line = end;
    }
    if (full) known = true;
  }
};
}  // namespace panel
