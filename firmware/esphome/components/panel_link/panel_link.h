#pragma once
#include <cstdint>
#include <cstring>
#include <functional>
#include <memory>
#include <string>
#include <utility>
#include <vector>
#include <sodium.h>
#include <esp_random.h>
#include "esphome/core/application.h"
#include "esphome/core/component.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "esphome/components/socket/tcp_listener.h"

// Verschlüsselte Direktverbindung. Gegenstück: custom_components/tuerpanel/link.py
// Rahmen: 2 Byte Länge, danach der Inhalt. Nach der Anmeldung ist jeder Inhalt mit
// ChaCha20-Poly1305 verschlüsselt und beginnt mit einem Typbyte.
namespace esphome::panel_link {

enum : uint8_t { MODE_RESUME = 1, MODE_PAIR = 2 };
enum : uint8_t { ST_OK = 0, ST_CLOSED = 1, ST_UNPAIRED = 2, ST_WAIT = 3, ST_BUSY = 4, ST_WRONG = 5 };
enum : uint8_t { M_AUTH = 1, M_FRAMES = 2, M_SET = 3, M_PING = 4, M_OTA_BEGIN = 5, M_OTA_DATA = 6, M_OTA_END = 7, M_OTA_ABORT = 8, M_UNPAIR = 9, M_HOTSPOT = 10 };
enum : uint8_t { R_AUTH = 1, R_UP = 2, R_STATE = 3, R_REPLY = 4 };

constexpr size_t MAX_FRAME = 8192 + 64;
constexpr uint8_t PAIR_BITS = 20;
constexpr uint32_t HANDSHAKE_MS = 10000, PAIR_MS = 180000, IDLE_MS = 60000, WINDOW_MS = 300000;

inline uint32_t get32(const uint8_t *p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
inline void put32(uint8_t *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }

struct Mac {
  crypto_hash_sha256_state inner;
  uint8_t outer[64];
  Mac(const uint8_t *key, size_t n) {
    uint8_t k[64]{}, pad[64];
    if (n > 64) crypto_hash_sha256(k, key, n); else if (n) memcpy(k, key, n);
    for (int i = 0; i < 64; ++i) { pad[i] = k[i] ^ 0x36; outer[i] = k[i] ^ 0x5c; }
    crypto_hash_sha256_init(&inner);
    crypto_hash_sha256_update(&inner, pad, 64);
    sodium_memzero(k, 64); sodium_memzero(pad, 64);
  }
  Mac &add(const void *d, size_t n) { crypto_hash_sha256_update(&inner, (const uint8_t *) d, n); return *this; }
  Mac &add(const char *s) { return add(s, strlen(s)); }
  void done(uint8_t *out) {
    uint8_t h[32];
    crypto_hash_sha256_final(&inner, h);
    crypto_hash_sha256_state o;
    crypto_hash_sha256_init(&o);
    crypto_hash_sha256_update(&o, outer, 64);
    crypto_hash_sha256_update(&o, h, 32);
    crypto_hash_sha256_final(&o, out);
    sodium_memzero(outer, 64); sodium_memzero(h, 32);
  }
};

class Conn : public socket::TcpClientLinkBase {
 public:
  enum Stage { CLOSED, HELLO, COMMIT, REVEAL, AUTH, OPEN } stage{CLOSED};
  bool pairing{false};
  uint8_t secret[32]{}, shared[32]{}, hash[32]{}, rx_key[32]{}, tx_key[32]{}, psk[32]{};
  uint8_t commit[32]{}, nonce[16]{}, round{0};
  uint32_t code{0}, since{0}, heard{0};
  uint64_t rx_n{0}, tx_n{0};
  std::vector<uint8_t> hello, rx, tx;

  void drop() {
    close();
    stage = CLOSED; pairing = false; code = 0; round = 0; rx_n = tx_n = 0;
    sodium_memzero(secret, 32); sodium_memzero(shared, 32); sodium_memzero(rx_key, 32);
    sodium_memzero(tx_key, 32); sodium_memzero(psk, 32); sodium_memzero(nonce, 16);
    hello.clear(); rx.clear(); tx.clear();
  }
  void flush() {
    while (!tx.empty() && connected()) {
      ssize_t n = write_(tx.data(), tx.size());
      if (n <= 0) break;
      tx.erase(tx.begin(), tx.begin() + n);
    }
  }
  void raw(const uint8_t *d, size_t n) {
    tx.push_back(n >> 8); tx.push_back(n & 255);
    tx.insert(tx.end(), d, d + n);
  }
  static void iv(uint8_t *out, uint64_t n) { memset(out, 0, 4); for (int i = 0; i < 8; ++i) out[4 + i] = n >> (56 - 8 * i); }
  void send(uint8_t type, const uint8_t *d = nullptr, size_t n = 0) {
    flush();
    if (tx.size() > 8192) { drop(); return; }
    std::vector<uint8_t> plain(n + 1), out(n + 17);
    plain[0] = type; if (n) memcpy(plain.data() + 1, d, n);
    uint8_t len[2] = {uint8_t(out.size() >> 8), uint8_t(out.size())}, nonce12[12];
    iv(nonce12, tx_n++);
    crypto_aead_chacha20poly1305_ietf_encrypt(out.data(), nullptr, plain.data(), plain.size(), len, 2, nullptr, nonce12, tx_key);
    sodium_memzero(plain.data(), plain.size());
    raw(out.data(), out.size());
  }
  bool open(std::vector<uint8_t> &f) {
    if (f.size() < 17) return false;
    uint8_t len[2] = {uint8_t(f.size() >> 8), uint8_t(f.size())}, nonce12[12];
    iv(nonce12, rx_n++);
    if (crypto_aead_chacha20poly1305_ietf_decrypt(f.data(), nullptr, nullptr, f.data(), f.size(), len, 2, nonce12, rx_key)) return false;
    f.resize(f.size() - 16);
    return true;
  }
  // 1 = Rahmen gelesen, 0 = noch unvollständig, -1 = Verbindung beendet.
  int next(std::vector<uint8_t> &f) {
    for (;;) {
      size_t want = 2;
      if (rx.size() >= 2) {
        size_t n = rx[0] << 8 | rx[1];
        if (!n || n > (stage == OPEN ? MAX_FRAME : 256)) return -1;
        want = 2 + n;
        if (rx.size() == want) { f.assign(rx.begin() + 2, rx.end()); rx.clear(); return 1; }
      }
      size_t have = rx.size();
      rx.resize(want);
      ssize_t got = read(rx.data() + have, want - have);
      if (got < 0) return -1;
      rx.resize(have + got);
      if (!got) return 0;
    }
  }
};

struct Stored { uint8_t set; uint8_t key[32]; };

class PanelLink : public Component {
 public:
  explicit PanelLink(const char *info) : info_(info) {}
  void set_port(uint16_t port) { port_ = port; }
  float get_setup_priority() const override { return setup_priority::AFTER_WIFI; }

  // Anbindung an das Gerät.
  std::function<bool(Stored &, bool)> store;
  std::function<bool()> can_pair;
  std::function<void(int32_t)> show_code;  // -1 blendet den Code aus
  std::function<void(bool)> on_paired;
  std::function<void(uint8_t *)> state;  // 5 Byte
  std::function<const char *(uint8_t, uint8_t *, size_t)> handle;

  void setup() override {
    // libsodium öffnet sonst /dev/urandom. Das gibt es auf dem ESP32 nicht, sodium_init() bricht dann ab.
    static const randombytes_implementation hw_rng = {
      []() -> const char * { return "esp-hw"; },
      []() -> uint32_t { return esp_random(); },
      nullptr,
      nullptr,
      [](void *const buf, const size_t size) { esp_fill_random(buf, size); },
      nullptr,
    };
    randombytes_set_implementation(&hw_rng);
    if (sodium_init() < 0) { mark_failed(); return; }
    get_mac_address_raw(mac_);
    listener_.begin("panel.link");
    live_->begin("panel.link"); live_->set_port(port_);
    pend_->begin("panel.link"); pend_->set_port(port_);
  }
  bool load() {
    if (!store(key_, false)) key_ = Stored{};
    loaded_ = true;
    return paired();
  }
  uint32_t sessions() const { return sessions_; }
  bool paired() const { return key_.set == 1; }
  bool up() const { return live_->stage == Conn::OPEN; }
  std::string id() const {
    static const char H[] = "0123456789abcdef";
    uint8_t m[6]; get_mac_address_raw(m);
    std::string s;
    for (uint8_t b : m) { s += H[b >> 4]; s += H[b & 15]; }
    return s;
  }
  // Erlaubt für einige Minuten eine neue Kopplung, obwohl schon eine besteht.
  void allow_pairing() { window_ = true; window_at_ = millis(); fails_ = 0; wait_ = 0; }
  bool window() const { return window_; }
  void cancel_pairing() { window_ = false; if (pend_->pairing) end_(*pend_); }
  bool pairable() const { return !paired() || window_; }

  void send_up(const uint8_t *d, size_t n) { if (up()) { live_->send(R_UP, d, n); live_->flush(); } }

  void loop() override {
    if (!loaded_ || is_failed()) return;
    uint32_t now = millis();
    if (window_ && now - window_at_ > WINDOW_MS && !(pend_->pairing && pend_->stage != Conn::CLOSED)) window_ = false;
    if (listener_.poll_listen(*live_, 2)) {
      if (auto s = listener_.accept(*live_)) {
        // Eine laufende Kopplung wird nicht verdrängt.
        if (!(pend_->pairing && pend_->stage != Conn::CLOSED)) accept_(std::move(s), now);
      }
    }
    pump_(*pend_, now);
    if (pend_->stage == Conn::OPEN) {
      live_->drop();
      std::swap(live_, pend_);
      ++sessions_;
      state(last_);
      live_->send(R_AUTH, last_, 5);
      live_->flush();
      ESP_LOGI("panel.link", "Verbunden");
    }
    pump_(*live_, now);
    if (up()) {
      report_(*live_);
      live_->flush();
      if (!live_->connected()) live_->drop();
    }
  }

 protected:
  void accept_(std::unique_ptr<socket::Socket> s, uint32_t now) {
    Conn &c = *pend_;
    end_(c);
    c.adopt(std::move(s));
    c.stage = Conn::HELLO; c.since = c.heard = now;
    uint8_t h[42] = {'T', 'P', 1, uint8_t((paired() ? 1 : 0) | (pairable() ? 2 : 0))};
    memcpy(h + 4, mac_, 6);
    if (!random_bytes(c.secret, 32) || crypto_scalarmult_curve25519_base(h + 10, c.secret)) { c.drop(); return; }
    c.hello.assign(h, h + 42);
    c.hello.insert(c.hello.end(), info_, info_ + strlen(info_));
    c.raw(c.hello.data(), c.hello.size());
    c.flush();
  }
  void report_(Conn &c) {
    uint8_t cur[5]; state(cur);
    if (memcmp(cur, last_, 5)) { memcpy(last_, cur, 5); c.send(R_STATE, cur, 5); }
  }
  void end_(Conn &c) {
    bool shown = c.pairing && c.stage != Conn::CLOSED && c.stage != Conn::OPEN;
    c.drop();
    if (shown) show_code(-1);
  }
  void refuse_(Conn &c, uint8_t why) { c.raw(&why, 1); c.flush(); end_(c); }
  void failed_(uint32_t now) {
    if (fails_ < 6) ++fails_;
    wait_ = fails_ < 3 ? 0 : 5000u << (fails_ - 3);
    failed_at_ = now;
  }
  void keys_(Conn &c, const uint8_t *salt) {
    uint8_t prk[32];
    Mac(salt, 32).add(c.shared, 32).add(c.hash, 32).done(prk);
    Mac(prk, 32).add("c2d").done(c.rx_key);
    Mac(prk, 32).add("d2c").done(c.tx_key);
    if (c.pairing) Mac(prk, 32).add("psk").done(c.psk);
    sodium_memzero(prk, 32); sodium_memzero(c.shared, 32);
    c.stage = Conn::AUTH;
  }
  void commit_(Conn &c, char side, const uint8_t *nonce, uint8_t *out) {
    uint8_t head[3] = {uint8_t(side), c.round, uint8_t((c.code >> c.round) & 1)};
    Mac(nonce, 16).add(head, 3).add(c.hash, 32).done(out);
  }
  void pump_(Conn &c, uint32_t now) {
    if (c.stage == Conn::CLOSED) return;
    std::vector<uint8_t> f;
    for (int i = 0; i < 8 && c.stage != Conn::CLOSED; ++i) {
      int r = c.next(f);
      if (r < 0) {
        // Abbruch mitten in der Prüfung zählt als Fehlversuch.
        if (c.pairing && (c.round || c.stage == Conn::REVEAL)) failed_(now);
        end_(c); return;
      }
      if (!r) break;
      c.heard = now;
      step_(c, f, now);
      if (!f.empty()) sodium_memzero(f.data(), f.size());
      c.flush();
      if (&c == pend_.get() && c.stage == Conn::OPEN) return;
    }
    if (c.stage == Conn::CLOSED) return;
    uint32_t limit = c.stage == Conn::OPEN ? IDLE_MS : c.pairing ? PAIR_MS : HANDSHAKE_MS;
    if (now - (c.stage == Conn::OPEN ? c.heard : c.since) > limit) {
      if (c.pairing && c.round) failed_(now);
      end_(c);
    }
  }
  void step_(Conn &c, std::vector<uint8_t> &f, uint32_t now) {
    switch (c.stage) {
      case Conn::HELLO: {
        if (f.size() != 33 || (f[0] != MODE_RESUME && f[0] != MODE_PAIR)) { end_(c); return; }
        if (f[0] == MODE_RESUME && !paired()) { refuse_(c, ST_UNPAIRED); return; }
        if (f[0] == MODE_PAIR) {
          if (!pairable()) { refuse_(c, ST_CLOSED); return; }
          if (wait_ && now - failed_at_ < wait_) { refuse_(c, ST_WAIT); return; }
          if (!can_pair()) { refuse_(c, ST_BUSY); return; }
        }
        if (crypto_scalarmult_curve25519(c.shared, c.secret, f.data() + 1)) { end_(c); return; }
        sodium_memzero(c.secret, 32);
        crypto_hash_sha256_state h;
        crypto_hash_sha256_init(&h);
        crypto_hash_sha256_update(&h, c.hello.data(), c.hello.size());
        crypto_hash_sha256_update(&h, f.data(), f.size());
        crypto_hash_sha256_final(&h, c.hash);
        if (f[0] == MODE_RESUME) keys_(c, key_.key);
        else {
          // Jeder Versuch erhält einen neuen Code.
          do { if (!random_bytes((uint8_t *) &c.code, 4)) { end_(c); return; } } while (c.code >= 4294000000u);
          c.code %= 1000000;
          c.pairing = true; c.stage = Conn::COMMIT; c.round = 0;
          show_code(c.code);
        }
        uint8_t ok = ST_OK; c.raw(&ok, 1);
        return;
      }
      // Bitweise Prüfung des Codes wie bei Bluetooth LE Secure Connections (Passkey Entry).
      case Conn::COMMIT: {
        if (f.size() != 32 || !random_bytes(c.nonce, 16)) { failed_(now); end_(c); return; }
        memcpy(c.commit, f.data(), 32);
        uint8_t mine[32]; commit_(c, 'd', c.nonce, mine);
        c.raw(mine, 32);
        c.stage = Conn::REVEAL;
        return;
      }
      case Conn::REVEAL: {
        uint8_t want[32];
        if (f.size() != 16) { failed_(now); end_(c); return; }
        commit_(c, 'c', f.data(), want);
        if (sodium_memcmp(want, c.commit, 32)) { failed_(now); refuse_(c, ST_WRONG); return; }
        c.raw(c.nonce, 16);
        if (++c.round < PAIR_BITS) c.stage = Conn::COMMIT;
        else keys_(c, c.hash);
        return;
      }
      case Conn::AUTH: {
        if (!c.open(f) || f.size() != 1 || f[0] != M_AUTH) { if (c.pairing) failed_(now); end_(c); return; }
        if (c.pairing) {
          Stored next{}; next.set = 1; memcpy(next.key, c.psk, 32);
          bool saved = store(next, true);
          if (saved) key_ = next;
          sodium_memzero(&next, sizeof(next));
          if (!saved) { end_(c); return; }
          window_ = false; fails_ = 0; wait_ = 0;
          c.pairing = false;
          show_code(-1);
          on_paired(true);
          ESP_LOGI("panel.link", "Gekoppelt");
        }
        c.stage = Conn::OPEN;
        return;
      }
      case Conn::OPEN: {
        if (!c.open(f)) { end_(c); return; }
        if (f[0] == M_UNPAIR) {
          Stored none{};
          if (store(none, true)) {
            key_ = none; c.send(R_REPLY); c.flush(); end_(c);
            on_paired(false);
            ESP_LOGI("panel.link", "Kopplung aufgehoben");
          } else c.send(R_REPLY, (const uint8_t *) "store", 5);
          return;
        }
        const char *err = f[0] == M_PING ? nullptr : handle(f[0], f.data() + 1, f.size() - 1);
        report_(c);
        c.send(R_REPLY, (const uint8_t *) err, err ? strlen(err) : 0);
        return;
      }
      default: end_(c);
    }
  }

  const char *info_;
  uint16_t port_{47810};
  uint8_t mac_[6]{}, last_[5]{};
  Stored key_{};
  bool loaded_{false}, window_{false};
  uint8_t fails_{0};
  uint32_t sessions_{0}, wait_{0}, failed_at_{0}, window_at_{0};
  socket::TcpListener listener_;
  std::unique_ptr<Conn> live_{new Conn}, pend_{new Conn};
};
}  // namespace esphome::panel_link
