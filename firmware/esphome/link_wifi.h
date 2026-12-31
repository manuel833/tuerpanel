#pragma once
#include "panel.h"
#include <string>
#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"
#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/number/number.h"
#include "esphome/components/switch/switch.h"
#include "esphome/components/panel_link/panel_link.h"
#include "esphome/components/panel_ota/panel_ota.h"
#ifdef USE_WIFI
#include "esphome/components/wifi/wifi_component.h"
#include "esphome/components/captive_portal/captive_portal.h"
#endif

// Übertragung über WLAN: verschlüsselte Direktverbindung zur Türpanel-Integration.
namespace panel {
namespace wire=esphome::panel_link;
inline esphome::panel_ota::PanelOTA *link_ota=nullptr;
inline wire::PanelLink *link_net=nullptr;
inline esphome::binary_sensor::BinarySensor *link_bits[3]{};  // Bewegung, Freigabe, Klingel
inline esphome::switch_::Switch *link_sw[3]{};
inline esphome::number::Number *link_num[2]{};  // Klingeldauer, Abdunkelzeit
inline esphome::binary_sensor::BinarySensor *link_key=nullptr;
inline bool link_helped=false,link_held=false,link_fired=false;
inline u32 link_held_at=0,link_session=0;
constexpr u32 AP_WAIT_MS=60000;
inline std::string link_ap;  // Passwort, mit dem das Einrichtungs-WLAN gerade arbeitet
inline bool link_ap_soon=false;

// Überträgt das gültige Passwort auf das Einrichtungs-WLAN.
inline void link_ap_apply(bool start=false){
  const char *p=ui.ap_pass();
  std::string want=p?p:"";
  if(!start&&want==link_ap)return;
  link_ap=want;
#ifdef USE_WIFI
  auto *w=esphome::wifi::global_wifi_component;
  bool running=!start&&w->is_ap_active()&&!w->is_connected();
  auto ap=w->get_ap();
  ap.set_ssid(ui.net_name);
  // Auch abgeschaltet bleibt ein geheimes Passwort hinterlegt.
  char spare[12];Panel::new_pass(spare);
  ap.set_password(want.empty()?spare:want.c_str());
  w->set_ap(ap);
  link_ap_soon=!start&&!want.empty()&&!w->is_connected()&&(running||ui.rescue);
  w->set_ap_timeout(want.empty()?0:link_ap_soon?500:AP_WAIT_MS);
  // Ein laufendes Einrichtungs-WLAN übernimmt das neue Passwort erst nach einem Neustart.
  if(running){w->disable();w->enable();}
#endif
}

inline void link_send(u32 now){
  if(link_ota&&link_ota->poll(now))ui.end_update(now);
  if(!(ui.status&2)||!link_net->up()){ui.up_n=0;return;}
  u8 b[4*48];int n=0;
  for(;n<48;++n){
    int up=ui.next_uplink(now);
    if(up<0)break;
    ESP_LOGI("panel.link","-> %d",up);
    wire::put32(b+4*n,up);
  }
  if(n)link_net->send_up(b,4*n);
}
inline void link_state(u8 *s){
  s[0]=0;
  for(int i=0;i<3;++i){if(link_bits[i]->state)s[0]|=1<<i;if(link_sw[i]->state)s[0]|=8<<i;}
  if(ui.has_own())s[0]|=64;
  for(int i=0;i<2;++i){int v=int(link_num[i]->state);s[1+2*i]=v>>8;s[2+2*i]=v&255;}
}
inline const char *link_handle(u8 type,u8 *d,size_t n){
  u32 now=esphome::millis();const char *err=nullptr;
  switch(type){
    case wire::M_FRAMES:
      if(link_ota->active())return "updating";
      if(n%4)return "invalid";
      ui.health(ui.status&1,true);
      for(size_t i=0;i<n;i+=4){
        int v=int(wire::get32(d+i));
        // PIN-Rahmen werden nicht protokolliert.
        ESP_LOGI("panel.link","<- %d",(v>=proto::PIN&&v<proto::PIN+(PIN_SLOTS<<11))?proto::PIN:v);
        ui.answer(v,now);
        if(ui.up_n>24)link_send(now);
      }
      link_send(now);
      return nullptr;
    case wire::M_SET:{
      if(n!=3||d[0]>4)return "invalid";
      int v=d[1]<<8|d[2];
      if(d[0]<3){if(v)link_sw[d[0]]->turn_on();else link_sw[d[0]]->turn_off();return nullptr;}
      auto *num=link_num[d[0]-3];
      if(v<num->traits.get_min_value()||v>num->traits.get_max_value())return "invalid";
      num->make_call().set_value(v).perform();
      return nullptr;}
    case wire::M_HOTSPOT:
      if(!Panel::valid_pass(d,n))return "invalid";
      if(!ui.set_own(d,n))return "store";
      link_ap_apply();
      return nullptr;
    case wire::M_OTA_BEGIN:
      if(n!=36)return "invalid";
      if(!ui.can_update())return "busy";
      if(!(err=link_ota->begin(wire::get32(d),d+4,now)))ui.begin_update(now);
      break;
    case wire::M_OTA_DATA:
      if(n<5)return "invalid";
      if(!(err=link_ota->write(wire::get32(d),d+4,n-4,now)))ui.set_progress(link_ota->percent(),now);
      break;
    case wire::M_OTA_END:
      if(!(err=link_ota->finish(now)))ui.set_progress(100,now);
      break;
    case wire::M_OTA_ABORT:link_ota->cancel();break;
    default:return "invalid";
  }
  if(!link_ota->active())ui.end_update(now);
  return err;
}
// Nach langem Halten der Taste darf ein bereits gekoppeltes Gerät neu gekoppelt werden.
// Fehlt das WLAN, gibt dieselbe Taste stattdessen das Einrichtungs-WLAN frei.
inline void link_repair(u32 now){
  if(!link_net->paired()||link_ota->active()||ui.remote_pin||ui.view==View::WAIT||ui.view==View::FATAL)return;
#ifdef USE_WIFI
  if(!esphome::wifi::global_wifi_component->is_connected()){
    if(ui.start_rescue(now)){link_helped=true;link_ap_apply();}
    return;
  }
#endif
  ui.show_pair(-1,now);
  if(ui.view==View::PAIR)link_net->allow_pairing();
}
inline void link_setup(esphome::panel_ota::PanelOTA *ota,wire::PanelLink *net){
  link_ota=ota;link_net=net;
#ifdef USE_WIFI
  auto name=esphome::App.get_name();
  ui.use_wifi(std::string(name.c_str(),name.size()).c_str());
  if(auto *portal=esphome::captive_portal::global_captive_portal)portal->language=[](){return ui.english()?1:ui.ap_guard?0:-1;};
#else
  ui.use_wifi("tuerpanel-test");
#endif
  net->store=[](wire::Stored &k,bool write){return storage("linkkey",k,write);};
  net->can_pair=[](){return !link_ota->active()&&ui.can_pair();};
  net->show_code=[](int32_t code){
    u32 now=esphome::millis();
    if(code>=0)ui.show_pair(code,now);
    else if(link_net->window())ui.show_pair(-1,now);
    else ui.end_pair(now);
  };
  net->on_paired=[](bool on){
    u32 now=esphome::millis();
    ui.set_guarded(on);link_ap_apply();
    ui.set_unpaired(!on,now);
    if(on){ui.end_pair(now);ui.up_n=0;ui.health(ui.status&1,false);}
  };
  net->state=link_state;
  net->handle=link_handle;
  ui.unpaired=!net->load();
  ui.ap_guard=!ui.unpaired;
  link_ap_apply(true);
}
inline bool link_up(){
  u32 now=esphome::millis();
#ifdef USE_WIFI
  auto *w=esphome::wifi::global_wifi_component;
  ui.set_net(w->is_connected(),w->is_ap_active());
  link_ap_apply();
  if(link_ap_soon&&(w->is_ap_active()||w->is_connected())){link_ap_soon=false;w->set_ap_timeout(AP_WAIT_MS);}
  // Einmal je Ausfall zeigen, wie sich das WLAN neu einrichten lässt.
  if(ui.net_up)link_helped=false;
  else if(!link_helped&&ui.net_help()&&ui.view==View::HOME){link_helped=true;ui.show_net(now);}
  else if(ui.net_help()&&ui.view==View::BOOT)link_helped=true;
#endif
  // Die Taste meldet sich nach 3 Sekunden. Nach 10 Sekunden öffnet sich die Kopplung.
  bool held=link_key&&link_key->state;
  if(held&&!link_held){link_held_at=now;link_fired=false;}
  link_held=held;
  if(held&&!link_fired&&now-link_held_at>=7000){link_fired=true;link_repair(now);}
  if(ui.pair_cancel){ui.pair_cancel=false;link_net->cancel_pairing();}
  if(ui.view==View::PAIR&&ui.pair_code<0&&!link_net->window())ui.end_pair(now);
  if(link_net->sessions()!=link_session){
    // Eine neue Verbindung beginnt mit einer frischen Anmeldung.
    link_session=link_net->sessions();ui.health(ui.status&1,false);ui.up_n=0;
  }
  return link_net->up();
}
}
