#pragma once
#include <cstring>
#include <memory>
#include "esphome/core/application.h"
#include "esphome/core/component.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "esphome/components/ota/ota_backend.h"
#include "esphome/components/ota/ota_backend_factory.h"
#include "esphome/components/sha256/sha256.h"

namespace esphome::panel_ota {
// Fehlercodes gehen als Antwort an die Integration.
class PanelOTA final : public ota::OTAComponent {
 public:
  PanelOTA(const char *marker, size_t prefix) : marker_(marker), prefix_(prefix) {}
  void setup() override { ESP_LOGI("panel.ota", "%s", marker_); }
  bool active() const { return backend_ != nullptr || done_; }
  int percent() const { return size_ ? int(uint64_t(got_) * 99 / size_) : 0; }

  const char *begin(uint32_t size, const uint8_t *digest, uint32_t now) {
    if (done_) return "busy";
    cancel();
    if (size < 1024 || size > 16 * 1024 * 1024) return "invalid";
    memcpy(want_, digest, 32);
    backend_ = ota::make_ota_backend();
    auto res = backend_->begin(size);
    if (res != ota::OTA_RESPONSE_OK) {
      backend_.reset();
      return res == ota::OTA_RESPONSE_ERROR_UPDATE_BUSY ? "busy" : res == ota::OTA_RESPONSE_ERROR_ESP32_NOT_ENOUGH_SPACE ? "space" : "prepare";
    }
    hash_ = std::make_unique<sha256::SHA256>();
    hash_->init();
    size_ = size; got_ = 0; match_ = 0; found_ = false; last_ = now;
    ESP_LOGI("panel.ota", "Update beginnt (%u Bytes)", unsigned(size_));
    return nullptr;
  }

  const char *write(uint32_t offset, uint8_t *buf, size_t n, uint32_t now) {
    if (!backend_) return "inactive";
    if (offset != got_) return fail_("offset");
    if (!n || got_ + n > size_) return fail_("invalid");
#ifdef USE_ESP32
    if (!got_ && buf[0] != 0xE9) return fail_("model");
#endif
    for (size_t i = 0; i < n && !found_; ++i) {
      // Das erste Zeichen der Kennung kommt darin nur einmal vor.
      if (buf[i] == uint8_t(marker_[match_])) found_ = ++match_ == prefix_;
      else match_ = buf[i] == uint8_t(marker_[0]) ? 1 : 0;
    }
    hash_->add(buf, n);
    if (backend_->write(buf, n) != ota::OTA_RESPONSE_OK) return fail_("write");
    got_ += n; last_ = now;
    return nullptr;
  }

  const char *finish(uint32_t now) {
    if (!backend_) return "inactive";
    if (got_ != size_) return fail_("offset");
    hash_->calculate();
    if (!hash_->equals_bytes(want_)) return fail_("checksum");
    if (!found_) return fail_("model");
    if (backend_->end() != ota::OTA_RESPONSE_OK) return fail_("write");
    backend_.reset(); hash_.reset();
    done_ = true; last_ = now;
    ESP_LOGI("panel.ota", "Update geschrieben, Neustart folgt");
    return nullptr;
  }

  void cancel() {
    if (!backend_) return;
    backend_->abort(); backend_.reset(); hash_.reset();
    ESP_LOGW("panel.ota", "Update abgebrochen");
  }

  // Liefert true, wenn eine hängende Übertragung beendet wurde.
  bool poll(uint32_t now) {
    if (done_ && int32_t(now - last_) >= 2000) App.safe_reboot();
    if (backend_ && int32_t(now - last_) >= 30000) { cancel(); return true; }
    return false;
  }

 protected:
  const char *fail_(const char *why) { ESP_LOGW("panel.ota", "Update fehlgeschlagen: %s", why); cancel(); return why; }
  const char *marker_;
  size_t prefix_, size_{0}, got_{0}, match_{0};
  uint32_t last_{0};
  bool found_{false}, done_{false};
  uint8_t want_[32]{};
  ota::OTABackendPtr backend_;
  std::unique_ptr<sha256::SHA256> hash_;
};
}  // namespace esphome::panel_ota
