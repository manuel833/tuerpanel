#include "captive_portal.h"
#ifdef USE_CAPTIVE_PORTAL
#include <cstring>
#include <string>
#include "esphome/core/log.h"
#include "esphome/core/string_ref.h"
#include "esphome/components/wifi/scan_list.h"
#include "esphome/components/wifi/wifi_component.h"
#include "portal_page.h"

namespace esphome::captive_portal {

CaptivePortal *global_captive_portal = nullptr;

CaptivePortal::CaptivePortal(web_server_base::WebServerBase *base) : base_(base) { global_captive_portal = this; }

static AsyncWebServerResponse *reply(AsyncWebServerRequest *req, AsyncWebServerResponse *res) {
  // Nur die eigene Seite darf die Antworten lesen.
  res->addHeader("Access-Control-Allow-Origin", "http://192.168.4.1");
  res->addHeader("Cache-Control", "no-store");
  res->addHeader("X-Content-Type-Options", "nosniff");
  return res;
}

static void answer(AsyncWebServerRequest *req, int code, const char *text) {
  req->send(reply(req, req->beginResponse(code, "text/plain", (const uint8_t *) text, strlen(text))));
}

void CaptivePortal::start() {
  if (active_) return;
  lang_ = language ? language() : -1;
  base_->init();
  if (!added_) {
    base_->add_handler_without_auth(this);
    added_ = true;
  }
  dns_.start(wifi::global_wifi_component->wifi_soft_ap_ip());
  active_ = true;
  enable_loop();
}

void CaptivePortal::list_(AsyncWebServerRequest *req) {
  auto *out = req->beginResponseStream("application/json");
  reply(req, out);
  out->printf(R"({"lang":%d,"aps":[)", int(lang_));
  char name[32 * JSON_ESCAPE_MAX_EXPANSION + 1];
  {
    wifi::ScanResultsLock lock(wifi::global_wifi_component);
    const auto &results = wifi::global_wifi_component->get_scan_result();
    int n = 0;
    for (const auto &scan : results) {
      bool lock_on = false;
      if (!wifi::should_show_scan_entry(results, scan, lock_on)) continue;
      json_escape_into_buffer(name, scan.get_ssid());
      out->printf(R"(%s{"ssid":"%s","rssi":%d,"lock":%d})", n ? "," : "", name, scan.get_rssi(), lock_on ? 1 : 0);
      if (++n >= 40) break;
    }
  }
  out->print("]}");
  req->send(out);
}

void CaptivePortal::save_(AsyncWebServerRequest *req) {
  // Eine fremde Kopfzeile erzwingt bei Anfragen anderer Seiten eine Vorabprüfung, die hier scheitert.
  char mark[4];
  if (req->get_header_to("X-Tuerpanel", mark) != 1) return answer(req, 403, "denied");
  const std::string ssid = req->arg("ssid"), psk = req->arg("psk");
  if (ssid.empty() || ssid.size() > 32 || strlen(ssid.c_str()) != ssid.size()) return answer(req, 400, "ssid");
  if ((!psk.empty() && psk.size() < 8) || psk.size() > 64 || strlen(psk.c_str()) != psk.size()) return answer(req, 400, "psk");
  ESP_LOGI("panel.portal", "Neues WLAN gespeichert");
  defer([ssid, psk]() { wifi::global_wifi_component->save_wifi_sta(ssid.c_str(), psk.c_str()); });
  answer(req, 200, "ok");
}

void CaptivePortal::handleRequest(AsyncWebServerRequest *req) {
  char buf[AsyncWebServerRequest::URL_BUF_SIZE];
  StringRef url = req->url_to(buf);
  if (req->method() == HTTP_POST) {
    if (url == "/wifisave") return save_(req);
    return answer(req, 404, "none");
  }
  if (url == "/networks.json") return list_(req);
  // Jede andere Adresse zeigt die Seite, damit Handys sie von selbst öffnen.
  req->send(reply(req, req->beginResponse(200, "text/html; charset=utf-8", (const uint8_t *) PAGE, sizeof(PAGE) - 1)));
}

}  // namespace esphome::captive_portal
#endif
