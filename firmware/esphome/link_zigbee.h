#pragma once
#include "panel.h"
#include "esphome/core/log.h"

// Übertragung über Zigbee: jeder Wert als Zustand des Sensors "Kartenanfrage".
namespace panel {
inline bool (*link_joined)()=nullptr;
inline void (*link_out)(int)=nullptr;
inline bool link_up(){return link_joined&&link_joined();}
inline void link_send(u32 now){
  int up=ui.next_uplink(now);
  if(up>=0&&link_out){ESP_LOGI("panel.link","-> %d",up);link_out(up);}
}
}
