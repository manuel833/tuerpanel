#pragma once
#include "esphome/core/defines.h"
#ifdef USE_CAPTIVE_PORTAL
#include <functional>
#include "esphome/core/component.h"
#include "esphome/core/helpers.h"
#include "esphome/components/web_server_base/web_server_base.h"
#include "esphome/components/web_server_base/captive_dns.h"

// Die WLAN-Komponente von ESPHome startet und beendet diese Seite unter dem gewohnten Namen.
namespace esphome::captive_portal {

class CaptivePortal final : public AsyncWebHandler, public Component {
 public:
  explicit CaptivePortal(web_server_base::WebServerBase *base);
  std::function<int()> language;  // 0 = Deutsch, 1 = Englisch, -1 = Sprache des Browsers

  void setup() override { disable_loop(); }
  void loop() override { dns_.loop(); }
  float get_setup_priority() const override { return setup_priority::WIFI + 1.0f; }
  void start();
  bool is_active() const { return active_; }
  void end() {
    active_ = false;
    disable_loop();
    base_->deinit();
    dns_.stop();
  }

  bool canHandle(AsyncWebServerRequest *request) const override {
    return active_ && (request->method() == HTTP_GET || request->method() == HTTP_POST);
  }
  void handleRequest(AsyncWebServerRequest *req) override;

 protected:
  void list_(AsyncWebServerRequest *req);
  void save_(AsyncWebServerRequest *req);

  web_server_base::WebServerBase *base_;
  bool added_{false};
  volatile bool active_{false};
  volatile int lang_{-1};
  web_server_base::CaptiveDNS dns_;
};

extern CaptivePortal *global_captive_portal;

}  // namespace esphome::captive_portal
#endif
