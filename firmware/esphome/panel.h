#pragma once
#include "panel_paint.h"
#include "panel_kdf.h"
#include "panel_hw.h"
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#ifndef PANEL_HOST
#include "nvs.h"
#include "psa/crypto.h"
#include "esp_random.h"
#endif

namespace panel {
inline void clear_mem(void *p,size_t n) { volatile u8 *v=(volatile u8*)p; while(n--) *v++=0; }
inline bool equal_bytes(const u8 *a,const u8 *b,size_t n) {
  unsigned diff=0; for(size_t i=0;i<n;++i) diff |= (a[i]^b[i]); return diff==0;
}
// Speicherformat bis 0.4.2, wird beim Start übernommen.
struct OldRecord {
  u8 keys[6][16]{};
  u8 salt[16]{}, verifier[6][32]{};
  u8 pins=0, failed=0;
};
struct Tag { u8 key[16]{}; u8 owner=0; };  // owner 0 = frei
struct Record {
  Tag tags[TAGS];
  u8 salt[16]{}, verifier[USERS][32]{};
  u32 pins=0; u8 failed=0, used=0;
};
// Weitere Codes ab 0.14.0. Sie teilen sich das Salz mit den persönlichen PINs.
struct Code { u8 verifier[32]{}; u8 owner=0; };
struct Codes { u8 salt[16]{}; Code c[CODES]; };
struct Points { int p[4][2]{}; };
enum class View { HOME, ENTER, PINSET, PINREPEAT, LEARN, LIGHT, NOTICE, WAIT, CAL, GOOD, FATAL, IDENT, BOOT, UPDATE, PAIR, CHOOSE };
enum class Event { NONE, GRANT, BELL, CH1, CH2, CH3, ALL_OFF };
// Runden für neue PINs. PINs aus 0.4.0 behalten 20000 Runden.
constexpr u32 KDF_COST=3000, KDF_LEGACY=20000;
struct KdfInfo { u8 salt[16]{}; u32 cost=0; };
struct Job {
  u8 pin[6]{}, salt[16]{}, result[32]{};
  Kdf kdf; u32 cost=0; bool active=false, done=false;
};
#ifndef PANEL_HOST
// Nur die eigene NVS-Namensdomäne. Keine PIN, UID oder Touchkoordinaten im Log.
template<class T> bool storage(const char *key,T& data,bool write){
  nvs_handle_t h;
  if(nvs_open("tuerpanel",NVS_READWRITE,&h)!=ESP_OK) return false;
  size_t size=sizeof(T); esp_err_t res;
  if(write){
    res=nvs_set_blob(h,key,&data,size);
    if(res==ESP_OK)res=nvs_commit(h);
  } else {
    res=nvs_get_blob(h,key,&data,&size);
    if(res==ESP_ERR_NVS_NOT_FOUND){data=T{};res=ESP_OK;}
  }
  nvs_close(h);return res==ESP_OK && size==sizeof(T);
}
inline bool tag_id(const std::string &key,u8 *out) {
  if(key.empty())return false;
  u8 temp[32]; size_t len=0;
  bool ok=psa_hash_compute(PSA_ALG_SHA_256,(const u8*)key.data(),key.size(),temp,sizeof(temp),&len)==PSA_SUCCESS && len==32;
  if(ok) memcpy(out,temp,16);
  clear_mem(temp,sizeof(temp));return ok;
}
inline void salt_bytes(u8 *out){esp_fill_random(out,16);}
inline u32 random32(){return esp_random();}
#else
template<class T> bool storage(const char *,T&,bool);
bool tag_id(const std::string &,u8 *);
void salt_bytes(u8 *);
u32 random32();
#endif


// Protokoll v8, Gegenstück in custom_components/tuerpanel/protocol.py
namespace proto {
constexpr int VERSION=8;
constexpr int FRAME=3000000, FRAME_END=FRAME+(1<<22);
constexpr int COLOR=2000000, PIN=2600000, MENU_GRANT=10000000;
constexpr int HELLO=8000000, STATUS=8100000, EVENT=8200000, NACK=8300000, ECHO=8400000, ACK=13000000, HASH=15000000;
constexpr int RESET_ITEM=255, PIN_ITEM=1000, TAG_ITEM=1100;
// Befehle mit Nummer: Basis + Benutzer oder Schlüssel.
constexpr int ENROLL=100, PIN_LOCAL=200, DEL_TAGS=300, DEL_PIN=400, DEL_TAG=500, GET_TAG=600;
// Bestand: Prüfsumme, PIN-Belegung in zwei Hälften, einzelne Schlüssel, erkannte Schlüssel.
constexpr int STOCK=8500000, PINS=8800000, TAGINFO=9000000, SEEN=9800000, PIN_OK=9900000, FIRMWARE=10000000, ALIVE=12500000, DISPLAY=12600000, IDENT_S=60;
// Ablehnung mit Grund: Basis + (Anfrage - 1000000).
constexpr int DENY_WHY[4]={7200000,7600000,8500000,9400000};
// Tätigkeit ab 0.14.1, jeweils + Zustand: STATE meldet Wechsel, TAKEN und REFUSED beantworten einen Befehl.
constexpr int STATE=12610000, REFUSED=12610100, TAKEN=12610200;
enum { ST_READY, ST_LEARN, ST_PINSET, ST_ENTER, ST_MENU, ST_RING, ST_CHECK, ST_NOTICE, ST_IDENT, ST_CAL, ST_OTHER };
enum { EV_UNKNOWN=1, EV_BADPIN=2, EV_LOCKOUT=3, EV_IDENT=4, EV_IDENT_END=5, EV_STILL=6, EV_MOTION=7, EV_CANCEL=8 };
}
inline u32 fnv(u32 h,u8 b){return (h^b)*16777619u;}
inline u32 fnv_text(u32 h,int id,const u8 *s,int n){h=fnv(h,id);h=fnv(h,n);for(int i=0;i<n;++i)h=fnv(h,s[i]);return h;}
inline u32 fnv_num(u32 h,int id,u16 v){h=fnv(h,id);h=fnv(h,v&255);return fnv(h,v>>8);}
constexpr u32 FNV0=2166136261u;

// Erweiterung ab 0.9.0. Das Protokoll bleibt v8, damit ältere Geräte weiterlaufen.
namespace ext {
constexpr int BASE=13300000, END=BASE+(1<<21), UP=14100000, TWOFA=1400000;
constexpr int MSG_TITLE=14, MSG_BODY=15;
}
// Weitere Codes und Vorwahlen ab 0.14.0.
namespace more {
constexpr int DEL_CODE=800, GET_CODE=900, CODE_LOCAL=10000, CODE_OWNER=11000, CODEINFO=12700000;
constexpr int REQ=300000, NONCE=60, BOTH=400000, BOTH_NONCE=15, REPLY=600000, TOKEN=10000;
constexpr int MENU=6, GRANT=14, OPS=GRANT+PREFIXES+1;
}
// Ab 0.15.0: weitere Einträge, Auswahl, Freigabe am Handy und zusätzliche Kanäle.
namespace plus {
constexpr int UP=12000000, MOVE_TAG=12000, CHAN_SET=3000, CHAN_UP=12900000;
constexpr int GRANT=8, HOLD=32, WAIT=64, MENU=128;
constexpr int CHOOSE=850000, BITS=12, PICK=210000, PICK_TOKEN=5000;
constexpr u32 WAIT_MS=15000, GRACE_MS=8000;
constexpr int ALL=(1<<CHANNELS)-1;
}
// Ab 0.16.0: eigenes Raster auf der Startseite.
namespace grid {
constexpr int DOWN=15400000, UP=12300000, SPAN=48, SETTING=16, VALUE=40, END=160;
constexpr int ASK=12620000, ASK_TOKEN=64, ACT=12630000, FRESH=91;
constexpr int CHAN=8, SENSOR=20, LEFT=10, TOP=8, GAP=6, CELL=107, MINI=34;
constexpr u32 STALE_MS=3600000u;
enum { PIN=1, MENU, BELL, TITLE, CLOCK, WEATHER };
// Ab 0.17.0: Info-Kachel. Die Kennung sagt, welche Teile aus Uhrzeit, Datum und Wetter sie zeigt.
constexpr int INFO_WHAT[7]={7,17,18,19,28,29,30};
constexpr int DATE=86400;  // Datum als Tage seit 2020, im selben Rahmen wie die Uhrzeit
inline int info_parts(int what){for(int i=0;i<7;++i)if(INFO_WHAT[i]==what)return i+1;return 0;}
constexpr int code(int what,int x,int y,int w,int h,bool accent=false){return what|(y*2+x)<<5|(w-1)<<9|(h-1)<<10|int(accent)<<11;}
}
// Gleiche Ziffern, Folgen und wiederholte Muster.
inline bool weak_pin(const u8 *p){
  int n=p[4]?6:4,step=p[1]-p[0];bool even=step>=-1&&step<=1;
  for(int i=2;i<n;++i)if(p[i]-p[i-1]!=step)even=false;
  if(even)return true;
  for(int k=2;k<=3;++k)if(n%k==0&&!memcmp(p,p+k,n-k))return true;
  return false;
}

// Gespeicherte Form bis 0.8.2.
struct BaseConfig { u32 magic=0; u16 set[SETTING_SLOTS]{}; u8 text[TEXT_SLOTS][MAX_TEXT+1]{}; };
// Gespeicherte Form der Ergänzungen ab 0.9.0.
struct ExtConfig { u32 magic=0; u16 known=0; u16 set[EXT_SETTINGS]{}; u8 text[EXT_TEXTS][MAX_TEXT+1]{}; };

// Texte ab 0.14.0.
struct Ext3Config { u32 magic=0; u8 text[EXT3_SLOTS][MAX_TEXT+1]{}; };
// Texte und Einstellungen ab 0.15.0.
struct NewConfig { u32 magic=0; u16 known=0; u16 set[NEW_SETTING_SLOTS]{}; u8 text[NEW_TEXT_SLOTS][MAX_TEXT+1]{}; };

// Raster ab 0.16.0.
struct GridConfig { u32 magic=0; u16 known=0; u16 set[GRID_SETTING_SLOTS]{}; u8 text[GRID_TEXT_SLOTS][MAX_TEXT+1]{}; };

// Von Home Assistant übertragene Konfiguration. Leerer Text = Vorgabe.
struct Config {
  u16 set[SETTING_COUNT]{};
  u8 text[TEXT_COUNT][MAX_TEXT+1]{};
  static constexpr u32 MAGIC=0x54503402, MAGIC2=0x54503403, MAGIC3=0x54503404, MAGIC4=0x54503405, MAGIC5=0x54503406;
  void defaults(){
    memset(this,0,sizeof(Config));
    for(int i=0;i<SETTING_COUNT;++i)set[i]=SETTING_DEFS[i].def;
  }
  // Die Kennungen 14 und 15 gehören den Nachrichten.
  static int wire(int id){int k=id-128;return id<128?id:id>=GRID_FIRST?(600+id-GRID_FIRST)&255:id>=NEW_FIRST?id-NEW_FIRST:k<ext::MSG_TITLE?k:k+2;}
  static int num_wire(int id){return id<BASE_SETTINGS?128+id:id<NEW_SETTINGS?32+id-BASE_SETTINGS:id<GRID_SETTINGS?32+id-NEW_SETTINGS:(616+id-GRID_SETTINGS)&255;}
  u32 hash()const{
    u32 h=FNV0;
    for(int i=0;i<TEXT_COUNT;++i)h=fnv_text(h,wire(i),text[i],code_len(text[i]));
    for(int i=0;i<SETTING_COUNT;++i)h=fnv_num(h,num_wire(i),set[i]);
    return h&0xFFFFF;
  }
  bool load(){
    defaults();
    static BaseConfig b;static ExtConfig e;static Ext3Config f;static NewConfig g;static GridConfig r;
    if(!storage("cfg",b,false)||b.magic!=MAGIC)return false;
    // Einstellungen, die eine ältere Firmware noch nicht kannte, erhalten ihre Vorgabe.
    int known=b.set[SETTING_SLOTS-1]?(int)b.set[SETTING_SLOTS-1]:(int)S_VOL_RING;
    for(int i=0;i<known&&i<BASE_SETTINGS;++i)set[i]=b.set[i];
    memcpy(text,b.text,sizeof(b.text));
    if(storage("cfg2",e,false)&&e.magic==MAGIC2){
      for(int i=0;i<e.known&&BASE_SETTINGS+i<NEW_SETTINGS;++i)set[BASE_SETTINGS+i]=e.set[i];
      memcpy(text+BASE_TEXTS,e.text,EXT3_FIRST*(MAX_TEXT+1));
      if(storage("cfg3",f,false)&&f.magic==MAGIC3)memcpy(text+BASE_TEXTS+EXT3_FIRST,f.text,(NEW_FIRST-BASE_TEXTS-EXT3_FIRST)*(MAX_TEXT+1));
      if(storage("cfg4",g,false)&&g.magic==MAGIC4){
        for(int i=0;i<g.known&&NEW_SETTINGS+i<GRID_SETTINGS;++i)set[NEW_SETTINGS+i]=g.set[i];
        memcpy(text+NEW_FIRST,g.text,(GRID_FIRST-NEW_FIRST)*(MAX_TEXT+1));
        if(storage("cfg5",r,false)&&r.magic==MAGIC5){
          for(int i=0;i<r.known&&GRID_SETTINGS+i<SETTING_COUNT;++i)set[GRID_SETTINGS+i]=r.set[i];
          memcpy(text+GRID_FIRST,r.text,(TEXT_COUNT-GRID_FIRST)*(MAX_TEXT+1));
        }
      }
    }
    return true;
  }
  void store()const{
    static BaseConfig b;static ExtConfig e;static Ext3Config f;static NewConfig g;static GridConfig r;
    memset((void*)&g,0,sizeof(g));memset((void*)&r,0,sizeof(r));
    memset((void*)&b,0,sizeof(b));memset((void*)&e,0,sizeof(e));memset((void*)&f,0,sizeof(f));
    b.magic=MAGIC;memcpy(b.set,set,BASE_SETTINGS*2);b.set[SETTING_SLOTS-1]=BASE_SETTINGS;
    memcpy(b.text,text,sizeof(b.text));
    e.magic=MAGIC2;e.known=NEW_SETTINGS-BASE_SETTINGS;memcpy(e.set,set+BASE_SETTINGS,(NEW_SETTINGS-BASE_SETTINGS)*2);
    memcpy(e.text,text+BASE_TEXTS,EXT3_FIRST*(MAX_TEXT+1));
    f.magic=MAGIC3;memcpy(f.text,text+BASE_TEXTS+EXT3_FIRST,(NEW_FIRST-BASE_TEXTS-EXT3_FIRST)*(MAX_TEXT+1));
    g.magic=MAGIC4;g.known=GRID_SETTINGS-NEW_SETTINGS;memcpy(g.set,set+NEW_SETTINGS,(GRID_SETTINGS-NEW_SETTINGS)*2);
    memcpy(g.text,text+NEW_FIRST,(GRID_FIRST-NEW_FIRST)*(MAX_TEXT+1));
    r.magic=MAGIC5;r.known=SETTING_COUNT-GRID_SETTINGS;memcpy(r.set,set+GRID_SETTINGS,(SETTING_COUNT-GRID_SETTINGS)*2);
    memcpy(r.text,text+GRID_FIRST,(TEXT_COUNT-GRID_FIRST)*(MAX_TEXT+1));
    // Konfiguration ist wiederherstellbar, ein Schreibfehler sperrt das Terminal nicht.
    storage("cfg",b,true);storage("cfg2",e,true);storage("cfg3",f,true);storage("cfg4",g,true);storage("cfg5",r,true);
  }
};
// Stufe der steigenden Sperrdauer, gilt über einen Neustart hinaus.
struct Guard { u8 level=0; };
// Passwort des eigenen WLANs für die Einrichtung. Jedes Gerät erzeugt es selbst.
struct Hotspot { char pass[12]{}; };
// Eigenes Passwort für das Einrichtungs-WLAN, festgelegt in Home Assistant.
struct OwnPass { char pass[64]{}; };
constexpr u32 RESCUE_MS=600000;


// Steuert den DFPlayer Mini. Ablauf und Rahmen entsprechen der ESPHome-Komponente dfplayer.
struct Audio {
  struct Cmd { u8 cmd; u16 arg; u16 wait; };
  Cmd q[8]; int n=0; u32 at=0; u16 gap=1500; bool looping=false;
  int eq=0; bool repeat=false, off=false;
  void push(u8 c,u16 a,u16 w=100){if(n<8&&!off)q[n++]={c,a,w};}
  void stop(){n=0;looping=false;if(repeat)push(0x19,1);push(0x16,0);}
  void play(int track,int volume,int preset,bool loop,bool bell=false){
    if(!track)return;
    stop();looping=bell;
    int v=(volume*30+50)/100; if(v<1)v=1;
    push(0x06,v);
    if(preset!=eq)push(0x07,preset);
    push(0x12,track,loop?300:100);
    if(loop)push(0x19,0);
  }
  // Füllt einen 10-Byte-Rahmen, wenn ein Befehl fällig ist.
  bool next(u32 t,u8 *f){
    if(!n||t-at<gap)return false;
    Cmd c=q[0];--n;memmove(q,q+1,n*sizeof(Cmd));at=t;gap=c.wait;
    if(c.cmd==0x07)eq=c.arg;
    if(c.cmd==0x19)repeat=!c.arg;
    u8 b[10]={0x7E,0xFF,0x06,c.cmd,0x01,u8(c.arg>>8),u8(c.arg&255),0,0,0xEF};
    u16 sum=0;for(int i=1;i<7;++i)sum+=b[i];sum=u16(0-sum);
    b[7]=sum>>8;b[8]=sum&255;memcpy(f,b,10);return true;
  }
};

inline float clamp01(float v){return v<0?0:v>1?1:v;}
inline float ease(float v){v=clamp01(v);return 1-(1-v)*(1-v)*(1-v);}

struct Panel {
  Config cfg;
  bool cfg_dirty=false, cfg_redraw=false;u32 cfg_at=0;
  int stage_id=-1, stage_len=0, stage_seq=-1;u32 stage_mask=0;u8 stage[MAX_TEXT+2]{};
  u32 uplink[48]{};int up_n=0;u32 published=0,published_at=0;
  u8 defaults_cache[TEXT_COUNT][MAX_TEXT+1]{};
  Audio audio;
  int pin_slot=0, pin_half=-1, pin_first=0;
  bool remote_pin=false, menu_login=false;
  int session=0,allowed=plus::ALL,page=0,choices=0;u32 origin=0,hold_ms=0;bool alone=false;
  int triggered=-1;u32 triggered_at=0;
  u32 request=0,last_activity=0;
  u32 ring_ms=20000, active_ring_ms=20000, dim_ms=30000;
  bool dim=false;
  int enroll_slot=0, greet_slot=0, grant_track=-1, seen_slot=0, seen_tag=0;u32 seen_at=0;
  u8 status=0;
  Painter paint;
  Record data;Codes codes;Points cal,trial;
  int code_owner=0,next_owner=0,req_prefix=-1,granted=-1;
  Job job;
  View view=View::HOME,back=View::HOME,target=View::HOME;
  int notice=T_NOTSET;int notice_n=0;
  u32 since=0,anim_at=0,anim_last=0;int anim_frame=-1,shown_left=-1;bool anim_wait=false;u32 duration=0,blocked_at=0,now=0;
  bool ready=false,blocked=false,cal_ok=false,anim_done=true;
  int point=0,digits=0;int lights=0;u8 entered[7]{},pending[6]{};
  Event output=Event::NONE;

  int opt(int id)const{return cfg.set[id];}
  u8 msg[2][MAX_TEXT+1]{}, msg_stage[2][MAX_TEXT+1]{};int msg_style=0;
  static constexpr int MSG=200;
  const u8 *txt(int id)const{
    if(id>=MSG)return msg[id-MSG][0]||id>MSG?msg[id-MSG]:txt(T_MSG);
    return cfg.text[id][0]?cfg.text[id]:defaults_cache[id];
  }
  int lang=-1;
  bool english()const{return cfg.set[S_LANG]==1;}
  const char *L(const char *de,const char *en)const{return english()?en:de;}
  void load_lang(){
    if(lang==cfg.set[S_LANG])return;
    lang=cfg.set[S_LANG];
    for(int i=0;i<TEXT_COUNT;++i)encode_utf8(lang?TEXT_DEFAULTS_EN[i]:TEXT_DEFAULTS[i],defaults_cache[i]);
    if(wifi)encode_utf8(WIFI_BOOT[lang?1:0],defaults_cache[T_BOOT_D]);
    if(!has_reader())for(const AltText &a:NOREADER_TEXTS)encode_utf8(a.text[lang?1:0],defaults_cache[a.id]);
  }

  const u8 *fixed(const char *s,u8 *buf){encode_utf8(s,buf);return buf;}
  // ---- WLAN-Modell ----
  bool wifi=false,net_up=false,hotspot=false;char net_name[33]{},net_pass[12]{};
  void use_wifi(const char *name){
    wifi=true;lang=-1;strncpy(net_name,name,32);net_name[32]=0;
    Hotspot h;
    if(!storage("hotspot",h,false)||h.pass[10]||strlen(h.pass)!=10){h=Hotspot{};new_pass(h.pass);storage("hotspot",h,true);}
    memcpy(net_pass,h.pass,sizeof(net_pass));
    if(!storage("ownpass",own,false)||own.pass[63]||!valid_pass((const u8*)own.pass,strlen(own.pass)))own=OwnPass{};
  }
  static void new_pass(char *out){
    // Ohne leicht verwechselbare Zeichen.
    static const char A[]="abcdefghjkmnpqrstuvwxyz23456789";
    for(int i=0;i<10;++i)out[i]=A[(random32()>>8)%(sizeof(A)-1)];
    out[10]=0;
  }
  // ---- Schutz des Einrichtungs-WLANs ----
  // Vor der Kopplung steht das Passwort auf dem Display. Danach gilt nur das eigene Passwort,
  // das nie angezeigt wird. Fehlt es, bleibt das Einrichtungs-WLAN aus.
  OwnPass own;bool ap_guard=false,rescue=false;u32 rescue_at=0;char rescue_pass[12]{};
  static bool valid_pass(const u8 *p,size_t n){
    if(n<8||n>63||p[0]==' '||p[n-1]==' ')return false;
    for(size_t i=0;i<n;++i)if(p[i]<32||p[i]>126)return false;
    return true;
  }
  bool has_own()const{return own.pass[0]!=0;}
  bool set_own(const u8 *p,size_t n){
    if(!valid_pass(p,n))return false;
    OwnPass next;memcpy(next.pass,p,n);
    bool ok=storage("ownpass",next,true);
    if(ok){own=next;end_rescue();}
    clear_mem(&next,sizeof(next));
    return ok;
  }
  // Passwort, mit dem das Einrichtungs-WLAN öffnet. nullptr: Es bleibt aus.
  const char *ap_pass()const{return !ap_guard?net_pass:rescue?rescue_pass:has_own()?own.pass:nullptr;}
  bool pass_hidden()const{return ap_guard&&!rescue;}
  const char *shown_pass()const{return rescue?rescue_pass:ap_guard?"":net_pass;}
  void net_redraw(){if(view==View::BOOT&&!linked){anim_done=false;anim_frame=-1;render();}}
  void set_guarded(bool on){
    if(ap_guard==on)return;
    ap_guard=on;end_rescue();
    if(!on){
      // Nach dem Entkoppeln gelten weder das eigene noch das früher angezeigte Passwort.
      own=OwnPass{};storage("ownpass",own,true);
      Hotspot h;new_pass(h.pass);storage("hotspot",h,true);memcpy(net_pass,h.pass,sizeof(net_pass));
    }
    net_redraw();
  }
  // Die Taste am Gerät gibt für einige Minuten ein einmaliges Passwort frei.
  bool start_rescue(u32 t){
    if(!wifi||!ap_guard||net_up||!ready||remote_pin||view==View::WAIT||view==View::FATAL||view==View::UPDATE)return false;
    if(view==View::CAL){if(!valid(cal))return false;cal_ok=true;point=0;}
    if(!cal_ok)return false;
    new_pass(rescue_pass);rescue=true;rescue_at=t;
    now=last_activity=t;dim=false;linked=heard=false;change(View::BOOT);
    return true;
  }
  void end_rescue(){if(!rescue)return;rescue=false;clear_mem(rescue_pass,sizeof(rescue_pass));net_redraw();}
  void rescue_tick(u32 t){if(rescue&&(net_up||t-rescue_at>=RESCUE_MS))end_rescue();}
  void set_net(bool up,bool ap){
    if(up==net_up&&ap==hotspot)return;
    net_up=up;hotspot=ap;if(up)end_rescue();net_redraw();
  }
  bool on_net()const{return (status&2)||(wifi&&net_up);}
  // Zeigt das Einrichtungs-WLAN, wenn das gespeicherte WLAN fehlt.
  bool net_help()const{return wifi&&(hotspot||rescue)&&!net_up&&!first_run;}
  void show_net(u32 t){
    if(!ready||!net_help()||view!=View::HOME)return;
    wake(t);now=t;linked=heard=false;change(View::BOOT);
  }

  // ---- Kopplung mit Home Assistant ----
  bool unpaired=false;int pair_code=-1;bool pair_cancel=false;
  bool can_pair()const{return ready&&cal_ok&&!remote_pin&&(view==View::HOME||view==View::BOOT||view==View::PAIR||(view==View::NOTICE&&!ringing()&&!checking()));}
  // Ohne Code wartet die Ansicht darauf, dass Home Assistant die Kopplung beginnt.
  void show_pair(int code,u32 t){
    if(!ready||view==View::FATAL||view==View::UPDATE)return;
    now=last_activity=t;dim=false;pair_code=code;pair_cancel=false;
    if(view==View::CAL){if(!valid(cal))return;cal_ok=true;point=0;}
    change(View::PAIR);
  }
  void end_pair(u32 t){
    pair_code=-1;
    if(view!=View::PAIR)return;
    now=last_activity=t;
    if(first_run){linked=heard=false;hello_at=now;change(View::BOOT);}else change(View::HOME);
  }
  void set_unpaired(bool on,u32 t){
    unpaired=on;
    if(!on)return;
    mark_paired(1);
    if(!ready||view==View::FATAL)return;
    first_run=true;linked=heard=false;up_n=0;now=t;dim=false;
    if(view!=View::CAL)change(cal_ok?View::BOOT:View::CAL);
  }

  // ---- Firmware-Update ----
  int progress=0;
  bool can_update()const{return !ready||view==View::FATAL||(!remote_pin&&(view==View::HOME||view==View::BOOT||view==View::CAL||view==View::NOTICE)&&!ringing()&&!checking());}
  void begin_update(u32 t){
    flush_cfg();now=t;progress=0;
    if(!ready||view==View::FATAL)return;
    dim=false;last_activity=t;change(View::UPDATE);
  }
  void set_progress(int p,u32 t){
    now=t;
    if(view!=View::UPDATE||p==progress||(p<100&&(p<progress+2||paint.busy())))return;
    progress=p;redraw(68,172,64,176);
  }
  void end_update(u32 t){
    if(view!=View::UPDATE)return;
    now=last_activity=t;change(first_run&&cal_ok?View::BOOT:cal_ok?View::HOME:View::CAL);
  }
  void update_screen(){
    u8 buf[MAX_TEXT+1];char b[8];int n=0;
    paint.arc(120,120,44,6,0,360,C(S_COL_CARD));
    if(progress>0)paint.arc(120,120,44,6,0,3.6f*progress,C(S_COL_ACCENT));
    if(progress>=100)b[n++]='1';
    if(progress>=10)b[n++]='0'+progress/10%10;
    b[n++]='0'+progress%10;b[n++]=' ';b[n++]='%';b[n]=0;
    paint.fit({&f_head,&f_label},fixed(b,buf),120,120,76,C(S_COL_TEXT));
    paint.fit({&f_title2,&f_head,&f_label},fixed(L("Update läuft","Updating"),buf),120,204,224,C(S_COL_TEXT));
    paint.para(f_body,fixed(L("Bitte das Gerät nicht ausschalten.","Please keep the device powered on."),buf),120,240,220,C(S_COL_MUTED));
  }
  bool bit(int base,int i)const{return (opt(base+i/10)>>(i%10))&1;}
  const u8 *fmt(int id,int n,u8 *out)const{
    const u8 *s=txt(id);int k=0;
    for(int i=0;s[i]&&k<MAX_TEXT;++i){
      if(s[i]=='{' - 31&&s[i+1]=='n'-31&&s[i+2]=='}'-31){if(n>=10&&k<MAX_TEXT-1)out[k++]='0'-31+n/10%10;out[k++]='0'-31+n%10;i+=2;}
      else out[k++]=s[i];
    }
    out[k]=0;return out;
  }
  const u8 *user_name(int slot,u8 *out)const{
    return cfg.text[USER_TEXT[slot-1]][0]?cfg.text[USER_TEXT[slot-1]]:fmt(T_SLOT,slot,out);
  }
  const u8 *chan_name(int i,u8 *out)const{
    if(cfg.text[CHAN_TEXT[i]][0])return cfg.text[CHAN_TEXT[i]];
    char b[12];strcpy(b,L("Kanal 1","Channel 1"));b[strlen(b)-1]='1'+i;encode_utf8(b,out);return out;
  }
  const u8 *prefix_name(int d,u8 *out)const{
    if(cfg.text[T_PREFIX0+d][0])return cfg.text[T_PREFIX0+d];
    char b[12];strcpy(b,L("Vorwahl 0","Prefix 0"));b[strlen(b)-1]='0'+d;encode_utf8(b,out);return out;
  }
  // Vorwahlen gelten nur beim Zutritt.
  bool prefixing()const{return view==View::ENTER&&!menu_login&&opt(S_PREFIX0);}
  int visible()const{int m=0;for(int i=0;i<CHANNELS;++i)if(opt(CHAN_SET[i]+2))m|=1<<i;return m;}
  int shown()const{return visible()&(session?allowed:plus::ALL);}
  bool is_trigger(int i)const{return opt(CHAN_SET[i]+1);}
  int switchable()const{int m=shown()&~opt(S_KEEP0)&~(session?0:guarded());for(int i=0;i<CHANNELS;++i)if(is_trigger(i))m&=~(1<<i);return m;}
  static int count(int m){int n=0;for(;m;m>>=1)n+=m&1;return n;}
  // Nummer des n-ten gesetzten Bits oder -1.
  static int nth(int m,int n){for(int i=0;i<16;++i)if((m>>i&1)&&!n--)return i;return -1;}
  int per_page()const{return view==View::CHOOSE&&count(choices)<=4?4:3;}
  int pages()const{int n=count(view==View::CHOOSE?choices:shown());return n?(n+per_page()-1)/per_page():1;}
  void next_page(){page=(page+1)%pages();render();}
  // Die ersten drei Kanäle laufen über eigene Schalter, die übrigen über das Zahlenprotokoll.
  void set_extra(int i,bool on){
    if(bool(lights>>i&1)==on)return;
    lights^=1<<i;send_up(plus::CHAN_UP+i*2+on);
    redraw_chan(i);
  }
  // ---- Geschützte Kanäle und Sensorwerte ----
  int asking=-1;u32 asked=0;  // Kanal, für den gerade eine Anmeldung läuft
  u8 values[SENSORS][MAX_TEXT+1]{};u32 values_at=0;bool valued=false;
  bool gridded()const{return opt(S_LAYOUT)==2;}
  int guarded()const{return gridded()?opt(S_GUARD0):0;}
  void redraw_chan(int i){
    if(view==View::LIGHT)render();
    else if(view==View::HOME&&gridded())redraw_tile(grid::CHAN+i);
  }
  void set_value(int k,const u8 *v){
    values_at=now;valued=true;
    if(!memcmp(values[k],v,MAX_TEXT+1))return;
    memcpy(values[k],v,MAX_TEXT+1);
    if(view==View::HOME&&gridded())redraw_tile(grid::SENSOR+k);
  }
  bool needs_both(int slot)const{return bit(menu_login?(int)S_TWOFA_MENU0:(int)S_TWOFA0,slot-1);}

  void set_ring_seconds(unsigned seconds){ring_ms=seconds*1000u;}
  void set_dim_seconds(unsigned seconds){dim_ms=seconds*1000u;}
  bool ringing()const{return view==View::NOTICE&&notice==T_RING;}
  bool checking()const{return view==View::NOTICE&&(notice==T_CHECKING||notice==T_APPROVE);}
  bool approving()const{return view==View::NOTICE&&notice==T_APPROVE;}
  u32 menu_ms()const{return opt(S_MENU_S)*1000u;}
  u32 request_ms()const{return hold_ms?hold_ms:opt(S_REQUEST_S)*1000u;}
  void wake(u32 t){last_activity=t;if(dim){dim=false;render();}}
  // Antworten und Zeitablauf nach dem Klingeln schließen sich von selbst.
  bool after_ring()const{return notice==T_COMING||notice==T_DECLINE||notice==T_MISSED||notice==T_REPLY1||notice==T_REPLY2||notice==T_REPLY3;}
  int volume_of(int fn)const{int v=opt(S_VOL_RING+fn-S_TRACK_RING);return v>100?opt(S_VOLUME):v;}
  // Spielt den Ton einer Funktion mit deren Lautstärke.
  void cue(int fn,int track=-1){
    bool bell=fn==S_TRACK_RING,loop=bell&&opt(S_RING_LOOP);
    if(track<0)track=opt(bell&&!loop?(int)S_TRACK_ONCE:fn);
    int v=volume_of(fn);
    if(track>0&&v)audio.play(track,v,opt(S_EQ),loop,bell);
  }

  // ---- Bewegungsmelder ----
  bool motion=false,pir_raw=false;u32 pir_at=0,motion_at=0;
  void sense(bool raw,u32 t){
    if(raw!=pir_raw){pir_raw=raw;pir_at=t;}
    bool on=motion;
    if(!opt(S_MOTION_ON)||!has_pir())on=false;
    else if(raw&&(motion||t-pir_at>=opt(S_MOTION_DELAY)*1000u)){on=true;motion_at=t;}
    else if(motion&&t-motion_at>=opt(S_MOTION_HOLD)*1000u)on=false;
    if(on&&raw&&opt(S_MOTION_WAKE))wake(t);
    if(on!=motion){motion=on;if(status&2)send_up(proto::EVENT+(on?proto::EV_MOTION:proto::EV_STILL));}
  }

  // ---- Start ----
  // paired: 1 = Ersteinrichtung offen, 2 = abgeschlossen.
  u8 paired=0;
  u32 joined_at=0,linked_at=0,hello_at=0;bool linked=false,heard=false,first_run=false;
  bool in_setup()const{return view==View::BOOT&&first_run&&!linked;}
  void mark_paired(u8 v){if(paired!=v){paired=v;storage("paired",paired,true);}}
  void start_boot(){
    if(!ready||view==View::FATAL)return;
    if(unpaired)mark_paired(1);
    first_run=paired!=2;
    if(!first_run&&!opt(S_BOOT_S))return;
    // Bei der Ersteinrichtung wird zuerst der Touchscreen kalibriert.
    linked=heard=false;hello_at=now;change(first_run&&!cal_ok?View::CAL:View::BOOT);
  }
  void end_boot(){first_run=false;last_activity=now;change(cal_ok?View::HOME:View::CAL);}
  void boot_tick(){
    u32 gone=now-since;
    if(!linked){
      bool done;
      if(first_run){
        // Die Ersteinrichtung wartet ohne Zeitlimit auf die Integration.
        done=(status&2)&&heard&&gone>=1500;
        if((status&2)&&!heard&&now-hello_at>=10000){hello_at=now;send_up(proto::HELLO+proto::VERSION);}
      }else{
        // Nach dem Beitritt kurz auf eine Antwort von Home Assistant warten.
        done=(status&2)&&gone>=2500&&(heard||now-joined_at>=6000);
      }
      if(done){linked=true;linked_at=now;anim_at=now;anim_done=false;anim_wait=true;anim_frame=-1;render();}
      else if(!first_run&&gone>=(net_help()?(rescue?RESCUE_MS:60000u):opt(S_BOOT_S)*1000u))end_boot();
    }else if(now-linked_at>=(first_run?5000u:1500u))end_boot();
  }

  // ---- Transport ----
  void send_up(u32 v){if(up_n<48)uplink[up_n++]=v;else uplink[47]=v;}
  u32 pop_up(){u32 v=uplink[0];--up_n;memmove(uplink,uplink+1,up_n*sizeof(u32));return v;}
  void report_status(){
    u32 m=0;
    if(cal_ok)m|=1<<12;
    if(status&1)m|=1<<13;
    if(blocked)m|=1<<14;
    if(motion)m|=1<<15;
    send_up(proto::STOCK+stock());
    send_up(proto::STATUS+m);
  }
  // Besitzer und kurze Kennung eines Schlüssels. Die Karten-ID selbst bleibt auf dem Gerät.
  u32 tag_info(int i)const{
    const Tag &g=data.tags[i];
    if(!g.owner)return 0;
    u32 h=FNV0;for(u8 b:g.key)h=fnv(h,b);
    return g.owner*256u+(h&255);
  }
  u32 stock()const{
    u32 h=FNV0;
    for(int i=0;i<TAGS;++i){u32 v=tag_info(i);if(v){h=fnv(h,i);h=fnv(h,v>>8);h=fnv(h,v&255);}}
    for(int i=0;i<4;++i)h=fnv(h,(data.pins>>(8*i))&255);
    for(int i=0;i<CODES;++i){u32 v=code_info(i);if(v){h=fnv(h,i);h=fnv(h,v>>8);h=fnv(h,v&255);}}
    return h&0x3FFFF;
  }
  u32 code_info(int i)const{const Code &c=codes.c[i];return c.owner?c.owner*256u+c.verifier[0]:0;}
  void report_code(int i){send_up(more::CODEINFO+i*8192u+code_info(i));}
  bool any_pin()const{if(data.pins)return true;for(const Code &c:codes.c)if(c.owner)return true;return false;}
  void report_tag(int i){send_up(proto::TAGINFO+i*8192u+tag_info(i));}
  // Lebenszeichen für Home Assistant, wenn länger nichts gesendet wurde.
  u32 alive_ms=0;int alive_n=0;
  void heartbeat(u32 t){
    if(!alive_ms||!(status&2)||up_n||request||view==View::FATAL||t-published_at<alive_ms)return;
    alive_n^=1;send_up(proto::ALIVE+alive_n);
  }
  // Nächster Wert für den Sensor "Kartenanfrage" oder -1. Anfragen haben Vorrang.
  int next_uplink(u32 t){
    if(!checking())request=0;
    // Wechsel erst melden, wenn die Warteschlange leer ist. So geht nur der aktuelle Stand hinaus.
    if(watch&&(status&2)&&!up_n&&!request&&activity()!=told){told=activity();send_up(proto::STATE+told);}
    if(hw_watch&&(status&2)&&!up_n&&!request)hw_report(t);
    if(wifi){
      // Über WLAN kommt jeder Wert sofort und einzeln an. Ohne Verbindung wartet er.
      if(!(status&2))return -1;
      if(request&&asked){u32 v=asked;asked=0;published_at=t;return v;}
      if(request&&request!=published){published=request;published_at=t;return request;}
      if(!up_n)return -1;
      u32 v=pop_up();published_at=t;if(!request)published=v;return v;
    }
    if(request){
      if(request==published)return -1;
      // Die Ankündigung einer Kachel braucht Abstand zur folgenden Anfrage.
      if(asked){if(t-published_at<300)return -1;published=asked;asked=0;published_at=t;return published;}
      if(published>=(u32)grid::ASK&&published<(u32)grid::ASK+CHANNELS*grid::ASK_TOKEN&&t-published_at<300)return -1;
      published=request;published_at=t;return request;
    }
    if(published>=plus::PICK&&published<2000000){published=0;published_at=t;return 0;}
    if(!up_n||t-published_at<300)return -1;
    // Gleiche Werte hintereinander würden in Home Assistant nicht ankommen.
    u32 v=uplink[0]==published?0:pop_up();
    published=v;published_at=t;return v;
  }
  void touch_cfg(){cfg_dirty=cfg_redraw=true;cfg_at=now;load_lang();}
  void flush_cfg(){
    if(!cfg_dirty)return;
    cfg_dirty=false;
    cfg.store();
  }
  void frame(int v){
    int type=v>>20,p=v&0xFFFFF;
    switch(type){
      case 0:{
        int id=p>>12;
        if(id==proto::RESET_ITEM){cfg.defaults();stage_id=-1;touch_cfg();send_up(proto::ACK+(id<<12));return;}
        if(id<BASE_TEXTS)begin_text(id,p);else stage_id=-1;
        return;}
      case 1:{
        int idx=p>>15;
        if(stage_id<0||idx*2>=stage_len)return;
        stage[idx*2]=(p>>8)&127;stage[idx*2+1]=(p>>1)&127;stage_mask|=1u<<idx;
        if(p&1)send_up(proto::ECHO+idx);
        return;}
      case 2:if((p>>14)<BASE_SETTINGS)set_number(p>>14,p&0x3FFF);return;
      case 3:{
        if((p>>12)<BASE_TEXTS)end_text(p>>12,p&0xFFF);
        else if((p>>12)>=grid::END){int id=grid_text((p>>12)-grid::END);if(id>=0)end_text(id,p&0xFFF);}
        else if((p>>12)-BASE_TEXTS<GRID_FIRST-NEW_FIRST)end_text(NEW_FIRST+(p>>12)-BASE_TEXTS,p&0xFFF);
        return;}
    }
  }
  // Texte ab MSG sind flüchtig und gehören zur nächsten Nachricht.
  static constexpr int VALUE=210;  // flüchtige Sensorwerte
  static bool grid_item(int id){return (id>=GRID_FIRST&&id<MSG)||id>=VALUE;}
  static int grid_k(int id){return id>=VALUE?grid::VALUE+id-VALUE:id-GRID_FIRST;}
  static int grid_text(int k){return k<TEXT_COUNT-GRID_FIRST?GRID_FIRST+k:k>=grid::VALUE&&k<grid::VALUE+SENSORS?VALUE+k-grid::VALUE:-1;}
  void grid_frame(int p){
    int k=p>>12;
    if(k>=grid::SETTING&&k<grid::VALUE){if(k-grid::SETTING<SETTING_COUNT-GRID_SETTINGS)set_number(GRID_SETTINGS+k-grid::SETTING,p&0xFFF);return;}
    int id=grid_text(k);if(id>=0)begin_text(id,p);else stage_id=-1;
  }
  static int wire_of(int id){return id>=VALUE?(600+grid::VALUE+id-VALUE)&255:id<BASE_TEXTS?id:id>=MSG?ext::MSG_TITLE+id-MSG:Config::wire(id);}
  void begin_text(int id,int p){
    int len=(p>>6)&63,seq=(p>>1)&31;
    // Dieselbe Übertragung noch einmal: bereits empfangene Teile bleiben erhalten.
    if(!(id==stage_id&&len==stage_len&&seq==stage_seq)){
      stage_id=len<=MAX_TEXT?id:-1;stage_len=len;stage_seq=seq;stage_mask=0;memset(stage,0,sizeof(stage));
    }
    if((p&1)&&stage_id>=0)send_up(proto::ECHO+100+seq);
  }
  void end_text(int id,int crc){
    int w=wire_of(id);bool x=id>=BASE_TEXTS;int up=id>=NEW_FIRST&&id<MSG?plus::UP:ext::UP,k=w,span=64;
    if(grid_item(id)){up=grid::UP;k=grid_k(id);span=grid::SPAN;}
    int pairs=(stage_len+1)/2;
    bool full=stage_id==id&&stage_mask==((1u<<pairs)-1),ok=full;
    if(ok){stage[stage_len]=0;ok=code_len(stage)==stage_len&&int(fnv_text(FNV0,w,stage,stage_len)&0xFFF)==crc;}
    if(!ok){
      if(full)stage_id=-1;
      send_up(x?up+(span<<12)+k:proto::NACK+id);return;
    }
    stage_id=-1;
    if(id>=VALUE)set_value(id-VALUE,stage);
    else if(id>=MSG)memcpy(msg_stage[id-MSG],stage,MAX_TEXT+1);
    else if(memcmp(cfg.text[id],stage,MAX_TEXT+1)){memcpy(cfg.text[id],stage,MAX_TEXT+1);touch_cfg();}
    send_up(x?up+(k<<12)+crc:proto::ACK+(id<<12)+crc);
  }
  void set_number(int id,u16 val){
    if(id>=SETTING_COUNT)return;
    bool x=id>=BASE_SETTINGS;int w=Config::num_wire(id),up=id>=NEW_SETTINGS?plus::UP:ext::UP,k=w,span=64;
    if(id>=GRID_SETTINGS){up=grid::UP;k=grid::SETTING+id-GRID_SETTINGS;span=grid::SPAN;}
    if(val<SETTING_DEFS[id].lo||val>SETTING_DEFS[id].hi){send_up(x?up+(span<<12)+k:proto::NACK+w);return;}
    if(cfg.set[id]!=val){cfg.set[id]=val;touch_cfg();}
    send_up((x?up:proto::ACK)+(k<<12)+(fnv_num(FNV0,w,val)&0xFFF));
  }
  static int ext_text(int k){return k>=ext::MSG_TITLE&&k<=ext::MSG_BODY?MSG+k-ext::MSG_TITLE:(k>ext::MSG_BODY?k-2:k)<NEW_FIRST-BASE_TEXTS?BASE_TEXTS+(k>ext::MSG_BODY?k-2:k):-1;}
  void ext_frame(int v){
    int p=v&0x3FFFF,id;
    switch(v>>18){
      case 0:id=ext_text(p>>12);if(id>=0)begin_text(id,p);else stage_id=-1;return;
      case 1:
        id=p>>12;
        if(id>=32){if(NEW_SETTINGS+id-32<GRID_SETTINGS)set_number(NEW_SETTINGS+id-32,p&0xFFF);}
        else if(id<GRID_FIRST-NEW_FIRST)begin_text(NEW_FIRST+id,p);else stage_id=-1;
        return;
      case 7:if(checking()&&request&&now-since<request_ms()&&(p&255)==int(request%256))new_answer(p>>8);return;
      case 2:if((p>>12)<NEW_SETTINGS-BASE_SETTINGS)set_number(BASE_SETTINGS+(p>>12),p&0xFFF);return;
      case 3:id=ext_text(p>>12);if(id>=0)end_text(id,p&0xFFF);return;
      case 4:if(p<86400)set_clock(p);else if(p<grid::DATE+40000)set_date(p-grid::DATE);return;
      case 5:if(p>=hw::HALF){hw_frame(p-hw::HALF);return;}if((p>>9)<=9)set_weather(p>>9,(p&511)-100);return;
      case 6:if(p>=hw::COLOR){int v=p-hw::COLOR;hw_color(layout.strip(v>>16),v&0xFFFF);return;}show_message((p&0xFFF)*1000u,(p>>12)&3,(p>>14)&1);return;
    }
  }

  // ---- Uhrzeit und Wetter ----
  bool has_clock=false;u32 clock_s=0,clock_at=0,weather_at=0;int weather=0,temp=0,shown_min=-1;
  int day=-1,shown_day=-1;  // Tage seit 2020, ab 0.17.0
  u32 clock_now()const{return (clock_s+(now-clock_at)/1000)%86400;}
  void set_clock(u32 s){if(day>=0&&has_clock)day=today();clock_s=s;clock_at=now;has_clock=true;}
  void set_date(int d){day=d;if(view==View::HOME&&gridded())redraw_info(2);}
  // Tage seit 2020 samt der Tage, die seit dem letzten Stellen der Uhr vergangen sind.
  int today()const{return day<0||!has_clock?-1:day+int((clock_s+(now-clock_at)/1000)/86400);}
  void set_weather(int w,int t){
    weather_at=now;
    if(w==weather&&(t==temp||!w))return;
    weather=w;temp=t;if(view==View::HOME){if(gridded()){redraw_tile(grid::WEATHER);redraw_info(4);}else render();}
  }
  // Ob eine Info-Kachel den Teil zeigt: 1 Uhrzeit, 2 Datum, 4 Wetter.
  bool shows(int part)const{for(int k=0;k<TILES;++k)if(grid::info_parts(tile_what(tile(k)))&part)return true;return false;}
  void redraw_info(int part){
    for(int k=0;k<TILES;++k){
      int c=tile(k);if(!(grid::info_parts(tile_what(c))&part))continue;
      Box b=tile_box(c);
      if(paint.busy()||(opt(S_SHOW_SKY)&&b.y<units(s_sky.h)+8)){render();return;}
      redraw(b.y,b.y+b.h,b.x,b.x+b.w);
    }
  }
  bool clock_on()const{return has_clock&&(gridded()?find_tile(grid::CLOCK)>=0||shows(1):opt(S_SHOW_CLOCK));}
  void info_tick(){
    if(has_clock&&now-clock_at>=3600000u){if(day>=0)day=today();clock_s=clock_now();clock_at+=((now-clock_at)/1000)*1000;}
    // Ohne Nachschub veraltet das Wetter.
    if(weather&&now-weather_at>=3*3600000u)set_weather(0,0);
    if(valued&&now-values_at>=grid::STALE_MS){valued=false;memset(values,0,sizeof(values));if(view==View::HOME&&gridded())render();}
    if(view==View::HOME&&gridded()&&shows(2)&&today()!=shown_day&&!paint.busy()&&!(dim&&opt(S_DIM_LEVEL)==3))redraw_info(2);
    if(view==View::HOME&&clock_on()&&int(clock_now()/60)!=shown_min&&!paint.busy()&&!(dim&&opt(S_DIM_LEVEL)==3)){
      if(gridded()){redraw_tile(grid::CLOCK);redraw_info(1);}else if(opt(S_SHOW_SKY))render();else if(opt(S_LAYOUT))redraw(0,pick(96,94),0,240);else redraw(pick(120,116),pick(156,152),0,240);
    }
  }

  // ---- Nachrichten aus Home Assistant ----
  u32 msg_ms=0;bool msg_wait=false,msg_sound=false;int msg_next=0;
  void show_message(u32 ms,int style,bool sound){
    if(!msg_stage[1][0]||!ms)return;
    msg_ms=ms;msg_next=style;msg_sound=sound;msg_wait=true;
    deliver();
  }
  void deliver(){
    // Laufende Bedienung wird nicht unterbrochen.
    if(!msg_wait||!cal_ok||remote_pin||!(view==View::HOME||(view==View::NOTICE&&notice==MSG)))return;
    msg_wait=false;memcpy(msg,msg_stage,sizeof(msg));msg_style=msg_next;
    wake(now);note(MSG,View::HOME,msg_ms);
    if(msg_sound)cue(msg_style==2?S_TRACK_ERR:S_TRACK_OK);
  }
  // PIN aus Home Assistant in zwei Hälften zu je drei Ziffern.
  void pin_frame(int v){
    int slot=(v>>11)+1,half=(v>>10)&1,val=v&1023;
    // Werte ab 1000 in der ersten Hälfte kennzeichnen eine vierstellige PIN.
    if(slot>PIN_SLOTS||(half&&val>999)||(!half&&val>=1020))return;
    if(!half){pin_half=slot;pin_first=val;send_up(proto::ECHO+200+slot);return;}
    if(view==View::BOOT||(watch&&view==View::NOTICE&&notice==MSG))end_boot();
    bool ok=pin_half==slot&&idle()&&(slot<=USERS||next_owner>>8==slot);
    int owner=next_owner&255;next_owner=0;
    pin_half=-1;
    if(!ok){if(!idle())answer_state(false);send_up(proto::NACK+proto::PIN_ITEM+slot);return;}
    bool brief=pin_first>=1000;
    if(brief&&val>=500){pin_first=0;send_up(proto::NACK+proto::PIN_ITEM+slot);return;}
    int full=brief?(pin_first-1000)*500+val:pin_first*1000+val;pin_first=0;
    clear_mem(job.pin,6);
    for(int i=brief?3:5;i>=0;--i){job.pin[i]='0'+full%10;full/=10;}
    if(opt(S_STRONG_PIN)&&weak_pin(job.pin)){clear_mem(job.pin,6);send_up(proto::NACK+proto::PIN_ITEM+slot);return;}
    pin_slot=slot;code_owner=owner;remote_pin=true;target=View::PINREPEAT;
    begin_job();
  }
  // kind: 0 RFID, 1 PIN, +2 für die Anmeldung am Lichtmenü. tag: Nummer des Schlüssels oder 0.
  int req_kind=0,twofa_slot=0,twofa_tag=0;
  int req_off()const{return (int)request-((int)request>=ext::TWOFA?ext::TWOFA:1000000);}
  void start_request(int slot,int kind,int tag=0,bool both=false){
    if(menu_login)kind+=2;
    greet_slot=slot;grant_track=-1;req_kind=kind;hold_ms=0;alone=!both&&needs_both(slot);
    request=(both?ext::TWOFA:1000000)+(((kind*USERS+slot-1)*(TAGS+1)+tag)*90+random32()%90);
    announce();note(T_CHECKING,View::HOME,request_ms()+1000);
  }
  // cred: 0..USERS-1 persönliche PIN, danach weitere Codes. prefix: -1 ohne Vorwahl.
  void start_more(int slot,int cred,int prefix,int tag=0){
    greet_slot=slot;grant_track=-1;granted=-1;req_kind=menu_login?3:1;hold_ms=0;alone=!tag&&needs_both(slot);
    if(tag)request=more::BOTH+(((slot-1)*TAGS+tag-1)*PREFIXES+prefix)*more::BOTH_NONCE+random32()%more::BOTH_NONCE;
    else request=more::REQ+((((menu_login?1:0)*PIN_SLOTS+cred)*(PREFIXES+1))+prefix+1)*more::NONCE+random32()%more::NONCE;
    announce();note(T_CHECKING,View::HOME,request_ms()+1000);
  }
  void more_answer(int value){
    static const TextId why[]={T_NOACCESS,T_OUTTIME,T_EXPIRED,T_DISABLED,T_CONDITION,T_NOPREFIX};
    if(value>=2000&&value<3000){grant_track=value-2000;return;}
    int kind=req_kind,op=-1;
    if(value==(int)request){if(kind<2){request=0;calm();grant();}return;}
    if(value>=more::REPLY&&value<more::REPLY+more::OPS*more::TOKEN&&(value-more::REPLY)%more::TOKEN==(int)request%more::TOKEN)op=(value-more::REPLY)/more::TOKEN;
    if(op<0)return;
    if(op<more::MENU){request=0;note(why[op]);}
    else if(op<more::GRANT){if(kind>=2)open_menu(op-more::MENU);}
    else if(kind<2){request=0;calm();grant(op-more::GRANT);}
  }
  // Teilt Home Assistant vorab mit, für welche Kachel die Anmeldung gilt.
  void announce(){asked=menu_login&&asking>=0?grid::ASK+asking*grid::ASK_TOKEN+request%grid::ASK_TOKEN:0;}
  void open_menu(int mask){
    request=0;if(req_kind==3)calm();
    if(asking>=0){
      int i=asking;asking=-1;
      if(!(mask>>i&1)){note(T_NOACCESS);return;}
      cue(S_TRACK_OK);change(View::HOME);
      // Home Assistant führt den Befehl nur einmal und nur nach dieser Anmeldung aus.
      send_up(grid::ACT+i*2+!(lights>>i&1));
      if(is_trigger(i)){if(i<3)hw_trigger(i);triggered=i;triggered_at=now;render();}
      return;
    }
    session=greet_slot;allowed=mask;cue(S_TRACK_OK);change(View::LIGHT);
  }
  void new_answer(int op){
    static const TextId why[]={T_FAILED,T_REFUSED,T_NOANSWER,T_EARLY,T_NOPREFIX};
    if(op<5){request=0;note(why[op]);}
    else if(op>=plus::GRANT&&op<=plus::GRANT+PREFIXES){if(req_kind<2){request=0;if(req_kind==1)calm();grant(op-plus::GRANT);}}
    else if(op>plus::HOLD&&op<plus::WAIT){
      // Etwas länger warten, damit die Antwort von Home Assistant noch ankommt.
      hold_ms=(op-plus::HOLD)*5000u+plus::GRACE_MS;note(T_APPROVE,View::HOME,hold_ms+1000);
    }
    else if(op==plus::WAIT){hold_ms=plus::WAIT_MS;note(T_CHECKING,View::HOME,hold_ms+1000);}
    else if(op>=plus::MENU&&op<=plus::MENU+plus::ALL&&req_kind>=2)open_menu(op-plus::MENU);
  }
  void offer(int mask){
    if(req_kind==1)calm();
    origin=request;request=0;choices=mask;change(View::CHOOSE);
  }
  void choose(int bitno){
    request=plus::PICK+bitno*plus::PICK_TOKEN+origin%plus::PICK_TOKEN;
    grant_track=-1;hold_ms=0;alone=false;
    note(T_CHECKING,View::HOME,request_ms()+1000);
  }
  const u8 *choice_name(int bitno,u8 *out)const{
    return !bitno?txt(T_CHOOSE_MAIN):bitno>PREFIXES?txt(T_CHOOSE_OWN):prefix_name(bitno-1,out);
  }
  TextId deny_why(int value)const{
    static const TextId why[]={T_OUTTIME,T_EXPIRED,T_DISABLED,T_CONDITION};
    for(int i=0;i<4;++i)if(value==proto::DENY_WHY[i]+req_off())return why[i];
    return TextId(0);
  }

  // ---- Sperrstufe ----
  Guard guard;u32 calm_at=0;
  void keep(){storage("guard",guard,true);}
  u32 lock_ms()const{
    u32 s=opt(S_LOCK_S);
    if(opt(S_ESCALATE))for(int i=1;i<guard.level&&s<86400;++i)s*=2;
    return (s>86400?86400:s)*1000u;
  }
  void calm(){calm_at=now;if(guard.level){guard.level=0;keep();}}
  bool idle()const{return view==View::HOME&&cal_ok&&!remote_pin;}

  // ---- Bereitschaft für Befehle, die die Startseite voraussetzen ----
  // Gemeldet wird erst, nachdem Home Assistant danach gefragt hat.
  bool watch=false;int told=-1;
  int activity()const{
    if(!ready||view==View::FATAL||view==View::UPDATE||view==View::PAIR)return proto::ST_OTHER;
    if(!cal_ok||view==View::CAL)return proto::ST_CAL;
    if(remote_pin||view==View::WAIT||view==View::CHOOSE||checking())return proto::ST_CHECK;
    switch(view){
      case View::HOME:case View::BOOT:return proto::ST_READY;
      case View::LEARN:return proto::ST_LEARN;
      case View::PINSET:case View::PINREPEAT:return proto::ST_PINSET;
      case View::ENTER:return proto::ST_ENTER;
      case View::LIGHT:return proto::ST_MENU;
      case View::IDENT:return proto::ST_IDENT;
      case View::NOTICE:return notice==MSG?proto::ST_READY:ringing()?proto::ST_RING:back==View::PINSET?proto::ST_PINSET:proto::ST_NOTICE;
      default:return proto::ST_NOTICE;
    }
  }
  void answer_state(bool ok){if(!watch)return;told=activity();send_up((ok?proto::TAKEN:proto::REFUSED)+told);}

  void answer(int value,u32 t){
    now=t;
    if(!ready||view==View::FATAL||view==View::UPDATE)return;
    if(value>0){heard=true;if(status&2)mark_paired(2);}
    if(value>=proto::FRAME&&value<proto::FRAME_END){frame(value-proto::FRAME);return;}
    if(value>=ext::BASE&&value<ext::END){ext_frame(value-ext::BASE);return;}
    if(value>=grid::DOWN&&value<grid::DOWN+(grid::SPAN<<12)){grid_frame(value-grid::DOWN);return;}
    if(value>=proto::COLOR&&value<proto::COLOR+(1<<19)){int v=value-proto::COLOR;set_number(S_COL_BG+(v>>16),v&0xFFFF);return;}
    if(value>=proto::PIN&&value<proto::PIN+(PIN_SLOTS<<11)){pin_frame(value-proto::PIN);return;}
    if(ringing()&&t-since<active_ring_ms&&(value==1||value==2)){
      note(value==1?T_COMING:T_DECLINE);cue(value==1?S_TRACK_COMING:S_TRACK_DECLINE);return;
    }
    if(ringing()&&t-since<active_ring_ms&&value>=3&&value<=5){
      note(T_REPLY1+2*(value-3));cue(opt(S_REPLY1_NEG+value-3)?S_TRACK_DECLINE:S_TRACK_COMING);return;
    }
    // Befehle, die die Startseite voraussetzen, beenden die Startanimation.
    if((view==View::BOOT||(view==View::NOTICE&&notice==MSG))&&((value>100&&value<300)||value==83||(value>=more::CODE_LOCAL&&value<more::CODE_OWNER)))end_boot();
    if(value>=more::CODE_LOCAL&&value<more::CODE_OWNER+1000){
      bool local=value<more::CODE_OWNER;int v=value-(local?more::CODE_LOCAL:more::CODE_OWNER),k=v/32,owner=v%32;
      if(k>=CODES||owner<1||owner>USERS)return;
      if(!local){next_owner=(USERS+k+1)<<8|owner;send_up(proto::ECHO+200+USERS+k+1);}
      else if(idle()){pin_slot=USERS+k+1;code_owner=owner;wake(t);change(View::PINSET);answer_state(true);}
      else answer_state(false);
      return;
    }
    if(value>more::DEL_CODE&&value<=more::GET_CODE+CODES){
      int base=value/100*100,k=value%100;
      if(k<1||k>CODES)return;
      if(base==more::DEL_CODE){
        if(remote_pin||view==View::WAIT)return;
        Codes next=codes;next.c[k-1]=Code{};
        if(!save_codes(next))return;
        if(view==View::HOME)render();
      }
      report_code(k-1);
      if(base==more::DEL_CODE)report_status();
      return;
    }
    if(value>=plus::MOVE_TAG&&value<plus::MOVE_TAG+TAGS*32){
      int k=(value-plus::MOVE_TAG)/32,owner=(value-plus::MOVE_TAG)%32;
      if(owner<1||owner>USERS||remote_pin||view==View::WAIT||checking()||view==View::CHOOSE)return;
      if(data.tags[k].owner&&data.tags[k].owner!=owner){
        Record next=data;next.tags[k].owner=owner;
        if(!save(next))return;
        if(twofa_tag==k+1)change(View::HOME);
      }
      report_tag(k);report_status();
      return;
    }
    if(value>=plus::CHAN_SET+6&&value<plus::CHAN_SET+2*CHANNELS){
      int i=(value-plus::CHAN_SET)/2;
      lights=(lights&~(1<<i))|((value&1)<<i);
      redraw_chan(i);
      return;
    }
    if(value>=plus::CHOOSE&&value<plus::CHOOSE+(1<<plus::BITS)*16){
      int v=value-plus::CHOOSE;
      if(checking()&&request&&req_kind<2&&(v>>4)&&now-since<request_ms()&&(v&15)==int(request%16))offer(v>>4);
      return;
    }
    if(value>100&&value<700){
      int base=value/100*100,k=value%100;
      if(base>=proto::DEL_TAG){
        if(k>TAGS)return;
        if(base==proto::DEL_TAG){
          if(remote_pin||view==View::WAIT)return;
          Record next=data;next.tags[k-1]=Tag{};
          if(!save(next))return;
        }
        report_tag(k-1);
        if(base==proto::DEL_TAG)report_status();
        return;
      }
      if(k>USERS)return;
      bool free_now=idle()&&(base!=proto::ENROLL||has_reader());
      if(base==proto::ENROLL&&free_now){enroll_slot=k;wake(t);change(View::LEARN);}
      else if(base==proto::PIN_LOCAL&&idle()){pin_slot=k;wake(t);change(View::PINSET);}
      else if((base==proto::DEL_TAGS||base==proto::DEL_PIN)&&!remote_pin&&view!=View::WAIT){
        Record next=data;
        if(base==proto::DEL_TAGS){for(Tag &g:next.tags)if(g.owner==k)g=Tag{};}
        else{clear_mem(next.verifier[k-1],32);next.pins&=~(1u<<(k-1));}
        if(save(next))report_status();
      }
      if(base==proto::ENROLL||base==proto::PIN_LOCAL)answer_state(free_now);
      return;
    }
    // Vorhören mit einer bestimmten Lautstärke.
    if(value>=100000&&value<201000){
      int v=(value-100000)/1000;
      if(!ringing())audio.play(value%1000,v?v:40,opt(S_EQ),false);
      return;
    }
    if(value>1000&&value<2000){if(!ringing())audio.play(value-1000,opt(S_VOLUME)?opt(S_VOLUME):40,opt(S_EQ),false);return;}
    switch(value){
      case 70:send_up(proto::HELLO+proto::VERSION);return;
      case 74:send_up(proto::FIRMWARE+FW_VERSION);return;
      case 85:send_up(proto::DISPLAY+pick(40,28));return;  // Diagonale in Zehntelzoll
      case 71:report_status();return;
      case 72:flush_cfg();send_up(proto::HASH+cfg.hash());return;
      case 77:wake(t);return;
      case 73:send_up(proto::PINS+(data.pins&1023));send_up(proto::PINS+1024+((data.pins>>10)&1023));return;
      case 78:if(view==View::LEARN||view==View::IDENT||view==View::PINSET||view==View::PINREPEAT||(view==View::NOTICE&&back==View::PINSET))change(View::HOME);return;
      case 90:watch=true;told=activity();send_up(proto::STATE+told);return;
      case 83:
        if(view==View::IDENT){since=now;send_up(proto::EVENT+proto::EV_IDENT);}
        else if(idle()&&has_reader()){wake(t);seen_tag=seen_slot=-1;change(View::IDENT);send_up(proto::EVENT+proto::EV_IDENT);}
        else answer_state(false);
        return;
      case 80:wake(t);recalibrate(t);return;
      case 81:if(!ringing())audio.stop();return;
      case 82:if(blocked)unblock();calm();report_status();return;
      case 86:if(view==View::GOOD||view==View::LIGHT||view==View::HOME){wake(t);note(T_FAILED);}return;
      case grid::FRESH:values_at=now;return;
      case 84:msg_wait=false;if(view==View::NOTICE&&notice==MSG)change(View::HOME);return;
    }
    if(!checking()||!request||t-since>=request_ms())return;
    if(request<(u32)1000000){more_answer(value);return;}
    int kind=req_kind;
    if(value>=2000&&value<3000)grant_track=value-2000;
    else if(value==(int)request&&kind<2){request=0;if(kind==1)calm();grant();}
    else if(value==(int)request+8000000){request=0;note(T_NOACCESS);}
    else if(deny_why(value)){TextId why=deny_why(value);request=0;note(why);}
    else if(kind>=2&&value>=proto::MENU_GRANT&&value<proto::MENU_GRANT+8*400000){
      int v=value-proto::MENU_GRANT;
      if(v%400000==req_off())open_menu(v/400000);
    }
  }
  void health(bool rfid,bool joined){
    rfid=rfid&&has_reader();
    u8 state=(rfid?1:0)|(joined?2:0);
    if(status==state)return;
    u8 old=status;status=state;
    if(joined&&!(old&2)){joined_at=hello_at=now;told=-1;hw_forget();send_up(proto::HELLO+proto::VERSION);}
    if(in_setup()&&((old^state)&2))render();
    if(joined&&(old&2)&&((old^state)&1))report_status();
    if(view==View::LEARN||view==View::IDENT)render();
  }
  bool configured()const{
    if(any_pin())return true;
    if(!has_reader())return false;
    for(const Tag &g:data.tags)if(g.owner)return true;
    return false;
  }
  static bool keypad(View v){return v==View::ENTER||v==View::PINSET||v==View::PINREPEAT;}

  // ---- Darstellung ----
  u16 C(int id)const{return cfg.set[id];}
  void header(int id){
    paint.rect(9,8,43,43,14,C(S_COL_CARD));
    paint.icon(i_back,31,29,C(S_COL_TEXT));
    u8 buf[MAX_TEXT+1];
    paint.block({&f_head,&f_label,&f_body,&f_small},1,id==T_LOGIN_HINT&&asking>=0?chan_name(asking,buf):txt(id),144,29,176,C(S_COL_TEXT));
  }
  // Fortschritt der laufenden Animation in Sekunden.
  float clock()const{return opt(S_ANIMATE)?(now-anim_at)/1000.0f:10.0f;}
  enum Anim { A_NONE, A_CHECK, A_CROSS, A_SPIN, A_BELL, A_PULSE, A_LOCK, A_WAVE, A_RADIO, A_DOTS, A_DOWN, A_INFO };
  bool negative(int id)const{return opt(S_REPLY1_NEG+(id-T_REPLY1)/2);}
  Anim anim_of(int id)const{
    switch(id){
      case T_COMING:case T_IDENTOK:case T_STORED:case T_PINSAVED:return A_CHECK;
      case T_REPLY1:case T_REPLY2:case T_REPLY3:return negative(id)?A_CROSS:A_CHECK;
      case MSG:return msg_style==1?A_CHECK:msg_style==2?A_CROSS:A_INFO;
      case T_CHECKING:case T_WAIT:return A_SPIN;
      case T_RING:return A_BELL;
      case T_APPROVE:case T_EARLY:case T_OUTTIME:case T_IDENT:case T_SCAN:case T_SAME:case T_LOCKED:case T_NOTSET:case T_CALERROR:return A_PULSE;
      case T_FAULT:return A_NONE;
      default:return A_CROSS;
    }
  }
  Anim current_anim()const{
    switch(view){
      case View::HOME:return pointer()&&!opt(S_NFC_ANIM)?A_DOWN:A_NONE;
      case View::NOTICE:return anim_of(notice);
      case View::WAIT:return A_SPIN;
      case View::LEARN:return status&1?A_PULSE:A_CROSS;
      case View::IDENT:return anim_of(shown_msg());
      case View::BOOT:return first_run?(linked?A_NONE:A_DOTS):linked?A_CHECK:net_help()?A_NONE:A_RADIO;
      case View::GOOD:return opt(S_UNLOCK_ANIM)==0?A_LOCK:opt(S_UNLOCK_ANIM)==1?A_CHECK:A_WAVE;
      default:return A_NONE;
    }
  }
  // Warten und Prüfen behalten das Hintergrundbild, damit beim Zutritt wenig neu gezeichnet wird.
  bool over_home()const{return view==View::WAIT||(checking()&&!approving());}
  int anim_y()const{return (view==View::GOOD||over_home())?pick(228,212):(view==View::LEARN||view==View::IDENT)?pick(124,112):pick(120,100);}
  bool anim_loops(Anim a)const{return a==A_DOWN||a==A_DOTS||a==A_RADIO||a==A_SPIN||a==A_BELL||a==A_PULSE;}
  void check(int x,int y,float p,u16 c,float k=1){
    float a=clamp01(p*3),b=clamp01((p-0.33f)*1.5f);
    float x1=x-13*k,y1=y,x2=x-4*k,y2=y+9*k,x3=x+14*k,y3=y-10*k;
    if(a>0)paint.seg(x1,y1,x1+(x2-x1)*a,y1+(y2-y1)*a,5*k,c);
    if(b>0)paint.seg(x2,y2,x2+(x3-x2)*b,y2+(y3-y2)*b,5*k,c);
  }
  void badge(Anim a,int x,int y,u16 c,const Mask *m){
    float t=clock();
    u16 bg=C(S_COL_BG),card=C(S_COL_CARD);
    switch(a){
      case A_CHECK:{
        float p=ease(t/0.5f);
        paint.circle(x,y,int(30+15*p),card);
        paint.circle(x,y,35,bg);
        paint.arc(x,y,36,3,0,360*p,c);
        check(x,y,clamp01((t-0.25f)/0.4f),c);
        break;}
      case A_CROSS:{
        float s=t<0.6f?sinf(t*40)*7*(1-t/0.6f):0;int cx=x+int(s);
        paint.circle(cx,y,42,card);paint.circle(cx,y,35,c);paint.circle(cx,y,33,bg);
        if(m&&m!=&i_big_wrong){paint.icon(*m,cx,y,c);break;}
        float p=clamp01(t/0.15f),q=clamp01((t-0.12f)/0.15f);
        if(p>0)paint.seg(cx-10,y-10,cx-10+20*p,y-10+20*p,5,c);
        if(q>0)paint.seg(cx+10,y-10,cx+10-20*q,y-10+20*q,5,c);
        break;}
      case A_SPIN:{
        // Zwölf Punkte mit nachlaufender Spur.
        static const int8_t P[12][2]={{0,-36},{18,-31},{31,-18},{36,0},{31,18},{18,31},{0,36},{-18,31},{-31,18},{-36,0},{-31,-18},{-18,-31}};
        int head=int(t*12)%12;
        for(int i=0;i<12;++i){
          int age=(head-i+12)%12;
          paint.circle(x+P[i][0],y+P[i][1],age<3?6:5,blend(c,card,age>7?14:age*2));
        }
        paint.icon(*m,x,y,c);
        break;}
      case A_BELL:{
        float ph=fmodf(t,2.0f);
        bool live=opt(S_ANIMATE)&&ph<1.0f;
        float sw=live?sinf(ph*12.566f)*0.28f*(1-ph):0;
        if(live){
          int k=int(16*(1-ph));
          paint.arc(x,y,40,3,35,50,blend(bg,c,k));paint.arc(x,y,40,3,275,50,blend(bg,c,k));
          if(ph>0.15f){paint.arc(x,y,48,3,40,40,blend(bg,c,k));paint.arc(x,y,48,3,280,40,blend(bg,c,k));}
        }
        paint.circle(x,y,34,c);paint.circle(x,y,32,bg);
        float cs=cosf(sw),sn=sinf(sw);
        // Glocke schwingt um den Aufhängepunkt.
        auto X=[&](float px,float py){return x+px*cs-(py+16)*sn;};
        auto Y=[&](float px,float py){return y-16+px*sn+(py+16)*cs;};
        auto L=[&](float a1,float b1,float a2,float b2){paint.seg(X(a1,b1),Y(a1,b1),X(a2,b2),Y(a2,b2),3.5f,c);};
        const float pts[][2]={{-14,10},{-10,4},{-10,-3},{-7,-10},{0,-13},{7,-10},{10,-3},{10,4},{14,10},{-14,10}};
        for(int i=0;i<9;++i)L(pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1]);
        L(0,-13,0,-17);L(-3,15,3,15);
        break;}
      case A_PULSE:{
        float ph=opt(S_ANIMATE)?fmodf(t,1.6f)/1.6f:0;
        if(opt(S_ANIMATE))paint.arc(x,y,int(38+(y==pick(124,112)?10:13)*ph),2,0,360,blend(c,bg,int(16*ph)));
        paint.circle(x,y,37,c);paint.circle(x,y,35,bg);
        paint.icon(*m,x,y,c);
        break;}
      case A_INFO:{
        float p=ease(t/0.5f);
        paint.circle(x,y,int(30+15*p),card);
        paint.circle(x,y,35,bg);
        paint.arc(x,y,36,3,0,360*p,c);
        paint.circle(x,y-12,4,c);paint.seg(x,y-2,x,y+13,6,c);
        break;}
      case A_RADIO:{
        // Funkwellen breiten sich von der Mitte aus.
        float ph=opt(S_ANIMATE)?fmodf(t,1.8f)/1.8f:0.5f;
        for(int i=0;i<3;++i){
          float w=fmodf(ph+i/3.0f,1.0f);
          int k=int(16*(w<0.15f?w/0.15f:w<0.5f?1:1-(w-0.5f)/0.5f));
          u16 col=blend(bg,c,k);int r=int(14+36*w);
          paint.arc(x,y,r,3,45,90,col);paint.arc(x,y,r,3,225,90,col);
        }
        paint.circle(x,y,int(8+2*sinf(ph*6.2832f)),c);
        break;}
      case A_LOCK:{
        float p=ease(t/0.45f),o=ease((t-0.35f)/0.4f);
        paint.circle(x,y,int(34+18*p),blend(card,c,3));
        paint.arc(x,y,48,3,0,360*p,c);
        u16 col=blend(C(S_COL_TEXT),c,int(16*o));
        int lift=int(9*o);
        paint.arc(x,y-8-lift,11,5,270,180,col);
        paint.seg(x-11,y-8-lift,x-11,y,5,col);
        paint.seg(x+11,y-8-lift,x+11,y-lift*1.6f,5,col);
        paint.rect(x-18,y-2,36,28,6,col);
        paint.circle(x,y+10,4,bg);paint.seg(x,y+11,x,y+18,3,bg);
        break;}
      case A_WAVE:{
        for(int i=0;i<2;++i){
          float w=clamp01((t-i*0.2f)/0.8f);
          if(w>0&&w<1)paint.arc(x,y,int(20+32*ease(w)),3,0,360,blend(c,bg,int(16*w)));
        }
        float p=ease(t/0.4f);
        paint.circle(x,y,int(10+24*p),c);
        check(x,y,clamp01((t-0.3f)/0.35f),bg);
        break;}
      default:
        paint.circle(x,y,45,card);paint.circle(x,y,37,c);paint.circle(x,y,35,bg);paint.icon(*m,x,y,c);
    }
  }
  void style(int id,const Mask *&m,u16 &c)const{
    m=&i_big_wrong;c=C(S_COL_ERR);
    switch(id){
      case T_REPLY1:case T_REPLY2:case T_REPLY3:
        if(negative(id))m=&i_big_bell;else{m=&i_big_ok;c=C(S_COL_OK);}break;
      case MSG:
        if(msg_style==1){m=&i_big_ok;c=C(S_COL_OK);}else if(msg_style!=2){m=&i_big_bell;c=C(S_COL_ACCENT);}break;
      case T_APPROVE:case T_LOCKED:case T_WAIT:m=&i_big_lock;c=C(S_COL_ACCENT);break;
      case T_RING:m=&i_big_bell;c=C(S_COL_ACCENT);break;
      case T_EARLY:case T_WEAKPIN:case T_OUTTIME:case T_EXPIRED:case T_DISABLED:case T_NOPREFIX:m=&i_big_lock;break;
      case T_NOANSWER:case T_DECLINE:case T_MISSED:m=&i_big_bell;break;
      case T_COMING:case T_IDENTOK:case T_STORED:case T_PINSAVED:m=&i_big_ok;c=C(S_COL_OK);break;
      case T_IDENT:case T_CHECKING:case T_SCAN:case T_SAME:m=&i_big_key;c=C(S_COL_ACCENT);break;
      case T_NOTSET:m=&i_big_grid;c=C(S_COL_ACCENT);break;
      case T_CALERROR:m=&i_big_touch;c=C(S_COL_ACCENT);break;
    }
  }
  int shown_msg()const{if(view==View::IDENT)return !(status&1)?T_OFFLINE:seen_tag<0?T_IDENT:seen_tag?T_IDENTOK:T_DENIED;return view==View::WAIT?T_WAIT:view==View::LEARN?(status&1?T_SCAN:T_OFFLINE):view==View::FATAL?T_FAULT:notice;}
  void draw_badge(){
    if(in_setup()){setup_status();return;}
    if(view==View::BOOT){badge(current_anim(),120,anim_y(),linked?C(S_COL_OK):C(S_COL_ACCENT),&i_big_ok);return;}
    if(view==View::GOOD){badge(current_anim(),120,anim_y(),C(S_COL_OK),&i_big_ok);return;}
    int id=shown_msg();const Mask *m;u16 c;style(id,m,c);
    badge(anim_of(id),120,anim_y(),c,m);
  }
  void message(int n=0){
    int id=shown_msg(),y=anim_y();u8 buf[MAX_TEXT+1];
    draw_badge();
    int ty=y+(y>pick(120,100)?72:71);
    int lines=paint.block({&f_head,&f_label,&f_body,&f_small},1,fmt(id,n,buf),120,ty,228,C(S_COL_TEXT));
    int dy=ty+(lines>1?34:29);
    const u8 *d=fmt(id+1,n,buf);
    int room=view==View::LEARN||view==View::IDENT?2:3;
    const Font &f=Painter::count_lines(f_body,d,code_len(d),224,room)||!d[0]?f_body:f_small;
    paint.para(f,d,120,dy,224,C(S_COL_MUTED),room);
    draw_countdown();
  }
  // Restzeit in Sekunden für Ansichten mit sichtbarem Countdown, sonst -1.
  int countdown()const{
    u32 limit=ringing()?active_ring_ms:checking()?request_ms():view==View::LEARN?menu_ms():view==View::IDENT?proto::IDENT_S*1000u:0;
    if(!limit)return -1;
    if(approving()&&hold_ms>plus::GRACE_MS)limit-=plus::GRACE_MS;
    u32 gone=now-since;
    return gone>=limit?0:int((limit-gone+999)/1000);
  }
  int countdown_y()const{return approving()?pick(284,252):(view==View::LEARN||view==View::IDENT)?pick(280,268):over_home()?pick(318,290):pick(282,262);}
  void draw_countdown(){
    int s=countdown();shown_left=s;
    if(s<0)return;
    char b[12];int n=0;
    if(s>=100)b[n++]='0'+s/100%10;
    if(s>=10)b[n++]='0'+s/10%10;
    b[n++]='0'+s%10;b[n++]=' ';b[n++]='s';b[n]=0;
    u8 buf[MAX_TEXT+1];encode_utf8(b,buf);
    paint.fit({&f_label},buf,120,countdown_y(),120,C(S_COL_ACCENT));
  }
  void animate(){
    if(paint.busy())return;
    // Die Animation beginnt erst, wenn der Bildschirm vollständig gezeichnet ist.
    if(anim_wait){anim_wait=false;anim_at=now;anim_last=now-1000;}
    int left=countdown();
    if(left>=0&&left!=shown_left){int y=countdown_y();redraw(y-12,y+12,60,180);return;}
    if(!opt(S_ANIMATE)||anim_done)return;
    Anim a=current_anim();
    if(a==A_NONE){anim_done=true;return;}
    u32 ms=now-anim_at;
    if(a==A_DOWN){
      if(dim)return;
      int f=(ms%1800)/100;
      if(f==anim_frame)return;
      anim_frame=f;anim_last=now;redraw(H-36,H,0,W);return;
    }
    int frame=a==A_SPIN?ms*12/1000:a==A_BELL?(ms%2000<1000?ms/60:-(2+int(ms/2000))):a==A_PULSE?ms/100:a==A_RADIO?ms/60:a==A_DOTS?ms/250:ms/40;
    if(frame==anim_frame)return;
    anim_frame=frame;anim_last=now;
    if(!anim_loops(a)&&ms>1100)anim_done=true;
    if(a==A_DOTS){redraw(pick(316,280)+setup_drop(),pick(348,312)+setup_drop(),96,144);return;}
    int y=anim_y(),r=a==A_SPIN?44:54;
    // Unterhalb des Hintergrundbilds bleiben, das nur in ganzen Bildern gezeichnet wird.
    redraw(y==pick(228,212)?pick(162,160):y-r,y+r,120-r,120+r);
  }
  // Zeichnet einen Ausschnitt neu, einschließlich angrenzender Texte.
  void redraw(int from,int to,int left,int right){
    render();paint.clip(from,to,left,right);
  }
  // ---- Ersteinrichtung ----
  // Feste Texte: Vor der ersten Verbindung kann Home Assistant noch keine eigenen senden.
  bool setup_ap()const{return wifi&&hotspot&&!on_net()&&!linked;}
  // Auf dem kleinen Display rückt der Status unter den höheren Karten nach unten.
  int setup_drop()const{return SMALL&&setup_ap()?6:0;}
  void setup_dots(){
    int head=opt(S_ANIMATE)?int((now-anim_at)/250)%3:-1;
    for(int i=0;i<3;++i)paint.circle(108+12*i,pick(332,296)+setup_drop(),3,i==head?C(S_COL_ACCENT):blend(C(S_COL_BG),C(S_COL_MUTED),6));
  }
  void setup_status(){
    u8 buf[MAX_TEXT+1];
    if(linked){paint.fit({&f_label,&f_body},fixed(L("Erfolgreich verbunden","Connected successfully"),buf),120,pick(318,284),224,C(S_COL_OK));return;}
    paint.fit({&f_small},fixed(status&2?L("Warte auf Home Assistant","Waiting for Home Assistant"):wifi?(net_up?L("Warte auf Home Assistant","Waiting for Home Assistant"):hotspot?L("Mit diesem WLAN verbinden","Join this Wi-Fi network"):L("Verbinde mit WLAN","Connecting to Wi-Fi")):L("Suche Zigbee-Netzwerk","Looking for a Zigbee network"),buf),120,pick(310,274)+setup_drop(),224,C(S_COL_ACCENT));
    setup_dots();
  }
  void setup_screen(){
    static const char *const en[3][2]={
      {"Connect to Zigbee","Permit joining in Zigbee2MQTT."},
      {"Install integration","Load the Türpanel integration in Home Assistant."},
      {"Add device","Add Türpanel under Devices & services."}};
    static const char *const de[3][2]={
      {"Mit Zigbee verbinden","In Zigbee2MQTT das Anlernen erlauben."},
      {"Integration installieren","Integration Türpanel in Home Assistant laden."},
      {"Gerät hinzufügen","Unter Geräte & Dienste das Türpanel hinzufügen."}};
    static const char *const wen[3][2]={
      {"Connect to Wi-Fi","Joining the saved Wi-Fi network."},
      {"Add to Home Assistant","Add Türpanel under Devices & services."},
      {"Enter pairing code","The code appears here once setup starts."}};
    static const char *const wde[3][2]={
      {"Mit WLAN verbinden","Das gespeicherte WLAN wird gesucht."},
      {"Zu Home Assistant","Unter Geräte & Dienste das Türpanel hinzufügen."},
      {"Kopplungscode eingeben","Der Code erscheint hier, sobald es losgeht."}};
    auto steps=wifi?(english()?wen:wde):english()?en:de;
    u8 buf[MAX_TEXT+1];
    paint.fit({&f_title2,&f_head},fixed(L("Einrichtung","Setup"),buf),120,pick(30,26),224,C(S_COL_TEXT));
    // Auf dem kleinen Display weicht der Untertitel den höheren Karten.
    if(!setup_drop())paint.fit({&f_small},fixed(linked?L("Dein Türpanel ist jetzt eingerichtet.","Your Türpanel is now set up."):L("So verbindest du dein Türpanel:","How to connect your Türpanel:"),buf),120,pick(58,52),224,C(S_COL_MUTED));
    bool joined=on_net();
    // Mit offenem Einrichtungs-WLAN ist die erste Karte höher, die übrigen rücken zusammen.
    bool ap=setup_ap();
    for(int i=0;i<3;++i){
      int y=!ap?pick(80,66)+i*pick(72,66):i?pick(172,146)+(i-1)*pick(62,62):pick(74,48),h=!ap?pick(64,61):i?58:94;
      bool ok=linked||(i==0&&joined),active=joined?i>0:i==0;
      u16 col=ok?C(S_COL_OK):active?C(S_COL_ACCENT):C(S_COL_MUTED);
      paint.rect(8,y,224,h,12,C(S_COL_CARD));
      if(ap&&!i){
        paint.circle(30,y+h/2,13,col);
        u8 d='1'-31;paint.text(f_label,&d,1,30,y+h/2,20,C(S_COL_ON_ACCENT),CENTER);
        paint.fit({&f_label,&f_body,&f_small},fixed(net_name,buf),52,y+14,174,C(S_COL_TEXT),LEFT);
        paint.fit({&f_small},fixed(L("WLAN-Passwort:","Wi-Fi password:"),buf),52,y+32,174,C(S_COL_MUTED),LEFT);
        paint.fit({&f_body,&f_small},fixed(pass_hidden()?L("Dein eigenes Passwort","Your own password"):shown_pass(),buf),52,y+47,174,pass_hidden()?C(S_COL_TEXT):C(S_COL_ACCENT),LEFT);
        paint.fit({&f_small},fixed(L("Im Browser öffnen:","Open in your browser:"),buf),52,y+65,174,C(S_COL_MUTED),LEFT);
        paint.fit({&f_body,&f_small},fixed("http://192.168.4.1",buf),52,y+80,174,C(S_COL_ACCENT),LEFT);
        continue;
      }
      if(ap){
        paint.circle(30,y+h/2,13,blend(C(S_COL_CARD),C(S_COL_MUTED),5));
        u8 d='1'-31+i;paint.text(f_label,&d,1,30,y+h/2,20,C(S_COL_TEXT),CENTER);
        paint.fit({&f_label,&f_body,&f_small},fixed(steps[i][0],buf),52,y+14,174,C(S_COL_MUTED),LEFT);
        paint.block({&f_small},0,fixed(steps[i][1],buf),52,y+31,174,C(S_COL_MUTED),2,LEFT,true);
        continue;
      }
      paint.circle(30,y+pick(32,30),13,active||ok?col:blend(C(S_COL_CARD),C(S_COL_MUTED),5));
      if(ok)check(30,y+pick(32,30),1,C(S_COL_BG),0.5f);
      else{u8 d='1'-31+i;paint.text(f_label,&d,1,30,y+pick(32,30),20,active?C(S_COL_ON_ACCENT):C(S_COL_TEXT),CENTER);}
      const char *head=ok&&i==0?(wifi?L("WLAN verbunden","Wi-Fi connected"):L("Zigbee verbunden","Zigbee connected")):steps[i][0];
      const char *body=ok&&i==0?(wifi?L("Das Gerät ist im WLAN.","The device is on the Wi-Fi network."):L("Das Gerät ist im Zigbee-Netz.","The device is on the Zigbee network.")):steps[i][1];
      paint.fit({&f_label,&f_body,&f_small},fixed(head,buf),52,y+pick(17,14),174,active||ok?C(S_COL_TEXT):C(S_COL_MUTED),LEFT);
      paint.block({&f_small},0,fixed(body,buf),52,y+pick(35,32),174,C(S_COL_MUTED),2,LEFT,true);
    }
    setup_status();
  }
  void net_screen(){
    u8 buf[MAX_TEXT+1];
    paint.fit({&f_title2,&f_head,&f_label},fixed(L("Kein WLAN","No Wi-Fi"),buf),120,pick(40,32),224,C(S_COL_TEXT));
    paint.para(f_body,fixed(L("Verbinde dein Handy mit diesem WLAN:","Connect your phone to this Wi-Fi:"),buf),120,pick(84,72),220,C(S_COL_MUTED));
    paint.rect(8,pick(128,112),224,pick(176,166),12,C(S_COL_CARD));
    paint.fit({&f_small},fixed(L("Name","Name"),buf),120,pick(148,130),200,C(S_COL_MUTED));
    paint.fit({&f_label,&f_body,&f_small},fixed(net_name,buf),120,pick(171,152),208,C(S_COL_TEXT));
    if(pass_hidden()){
      paint.fit({&f_small},fixed(L("Passwort","Password"),buf),120,pick(204,182),200,C(S_COL_MUTED));
      paint.fit({&f_body,&f_small},fixed(L("Dein eigenes Passwort","Your own password"),buf),120,pick(227,204),208,C(S_COL_TEXT));
    }else{
      paint.fit({&f_small},fixed(rescue?L("Einmaliges Passwort (10 Minuten)","One-time password (10 minutes)"):L("Passwort","Password"),buf),120,pick(204,182),200,C(S_COL_MUTED));
      paint.fit({&f_label,&f_body},fixed(shown_pass(),buf),120,pick(227,204),208,C(S_COL_ACCENT));
    }
    paint.fit({&f_small},fixed(L("Im Browser öffnen","Open in your browser"),buf),120,pick(260,234),200,C(S_COL_MUTED));
    paint.fit({&f_label,&f_body},fixed("http://192.168.4.1",buf),120,pick(283,256),208,C(S_COL_ACCENT));
    paint.block({&f_small},0,txt(T_BOOT_SKIP),120,pick(334,304),220,C(S_COL_MUTED));
  }
  void pair_screen(){
    u8 buf[MAX_TEXT+1];
    paint.fit({&f_title2,&f_head,&f_label},fixed(L("Kopplung","Pairing"),buf),120,pick(40,34),224,C(S_COL_TEXT));
    if(pair_code>=0){
      paint.para(f_body,fixed(L("Gib diesen Code in Home Assistant ein:","Enter this code in Home Assistant:"),buf),120,pick(96,82),210,C(S_COL_MUTED));
      int top=pick(138,118);
      paint.rect(8,top,224,96,14,C(S_COL_CARD));
      int v=pair_code;
      for(int i=5;i>=0;--i,v/=10){
        u8 d='0'-31+v%10;
        int x=40+30*i+(i>2?10:0);
        paint.text(f_big,&d,1,x,top+44,28,C(S_COL_ACCENT),CENTER);
        paint.rect(x-10,top+70,20,3,1,blend(C(S_COL_CARD),C(S_COL_ACCENT),7));
      }
      paint.para(f_small,fixed(L("Der Code gilt nur für diesen Versuch.","This code is valid for this attempt only."),buf),120,pick(262,236),210,C(S_COL_MUTED));
    }else{
      badge(A_NONE,120,pick(124,112),C(S_COL_ACCENT),&i_big_lock);
      paint.fit({&f_label,&f_body},fixed(L("Bereit zum Koppeln","Ready to pair"),buf),120,pick(196,180),224,C(S_COL_TEXT));
      paint.para(f_body,fixed(L("Füge das Türpanel in Home Assistant hinzu.","Add Türpanel in Home Assistant."),buf),120,pick(232,212),210,C(S_COL_MUTED));
    }
    paint.fit({&f_body,&f_small},fixed(L("Abbrechen","Cancel"),buf),120,pick(322,284),220,C(S_COL_ACCENT));
  }
  void dots(){
    // Vor der ersten Ziffer erklärt ein Hinweis beide Wege der Anmeldung.
    if(view==View::ENTER&&twofa_slot&&!digits){paint.block({&f_body,&f_small},1,txt(T_TWOFA_SUB),120,73,228,C(S_COL_ACCENT));return;}
    if(view==View::ENTER&&menu_login&&!digits){paint.block({&f_body,&f_small},1,txt(T_LOGIN_SUB),120,73,228,C(S_COL_ACCENT));return;}
    if(prefixing()&&!digits&&opt(S_PREFIX_HINT)){prefix_hint();return;}
    if(view==View::PINREPEAT&&!digits&&!pending[4]){paint.block({&f_body,&f_small},1,txt(T_PINSHORT),120,73,228,C(S_COL_ERR));return;}
    if(view==View::PINREPEAT){
      // Beim Wiederholen steht die Länge fest.
      int count=pending[4]?6:4;
      for(int j=0;j<count;++j){
        int x=120-(count-1)*12+j*24;
        if(j<digits)paint.circle(x,74,6,C(S_COL_ACCENT));
        else{paint.circle(x,74,6,C(S_COL_MUTED));paint.circle(x,74,4,C(S_COL_BG));}
      }
      return;
    }
    // Gemischte PIN-Längen: ein Eingabefeld ohne feste Plätze. Jede Ziffer fügt einen Punkt hinzu.
    paint.rect(40,58,160,32,16,blend(C(S_COL_CARD),C(S_COL_MUTED),6));
    paint.rect(42,60,156,28,14,C(S_COL_BG));
    if(!digits)paint.rect(119,66,2,16,1,C(S_COL_MUTED));
    // Auch die Vorwahl bleibt verdeckt, sonst wäre die erste Ziffer jeder PIN zu sehen.
    int gap=digits>6?10:11;
    for(int j=0;j<digits;++j)paint.circle(120-(digits-1)*gap+j*gap*2,74,6,C(S_COL_ACCENT));
  }
  // Listet so viele Vorwahlen auf, wie in zwei Zeilen passen. Jeder Eintrag bleibt zusammen, die 0 steht am Ende.
  void prefix_hint(){
    u8 line[2][100]{},buf[MAX_TEXT+1];int n[2]{},l=0;
    const Font &f=f_small;
    for(int i=1;i<=PREFIXES;++i){
      int d=i%PREFIXES;if(!(opt(S_PREFIX0)>>d&1))continue;
      const u8 *s=prefix_name(d,buf);int len=code_len(s);
      auto add=[&](int r){int k=n[r];if(k){line[r][k++]=','-31;line[r][k++]=1;}line[r][k++]='0'-31+d;line[r][k++]=1;memcpy(line[r]+k,s,len);return k+len;};
      int k=add(l);
      if(n[l]&&(k>50||text_width(f,line[l],k)>228)){if(l)break;k=add(++l);}
      n[l]=k;
    }
    if(!l)paint.text(f,line[0],n[0],120,73,228,C(S_COL_ACCENT),CENTER);
    else for(int r=0;r<2;++r)paint.text(f,line[r],n[r],120,r?82:65,228,C(S_COL_ACCENT),CENTER);
  }
  // Jede Displaygröße merkt sich ihre eigene Kalibrierung.
  static constexpr const char *TOUCH_KEY=SMALL?"touch":"touch2";
  static constexpr int KEY_Y=pick(102,95),KEY_H=pick(64,56),KEY_GAP=pick(6,5),ROW_Y=pick(70,66),ROW_H=pick(72,64),ROW_GAP=pick(8,6),OFF_Y=pick(294,259),OFF_H=pick(56,52);
  bool pin_ready()const{return digits==4||digits==6||(prefixing()&&(digits==5||digits==7));}
  // Aufteilung der Startseite: 0 PIN, 1 Licht, 2 Klingel
  struct Box{int x,y,w,h;};
  Box home_box(int which)const{
    if(gridded()){int k=find_tile(grid::PIN+which);return k<0?Box{0,0,0,0}:tile_box(tile(k));}
    bool p=opt(S_SHOW_PIN),l=opt(S_SHOW_LIGHT)&&visible(),b=opt(S_SHOW_BELL);
    if(opt(S_LAYOUT)){
      bool tight=crowded();
      if(which==2){
        if(!b)return {0,0,0,0};
        if(SMALL)return !(p||l)?Box{60,tight?120:112,120,120}:tight?Box{66,110,108,108}:Box{60,90,120,120};
        return !(p||l)?Box{50,124,140,140}:tight?Box{56,112,128,128}:Box{50,96,140,140};
      }
      if(which==0?!p:!l)return {0,0,0,0};
      int y=b?(SMALL?234:tight?262:260):pick(130,120),hh=b?pick(56,48):pick(130,120);
      if(p&&l)return {which?124:10,y,106,hh};
      return {10,y,220,hh};
    }
    int top=pick(162,156),h=b?pick(100,80):pick(158,126);
    if(which==2)return b?Box{11,(p||l)?pick(270,242):pick(214,196),218,pick(50,40)}:Box{0,0,0,0};
    if(which==0?!p:!l)return {0,0,0,0};
    if(p&&l)return {which?124:11,top,105,h};
    return {11,top,218,h};
  }
  static bool in(Box b,int x,int y){return b.w&&x>=b.x&&x<b.x+b.w&&y>=b.y&&y<b.y+b.h;}
  bool on_bell(int x,int y)const{
    Box b=home_box(2);
    if(opt(S_LAYOUT)!=1)return in(b,x,y);
    int r=b.w/2+6,dx=x-b.x-b.w/2,dy=y-b.y-b.h/2;
    return b.w&&dx*dx+dy*dy<=r*r;
  }
  // Titel und Untertitel über dem Hintergrundbild. Lange Texte werden zweizeilig.
  void heading(const u8 *a,const u8 *b,u16 ca,u16 cb,bool big){
    int n=code_len(a);
    bool two=text_width(big?f_head:f_label,a,n)>214;
    if(!two){if(big)paint.fit({&f_title,&f_title2,&f_head},a,13,27,214,ca,LEFT);else paint.fit({&f_title2,&f_head,&f_label},a,13,27,214,ca,LEFT);}
    else paint.block({&f_label,&f_body,&f_small},0,a,13,22,214,ca,2,LEFT);
    if(b)paint.block({&f_small},0,b,15,two?53:54,214,cb,2,LEFT,true);
  }
  // ---- Uhrzeit und Wetter ----
  void sun(int x,int y,int r,u16 c){
    static const int8_t D[8][2]={{0,-10},{7,-7},{10,0},{7,7},{0,10},{-7,7},{-10,0},{-7,-7}};
    paint.circle(x,y,r,c);
    for(auto &d:D)paint.seg(x+d[0]*(r+2.5f)/10,y+d[1]*(r+2.5f)/10,x+d[0]*(r+4.5f)/10,y+d[1]*(r+4.5f)/10,2,c);
  }
  void cloud(int x,int y,u16 c){
    paint.circle(x-5,y+1,5,c);paint.circle(x+1,y-2,7,c);paint.circle(x+7,y+2,4,c);
    paint.rect(x-5,y,12,6,0,c);
  }
  void weather_icon(int x,int y,u16 bg,bool plain=false){
    u16 warm=C(S_COL_ACCENT),fg=C(S_COL_TEXT),cool=C(S_COL_MUTED);
    if(plain)warm=fg=cool=C(S_COL_ON_ACCENT);
    switch(weather){
      case 1:sun(x,y,5,warm);break;
      case 2:paint.circle(x,y,9,warm);paint.circle(x+5,y-4,8,bg);break;
      case 3:sun(x-4,y-4,4,warm);cloud(x+2,y+3,fg);break;
      case 4:cloud(x,y,fg);break;
      case 5:cloud(x,y-4,cool);for(int i=-1;i<=1;++i)paint.seg(x+i*6+1,y+5,x+i*6-1,y+10,2,fg);break;
      case 6:cloud(x,y-4,cool);for(int i=-1;i<=1;++i)paint.circle(x+i*6,y+(i?7:9),2,fg);break;
      case 7:cloud(x,y-4,cool);paint.seg(x+2,y+3,x-2,y+7,2.5f,warm);paint.seg(x-2,y+7,x+2,y+7,2.5f,warm);paint.seg(x+2,y+7,x-1,y+11,2.5f,warm);break;
      case 8:for(int i=0;i<4;++i)paint.seg(x-9+(i&1)*4,y-7+i*5,x+5+(i&1)*4,y-7+i*5,2.5f,i&1?cool:fg);break;
      case 9:
        paint.seg(x-10,y-4,x+4,y-4,2.5f,fg);paint.arc(x+4,y-7,3,2,0,180,fg);
        paint.seg(x-10,y+2,x+7,y+2,2.5f,cool);paint.arc(x+7,y+5,3,2,0,180,cool);
        paint.seg(x-8,y+8,x,y+8,2.5f,fg);break;
    }
  }
  // Zeichnet Uhrzeit und Wetter in eine Zeile. Liefert die Breite, mit draw=false nur gemessen.
  int info(int x,int y,u16 bg,bool draw=true){
    int w=0;u8 buf[MAX_TEXT+1];
    if(clock_on()){
      int m=clock_now()/60;if(draw)shown_min=m;
      char b[6]={char('0'+m/600),char('0'+m/60%10),':',char('0'+m%60/10),char('0'+m%10),0};
      int n=encode_utf8(b,buf);
      if(draw)paint.text(f_label,buf,n,x,y,80,C(S_COL_TEXT));
      w=text_width(f_label,buf,n);
    }
    if(weather){
      if(w)w+=14;
      if(draw)weather_icon(x+w+11,y,bg);
      w+=27;
      char b[10];int k=0,v=temp<0?-temp:temp;
      if(temp<0)b[k++]='-';
      if(v>=100)b[k++]='0'+v/100%10;
      if(v>=10)b[k++]='0'+v/10%10;
      b[k++]='0'+v%10;b[k]=0;strcat(b,"°");
      int n=encode_utf8(b,buf);
      if(draw)paint.text(f_label,buf,n,x+w,y,70,C(S_COL_TEXT));
      w+=text_width(f_label,buf,n);
    }
    return w;
  }
  void info_pill(int x,int y,bool center){
    int w=info(0,0,0,false);
    if(!w)return;
    if(center)x-=w/2;
    paint.rect(x-12,y-14,w+24,28,14,C(S_COL_CARD));
    info(x,y,C(S_COL_CARD));
  }

  // ---- Hinweis auf das Lesegerät unter dem Display ----
  bool pointer()const{return has_reader()&&opt(S_RFID_ON)&&configured();}
  // Ein einzelnes Leerzeichen blendet einen Text aus.
  const u8 *shown_txt(int id)const{const u8 *s=txt(id);return s[0]==1&&!s[1]?s+1:s;}
  const u8 *subtitle()const{return shown_txt(configured()?T_BRAND_SUB:T_FIRST_SUB);}
  // Untertitel und Uhrzeit brauchen zusammen mehr Platz über der runden Klingel.
  bool crowded()const{return (clock_on()||weather)&&subtitle()[0];}
  void chevrons(int x,int y){
    // Ein Licht läuft über die Pfeile nach unten zum Lesegerät.
    int f=opt(S_ANIMATE)&&!opt(S_NFC_ANIM)&&!dim?int((now-anim_at)%1800)/100:-1;
    for(int i=0;i<3;++i){
      int k=6+i*5;
      if(f>=0){
        int d=(f*2-i*5+36)%36;
        k=d<4?5+d*3:d<15?16-(d-4):5;
      }
      u16 c=blend(C(S_COL_BG),C(S_COL_ACCENT),k);
      int yy=y-9+i*7;
      paint.seg(x-7,yy,x,yy+5,3,c);paint.seg(x,yy+5,x+7,yy,3,c);
    }
  }
  void key_hint(){
    const u8 *b=shown_txt(T_NFC_HINT);
    const int y=H-18;
    int m=code_len(b);
    if(opt(S_NFC_ANIM)==2){if(m)paint.block({&f_body,&f_small},1,b,120,y,224,C(S_COL_MUTED));return;}
    if(!m){chevrons(120,y);return;}
    const Font &f=text_width(f_body,b,m)<=176?f_body:f_small;
    int w=text_width(f,b,m);if(w>176)w=176;
    paint.block({&f},0,b,120,y,176,C(S_COL_MUTED));
    chevrons(120-w/2-16,y);chevrons(120+w/2+16,y);
  }
  // ---- Zweite Ansicht: große runde Klingel ----
  void big_bell(int x,int y,u16 c,u16 bg,int rad=70){
    if(rad<58){
      paint.circle(x,y+19,6,c);
      paint.rect(x-9,y+11,18,9,0,bg);
      paint.circle(x,y-18,4,c);
      paint.circle(x,y-4,15,c);
      paint.taper(x,y-4,16,16,18,c);
      paint.taper(x,y+10,5,17,21,c);
      paint.rect(x-22,y+14,44,5,2,c);
      return;
    }
    if(rad<64){
      paint.circle(x,y+24,7,c);
      paint.rect(x-10,y+14,20,11,0,bg);
      paint.circle(x,y-22,4,c);
      paint.circle(x,y-5,18,c);
      paint.taper(x,y-5,20,18,22,c);
      paint.taper(x,y+12,6,21,26,c);
      paint.rect(x-27,y+17,54,6,3,c);
      return;
    }
    paint.circle(x,y+28,8,c);
    paint.rect(x-12,y+16,24,13,0,bg);
    paint.circle(x,y-26,5,c);
    paint.circle(x,y-6,21,c);
    paint.taper(x,y-6,23,21,26,c);
    paint.taper(x,y+14,7,25,30,c);
    paint.rect(x-32,y+20,64,7,3,c);
  }
  void round_home(bool sky){
    u16 title=sky?0xFFBC:C(S_COL_TEXT),sub=sky?0xF71A:C(S_COL_MUTED);
    const u8 *a=txt(T_BRAND),*b=subtitle();
    bool has=clock_on()||weather,tight=crowded();
    int n=code_len(a);
    bool two=text_width(f_head,a,n)>220;
    if(two)paint.block({&f_label,&f_body,&f_small},0,a,120,tight?19:22,220,title);
    else paint.fit({&f_title,&f_title2,&f_head},a,120,tight?22:has?pick(24,22):b[0]?pick(26,24):pick(40,36),220,title);
    if(tight){paint.fit({&f_small},b,120,50,220,sub);info_pill(120,pick(78,76),true);}
    else if(has)info_pill(120,pick(62,58),true);
    else paint.block({&f_small},0,b,120,pick(60,56),220,sub);
    Box r=home_box(2);
    if(r.w){
      int cx=120,cy=r.y+r.h/2,rad=r.w/2;
      paint.circle(cx,cy,rad+pick(8,7),blend(C(S_COL_BG),C(S_COL_ACCENT),4));
      paint.circle(cx,cy,rad,C(S_COL_ACCENT));
      const u8 *label=txt(T_BTN_BELL);
      if(rad<58){
        big_bell(cx,cy-12,C(S_COL_ON_ACCENT),C(S_COL_ACCENT),rad);
        paint.fit({&f_label,&f_body,&f_small},label,cx,cy+31,78,C(S_COL_ON_ACCENT));
      }else if(rad<64){
        big_bell(cx,cy-13,C(S_COL_ON_ACCENT),C(S_COL_ACCENT),rad);
        paint.fit({&f_label,&f_body,&f_small},label,cx,cy+36,88,C(S_COL_ON_ACCENT));
      }else if(rad<70){
        big_bell(cx,cy-14,C(S_COL_ON_ACCENT),C(S_COL_ACCENT));
        paint.fit({&f_label,&f_body,&f_small},label,cx,cy+39,88,C(S_COL_ON_ACCENT));
      }else{
        big_bell(cx,cy-15,C(S_COL_ON_ACCENT),C(S_COL_ACCENT));
        paint.fit({&f_head,&f_label,&f_body,&f_small},label,cx,cy+42,102,C(S_COL_ON_ACCENT));
      }
    }
    for(int i=0;i<2;++i){
      Box q=home_box(i);if(!q.w)continue;
      const u8 *label=txt(i?T_BTN_LIGHT:T_BTN_PIN);
      int m=code_len(label);
      paint.rect(q.x,q.y,q.w,q.h,16,C(S_COL_CARD));
      if(q.h>60){
        paint.icon(i?i_bulb_xl:i_grid_xl,q.x+q.w/2,q.y+pick(48,44),C(S_COL_ACCENT));
        paint.block({&f_head,&f_label,&f_small},2,label,q.x+q.w/2,q.y+pick(102,94),q.w-10,C(S_COL_TEXT));
        continue;
      }
      int room=q.w-50;
      const Font &f=text_width(f_label,label,m)<=room?f_label:f_small;
      int w=text_width(f,label,m);if(w>room)w=room;
      int left=q.x+(q.w-(w+36))/2;
      paint.icon(i?i_bulb:i_grid,left+14,q.y+q.h/2,C(S_COL_ACCENT));
      paint.block({&f_label,&f_small},1,label,left+36,q.y+q.h/2,room,C(S_COL_TEXT),2,LEFT);
    }
    if(pointer())key_hint();
  }
  // ---- Dritte Ansicht: eigenes Raster ----
  int rows()const{return !SMALL&&opt(S_GRID5)?5:4;}
  int slot_of(int c)const{for(int k=0;k<TILES;++k)if(tile(k)==c)return k;return -1;}
  bool tile_mini(int c)const{int k=slot_of(c);return k>=0&&(opt(S_MINI0)>>k&1);}
  // Eine Zeile wird flach, wenn jede Kachel darin winzig ist. Leere Zeilen behalten die normale Höhe.
  bool row_mini(int y)const{
    bool any=false;
    for(int k=0;k<TILES;++k){
      int c=tile(k);if(!c||y<tile_y(c)||y>=tile_y(c)+tile_h(c))continue;
      any=true;if(!tile_mini(c))return false;
    }
    return any;
  }
  int row_h(int y)const{
    if(row_mini(y))return grid::MINI;
    int n=rows(),mini=0;
    for(int i=0;i<n;++i)mini+=row_mini(i);
    int normal=n-mini;
    return normal?(H-38-grid::TOP-(n-1)*grid::GAP-mini*grid::MINI)/normal:grid::MINI;
  }
  int row_top(int y)const{int t=grid::TOP;for(int i=0;i<y;++i)t+=row_h(i)+grid::GAP;return t;}
  static int tile_what(int c){return c&31;}
  static int tile_x(int c){return c>>5&1;}
  static int tile_y(int c){return c>>6&7;}
  static int tile_w(int c){return 1+(c>>9&1);}
  static int tile_h(int c){return 1+(c>>10&1);}
  static int tile_chan(int c){int i=tile_what(c)-grid::CHAN;return i>=0&&i<CHANNELS?i:-1;}
  static int tile_sensor(int c){int i=tile_what(c)-grid::SENSOR;return i>=0&&i<SENSORS?i:-1;}
  // Inhalt der k-ten Kachel oder 0. Ohne eigene Kacheln gilt eine einfache Aufteilung.
  int tile(int k)const{
    bool any=false;
    for(int i=0;i<TILES&&!any;++i)any=tile_what(opt(S_TILE0+i));
    if(!any){
      static const int D[4]={grid::code(grid::TITLE,0,0,2,1),grid::code(grid::PIN,0,1,1,2,true),grid::code(grid::MENU,1,1,1,2),grid::code(grid::BELL,0,3,2,1)};
      return k==2&&!visible()?0:k<4?D[k]:0;
    }
    int c=opt(S_TILE0+k),w=tile_what(c);
    if(!((w>=grid::PIN&&w<=grid::WEATHER)||grid::info_parts(w)||tile_chan(c)>=0||tile_sensor(c)>=0))return 0;
    if(tile_x(c)+tile_w(c)>2||tile_y(c)+tile_h(c)>rows())return 0;
    if(w==grid::MENU&&!visible())return 0;
    return c;
  }
  int find_tile(int what)const{for(int k=0;k<TILES;++k)if(tile_what(tile(k))==what)return k;return -1;}
  Box tile_box(int c)const{
    int y=tile_y(c),top=row_top(y),h=0;
    for(int j=0;j<tile_h(c);++j)h+=row_h(y+j)+(j?grid::GAP:0);
    if(tile_mini(c)){top+=(h-grid::MINI)/2;h=grid::MINI;}
    return {grid::LEFT+tile_x(c)*(grid::CELL+grid::GAP),top,
            tile_w(c)*(grid::CELL+grid::GAP)-grid::GAP,h};
  }
  void redraw_tile(int what){
    int k=find_tile(what);
    if(k<0)return;
    Box b=tile_box(tile(k));
    if(paint.busy()||(opt(S_SHOW_SKY)&&b.y<units(s_sky.h)+8))render();else redraw(b.y,b.y+b.h,b.x,b.x+b.w);
  }
  void padlock(int x,int y,u16 c,u16 bg){
    paint.rect(x-3,y-7,6,9,3,c);paint.rect(x-1,y-5,2,6,1,bg);paint.rect(x-5,y-1,10,8,2,c);
  }
  const u8 *clock_text(u8 *buf){
    if(!has_clock)return fixed("–",buf);
    int m=clock_now()/60;shown_min=m;
    char b[6]={char('0'+m/600),char('0'+m/60%10),':',char('0'+m%60/10),char('0'+m%10),0};
    return fixed(b,buf);
  }
  // Wochentag und Datum, kurz "Do 1.1." oder lang "Donnerstag, 1. Januar" bzw. "Thursday, January 1".
  const u8 *date_text(u8 *buf,bool lng){
    static const char *const WD[2][7]={{"Mo","Di","Mi","Do","Fr","Sa","So"},{"Mon","Tue","Wed","Thu","Fri","Sat","Sun"}};
    static const char *const WL[2][7]={{"Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag"},
                                       {"Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"}};
    static const char *const MO[2][12]={{"Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"},
                                        {"January","February","March","April","May","June","July","August","September","October","November","December"}};
    int d=today();
    if(d<0)return fixed("–",buf);
    shown_day=d;
    // Kalenderdatum aus den Tagen seit 2020-01-01. 2020-01-01 war ein Mittwoch.
    int z=d+719468+18262,era=z/146097,doe=z-era*146097;
    int yoe=(doe-doe/1460+doe/36524-doe/146096)/365,doy=doe-(365*yoe+yoe/4-yoe/100),mp=(5*doy+2)/153;
    int dd=doy-(153*mp+2)/5+1,mm=mp<10?mp+3:mp-9,wd=(d+2)%7,e=english()?1:0;
    char b[40];
    if(!lng)snprintf(b,sizeof b,e?"%s %d/%d":"%s %d.%d.",WD[e][wd],e?mm:dd,e?dd:mm);
    else if(e)snprintf(b,sizeof b,"%s, %s %d",WL[e][wd],MO[e][mm-1],dd);
    else snprintf(b,sizeof b,"%s, %d. %s",WL[e][wd],dd,MO[e][mm-1]);
    return fixed(b,buf);
  }
  const u8 *temp_text(u8 *buf){
    if(!weather)return fixed("–",buf);
    char b[10];int k=0,v=temp<0?-temp:temp;
    if(temp<0)b[k++]='-';
    if(v>=100)b[k++]='0'+v/100%10;
    if(v>=10)b[k++]='0'+v/10%10;
    b[k++]='0'+v%10;b[k]=0;strcat(b,"°");
    return fixed(b,buf);
  }
  void draw_tile(int c,bool sky,bool round=false){
    Box b=tile_box(c);int what=tile_what(c),ch=tile_chan(c),se=tile_sensor(c);
    bool wide=tile_w(c)>1,tall=tile_h(c)>1,accent=c>>11&1;
    int cx=b.x+b.w/2,cy=b.y+b.h/2,disk=b.w<b.h?b.w:b.h;u8 buf[MAX_TEXT+1],buf2[MAX_TEXT+1],buf3[MAX_TEXT+1];
    if(tile_mini(c)&&(what==grid::CLOCK||what==grid::WEATHER||grid::info_parts(what))){
      bool accent=c>>11&1;
      u16 bg=accent?C(S_COL_ACCENT):C(S_COL_CARD),fg=accent?C(S_COL_ON_ACCENT):C(S_COL_TEXT),sub=accent?fg:C(S_COL_MUTED);
      paint.rect(b.x,b.y,b.w,b.h,b.h/2,bg);
      int parts=what==grid::CLOCK?1:what==grid::WEATHER?4:grid::info_parts(what);
      bool tc=parts&1,dc=parts&2,wc=parts&4,wicon=wc&&weather;
      const u8 *tm=tc?clock_text(buf3):nullptr,*dt=dc?date_text(buf2,false):nullptr,*tp=wc?temp_text(buf):nullptr;
      int room=b.w-14,gap=10,used=0,n=0;
      auto add=[&](const u8 *s,int extra){if(!s)return;used+=text_width(f_label,s,code_len(s))+extra;n++;};
      if(wc){add(tp,wicon?26:0);}
      if(tc)add(tm,0);
      if(dc)add(dt,0);
      if(n>1)used+=gap*(n-1);
      if(used>room&&dc&&n>1){dc=false;dt=nullptr;used=0;n=0;if(wc)add(tp,wicon?26:0);if(tc)add(tm,0);if(n>1)used+=gap*(n-1);}
      int x=cx-used/2;
      auto put=[&](const u8 *s,u16 col){int w=text_width(f_label,s,code_len(s));paint.text(f_label,s,code_len(s),x,cy,w+2,col,LEFT);x+=w+gap;};
      if(wc){
        if(wicon){weather_icon(x+11,cy,bg,accent);x+=26;}
        put(tp,wicon?fg:sub);
      }
      if(tc)put(tm,fg);
      if(dc)put(dt,sub);
      return;
    }
    if(what==grid::TITLE){
      if(round){
        if(!wide&&!tall)paint.circle(cx,cy,disk/2,C(S_COL_CARD));
        else paint.rect(b.x,b.y,b.w,b.h,disk/2,C(S_COL_CARD));
        sky=false;
      }
      bool over=sky&&cy<units(s_sky.h)-30;
      u16 tc=over?0xFFBC:C(S_COL_TEXT),sc=over?0xF71A:C(S_COL_MUTED);
      const u8 *a=txt(T_BRAND),*s=subtitle();int room=round&&!wide&&!tall?disk-14:b.w-6;
      if(tall){
        int n=wide?paint.block({&f_title,&f_title2,&f_head,&f_label},1,a,cx,cy-12,room,tc,3):paint.block({&f_head,&f_label,&f_small},0,a,cx,cy-18,room,tc,3);
        paint.block({&f_body,&f_small},0,s,cx,cy+(n>1?34:22),room,sc,3);
      }else if(wide&&over&&!tile_y(c)){
        // Oben links wie in der klassischen Ansicht, damit der Mond frei bleibt.
        int y=s[0]?cy-12:cy-8;
        paint.block({&f_title2,&f_head,&f_label,&f_small},2,a,b.x+3,y,room,tc,s[0]?1:2,LEFT);
        paint.fit({&f_body,&f_small},s,b.x+5,cy+14,room,sc,LEFT);
      }else if(wide){
        int y=s[0]?cy-9:cy;
        paint.block({&f_title2,&f_head,&f_label,&f_small},2,a,cx,y,room,tc,s[0]?1:2);
        paint.fit({&f_body,&f_small},s,cx,cy+17,room,sc);
      }else{
        int y=s[0]?cy-8:cy;
        paint.block({&f_head,&f_label,&f_body,&f_small},2,a,cx,y,room,tc,s[0]?1:2);
        paint.fit({&f_small},s,cx,cy+14,room,sc);
      }
      return;
    }
    bool trig=ch>=0&&is_trigger(ch),on=ch>=0&&(trig?triggered==ch:bool(lights>>ch&1));
    bool lock=ch>=0&&(guarded()>>ch&1);
    u16 bg=accent?C(S_COL_ACCENT):on?blend(C(S_COL_CARD),C(S_COL_ACCENT),4):C(S_COL_CARD);
    u16 fg=accent?C(S_COL_ON_ACCENT):C(S_COL_TEXT),sub=accent?fg:C(S_COL_MUTED);
    u16 ic=accent?fg:(ch>=0&&!on&&!trig)?C(S_COL_MUTED):C(S_COL_ACCENT);
    if(round){
      if(!wide&&!tall)paint.circle(cx,cy,disk/2,bg);
      else paint.rect(b.x,b.y,b.w,b.h,disk/2,bg);
    }else paint.rect(b.x,b.y,b.w,b.h,14,bg);
    if(what==grid::CLOCK){
      const u8 *s=clock_text(buf);
      int room=round&&!wide&&!tall?disk-16:b.w-(wide?12:10);
      if(wide)paint.fit({&f_title,&f_title2},s,cx,cy,room,fg);else paint.fit({&f_title2,&f_head},s,cx,cy,room,fg);
      return;
    }
    if(int parts=grid::info_parts(what)){
      bool tc=parts&1,dc=parts&2,wc=parts&4,wicon=wc&&weather;
      const u8 *tm=tc?clock_text(buf3):nullptr,*dt=dc?date_text(buf2,wide&&(tall||!wc)):nullptr,*tp=wc?temp_text(buf):nullptr;
      int room=round&&!wide&&!tall?disk-16:b.w-12;
      if(tall){
        // Untereinander: Wetter mit Symbol, Uhrzeit groß, Datum darunter.
        int n=tc+dc+wc,step=n>2?b.h/4:b.h/3,y=cy-(n-1)*step/2;
        if(wc){
          if(wicon&&n<3){weather_icon(cx,y-14,bg,accent);paint.fit({&f_head,&f_label},tp,cx,y+12,room,fg);y+=step+8;}
          else{
            if(wicon){int w=text_width(f_head,tp,code_len(tp)),left=cx-(w+30)/2;weather_icon(left+11,y,bg,accent);paint.fit({&f_head,&f_label},tp,left+30,y,w+4,fg,LEFT);}
            else paint.fit({&f_head,&f_label},tp,cx,y,room,sub);
            y+=step;
          }
        }
        if(tc){paint.fit({&f_title,&f_title2,&f_head},tm,cx,y,room,fg);y+=step;}
        if(dc)paint.fit({&f_label,&f_body,&f_small},dt,cx,y,room,sub);
        return;
      }
      if(wide){
        int left=b.x+12,rest=room;
        if(wc){
          if(wicon){weather_icon(b.x+26,cy,bg,accent);left=b.x+46;}
          paint.fit({&f_title2,&f_head},tp,left,cy,70,wicon?fg:sub,LEFT);
          left+=text_width(f_title2,tp,code_len(tp))+12;rest=b.x+b.w-12-left;
        }
        if(tc&&dc){paint.fit({&f_title2,&f_head},tm,b.x+b.w-12,cy-11,rest,fg,RIGHT);paint.fit({&f_body,&f_small},dt,b.x+b.w-12,cy+13,rest,sub,RIGHT);}
        else if(tc)paint.fit({&f_title,&f_title2,&f_head},tm,b.x+b.w-12,cy,rest,fg,RIGHT);
        else if(dc)paint.fit({&f_head,&f_label,&f_body},dt,wc?b.x+b.w-12:cx,cy,rest,wc?fg:sub,wc?RIGHT:CENTER);
        return;
      }
      // Ein Feld: alles untereinander, das Datum kurz.
      int n=tc+dc+wc,step=n>2?(b.h<62?15:17):20,y=cy-(n-1)*step/2;
      if(wc){
        if(wicon&&n==1){weather_icon(cx,cy-14,bg,accent);paint.fit({&f_head,&f_label},tp,cx,cy+12,room,fg);}
        else{
          if(wicon){int w=text_width(f_label,tp,code_len(tp)),l=cx-(w+26)/2;weather_icon(l+9,y,bg,accent);paint.fit({&f_label,&f_body},tp,l+26,y,w+4,fg,LEFT);}
          else paint.fit({&f_label,&f_body},tp,cx,y,room,sub);
          y+=step;
        }
      }
      if(tc){paint.fit({&f_title2,&f_head,&f_label},tm,cx,y,room,fg);y+=step;}
      if(dc)paint.fit({&f_body,&f_small},date_text(buf2,false),cx,y,room,sub);
      return;
    }
    if(what==grid::WEATHER){
      const u8 *s=temp_text(buf);
      const Font &f=tall||wide?f_title2:f_head;
      int room=round&&!wide&&!tall?disk-14:b.w-10;
      if(!weather){paint.fit({&f},s,cx,cy,room,sub);return;}
      if(tall){weather_icon(cx,cy-20,bg,accent);paint.fit({&f},s,cx,cy+16,room,fg);return;}
      int w=text_width(f,s,code_len(s)),left=cx-(w+32)/2;
      weather_icon(left+12,cy,bg,accent);paint.fit({&f},s,left+32,cy,w+4,fg,LEFT);
      return;
    }
    if(se>=0){
      const u8 *v=values[se][0]?values[se]:fixed("–",buf),*name=cfg.text[T_SENSOR1+se];
      u16 vc=values[se][0]?fg:sub;
      if(tall){
        if(wide)paint.block({&f_title,&f_title2,&f_head,&f_label,&f_small},2,v,cx,cy-12,b.w-14,vc,2);
        else paint.block({&f_title2,&f_head,&f_label,&f_small},1,v,cx,cy-12,b.w-14,vc,2);
        paint.block({&f_body,&f_small},1,name,cx,cy+28,b.w-14,sub,2);
      }else if(wide){
        int w=text_width(f_head,v,code_len(v));if(w>120)w=120;
        paint.block({&f_body,&f_small},1,name,b.x+14,cy,b.w-40-w,sub,2,LEFT);
        paint.fit({&f_head,&f_label,&f_small},v,b.x+b.w-14,cy,w+2,vc,RIGHT);
      }else{
        int room=round?disk-16:b.w-12;
        paint.fit({&f_head,&f_label,&f_body,&f_small},v,cx,cy-8,room,vc);
        paint.fit({&f_small},name,cx,cy+14,room,sub);
      }
      return;
    }
    const Mask &m=ch>=0?*CHANNEL_ICONS[opt(CHAN_SET[ch])]:what==grid::PIN?i_grid:what==grid::MENU?i_bulb:i_bell;
    const u8 *name=ch>=0?chan_name(ch,buf):txt(what==grid::PIN?T_BTN_PIN:what==grid::MENU?T_BTN_LIGHT:T_BTN_BELL);
    const u8 *state=ch<0||(trig&&!on)?nullptr:trig?txt(T_TRIGGERED):fixed(on?L("An","On"):L("Aus","Off"),buf2);
    u16 stc=accent?fg:trig?C(S_COL_OK):on?C(S_COL_ACCENT):sub;
    int top=b.y+(b.h<62?19:22),low=b.y+b.h-(b.h<62?14:17);
    if(lock){if(tall)padlock(b.x+b.w-14,b.y+15,sub,bg);else if(wide)padlock(b.x+b.w-16,cy,sub,bg);else padlock(round?cx:b.x+b.w-14,round?cy-disk/2+14:top,sub,bg);}
    if(round&&!wide&&!tall){
      // Im Kreis stehen Symbol und Name untereinander.
      paint.icon(m,cx,cy-(state?(disk<64?10:12):8),ic);
      paint.fit({&f_label,&f_body,&f_small},name,cx,cy+(state?(disk<64?6:8):14),disk-18,fg);
      if(state)paint.fit({&f_small},state,cx,cy+(disk<64?20:24),disk-20,stc);
      return;
    }
    if(tall){
      const Mask &big=what==grid::PIN?i_grid_xl:what==grid::MENU?i_bulb_xl:what==grid::BELL?i_big_bell:m;
      int y=cy-(state?22:16);
      if(&big==&m)paint.circle(cx,y,22,accent?blend(bg,fg,3):blend(bg,ic,3));
      paint.icon(big,cx,y,ic);
      int ty=cy+(&big==&m?(state?20:28):30);
      if(state){
        paint.fit({&f_label,&f_body,&f_small},name,cx,ty,b.w-12,fg);
        paint.fit({&f_small},state,cx,ty+19,b.w-12,stc);
      }else paint.block({&f_head,&f_label,&f_body,&f_small},2,name,cx,ty,b.w-12,fg,2);
      return;
    }
    if(wide){
      int room=b.w-62-(ch>=0&&!trig?62:lock?24:trig?34:12);
      if(ch<0){
        int n=code_len(name);const Font &f=text_width(f_head,name,n)<=150?f_head:f_label;
        int w=text_width(f,name,n);
        if(w<=150){int left=cx-(w+40)/2;paint.icon(m,left+14,cy,ic);paint.text(f,name,n,left+40,cy,152,fg);return;}
      }
      paint.icon(m,b.x+28,cy,ic);
      if(state){
        paint.fit({&f_label,&f_body,&f_small},name,b.x+52,cy-9,room,fg,LEFT);
        paint.fit({&f_small},state,b.x+52,cy+11,room,stc,LEFT);
      }else paint.block({&f_label,&f_body,&f_small},1,name,b.x+52,cy,room,fg,2,LEFT);
      if(ch>=0&&!trig){
        int x=b.x+b.w-(lock?72:54);
        paint.rect(x,cy-11,40,22,11,on?(accent?fg:C(S_COL_ACCENT)):blend(bg,sub,5));
        paint.circle(on?x+29:x+11,cy,8,on?bg:fg);
      }else if(trig)paint.icon(i_right,b.x+b.w-(lock?38:24),cy,sub);
      return;
    }
    // Halbe Breite: Symbol und Zustand oben, Name darunter.
    if(ch<0){
      int n=code_len(name),room=b.w-44;
      if(text_width(f_small,name,n)<=room){
        const Font &f=text_width(f_label,name,n)<=room?f_label:f_small;
        int w=text_width(f,name,n),left=cx-(w+32)/2;
        paint.icon(m,left+13,cy,ic);
        paint.text(f,name,n,left+32,cy,room,fg);
        return;
      }
    }
    paint.icon(m,b.x+22,top,ic);
    if(state)paint.fit({&f_small},state,b.x+b.w-(lock?25:10),top,b.w-(lock?62:48),stc,RIGHT);
    paint.fit({&f_label,&f_body,&f_small},name,b.x+10,low,b.w-18,fg,LEFT);
  }
  void grid_home(bool sky){
    for(int k=0;k<TILES;++k)if(int c=tile(k))draw_tile(c,sky,opt(S_ROUND0)>>k&1);
    if(pointer())key_hint();
  }
  void home(){
    bool sky=opt(S_SHOW_SKY);
    if(sky)paint.sprite();
    u16 title=sky?0xFFBC:C(S_COL_TEXT);
    if(view==View::GOOD){
      const u8 *g=cfg.text[GREET_TEXT[greet_slot-1]][0]?cfg.text[GREET_TEXT[greet_slot-1]]:txt(T_WELCOME);
      u8 buf[MAX_TEXT+1];
      heading(g,granted>=0&&granted<PREFIXES?prefix_name(granted,buf):txt(T_WELCOME_SUB),title,sky?0x7F38:C(S_COL_OK),false);
      draw_badge();
      paint.block({&f_big,&f_head,&f_label,&f_body,&f_small},2,cfg.text[USER_TEXT[greet_slot-1]],120,pick(320,292),224,C(S_COL_ACCENT));
      return;
    }
    if(over_home()){
      int id=shown_msg();
      heading(txt(id),txt(id+1),title,sky?0xF71A:C(S_COL_MUTED),false);
      draw_badge();draw_countdown();
      return;
    }
    if(gridded()){grid_home(sky);return;}
    if(opt(S_LAYOUT)){round_home(sky);return;}
    heading(txt(T_BRAND),subtitle(),title,sky?0xF71A:C(S_COL_MUTED),true);
    info_pill(23,pick(138,134),false);
    for(int i=0;i<2;++i){
      Box b=home_box(i);if(!b.w)continue;
      u16 fg=i?C(S_COL_TEXT):C(S_COL_ON_ACCENT),ic=i?C(S_COL_ACCENT):fg;
      const u8 *label=txt(i?T_BTN_LIGHT:T_BTN_PIN);
      paint.rect(b.x,b.y,b.w,b.h,b.w>150?pick(20,16):16,i?C(S_COL_CARD):C(S_COL_ACCENT));
      if(b.w>150&&b.h<120){
        // Breite Taste: Symbol und Text nebeneinander.
        int n=code_len(label);const Font &f=text_width(f_big,label,n)<=130?f_big:f_label;
        int w=text_width(f,label,n);if(w>130)w=130;
        int left=b.x+(b.w-(w+70))/2;
        paint.icon(i?i_bulb_xl:i_grid_xl,left+28,b.y+b.h/2,ic);
        if(&f==&f_big)paint.text(f,label,n,left+70,b.y+b.h/2,130,fg);
        else paint.block({&f_label,&f_body,&f_small},0,label,left+70,b.y+b.h/2,130,fg,3,LEFT);
      }else if(b.w>150){
        paint.icon(i?i_bulb_xl:i_grid_xl,b.x+b.w/2,b.y+b.h/2-22,ic);
        paint.block({&f_big,&f_head,&f_label,&f_body,&f_small},1,label,b.x+b.w/2,b.y+b.h/2+38,b.w-16,fg);
      }else{
        bool two=text_width(f_small,label,code_len(label))>b.w-10,low=b.h<90;
        paint.icon(i?i_bulb:i_grid,b.x+b.w/2,b.y+b.h/2-(two?(low?22:24):low?14:16),ic);
        paint.block({&f_head,&f_label,&f_small},2,label,b.x+b.w/2,b.y+b.h/2+(two?(low?14:16):low?18:20),b.w-10,fg,two?3:1);
      }
    }
    Box b=home_box(2);
    if(b.w){
      paint.rect(b.x,b.y,b.w,b.h,15,C(S_COL_CARD));
      paint.icon(i_bell,38,b.y+b.h/2,C(S_COL_ACCENT));
      paint.block({&f_label,&f_body,&f_small},1,txt(T_BTN_BELL),62,b.y+b.h/2,130,C(S_COL_TEXT),2,LEFT);
      paint.icon(i_right,205,b.y+b.h/2,C(S_COL_MUTED));
    }
    if(pointer())key_hint();
  }
  void render(){
    bool turned=opt(S_ROTATE_180);
    if(paint.flip!=turned){paint.flip=turned;paint.known=false;}
    paint.bg=C(S_COL_BG);paint.dim=dim?opt(S_DIM_LEVEL)+1:0;paint.reset();
    u8 buf[MAX_TEXT+1];
    switch(view){
      case View::HOME:case View::GOOD:home();break;
      case View::ENTER:case View::PINSET:case View::PINREPEAT:
        header(view==View::ENTER?(twofa_slot?T_TWOFA:menu_login?T_LOGIN_HINT:T_H_ENTER):view==View::PINSET?T_H_PINSET:T_H_PINREPEAT);
        dots();
        for(int i=0;i<12;++i){
          int x=10+i%3*75,y=KEY_Y+i/3*KEY_H;
          paint.rect(x,y,70,KEY_H-KEY_GAP,13,i==11?C(S_COL_ACCENT):C(S_COL_CARD));
          int m=y+(KEY_H-KEY_GAP)/2;
          if(i==9)paint.icon(i_delete,x+35,m,C(S_COL_TEXT));
          else if(i==11)paint.icon(i_ok,x+35,m,C(S_COL_ON_ACCENT));
          else{u8 d='0'-31+keys[i>9?9:i];paint.text(f_big,&d,1,x+35,m,60,C(S_COL_TEXT),CENTER);}
        }
        break;
      case View::CHOOSE:{
        header(T_CHOOSE);
        if(page>=pages())page=0;
        for(int row=0;row<per_page();++row){
          int c=nth(choices,page*per_page()+row);if(c<0)break;
          int y=ROW_Y+ROW_H*row,m=y+(ROW_H-ROW_GAP)/2;
          paint.rect(10,y,220,ROW_H-ROW_GAP,14,C(S_COL_CARD));
          paint.block({&f_label,&f_body,&f_small},1,choice_name(c,buf),26,m,160,C(S_COL_TEXT),2,LEFT);
          paint.icon(i_right,208,m,C(S_COL_ACCENT));
        }
        if(pages()>1)pager(10,220);
        break;
      }
      case View::LIGHT:{
        header(T_LIGHTS);
        int row=0;
        if(page>=pages())page=0;
        for(;row<3;row++){
          int i=nth(shown(),page*3+row);if(i<0)break;
          int y=ROW_Y+ROW_H*row;
          bool trig=is_trigger(i),on=trig?triggered==i:((lights>>i)&1);
          paint.rect(10,y,220,ROW_H-ROW_GAP,14,on?blend(C(S_COL_CARD),C(S_COL_ACCENT),3):C(S_COL_CARD));
          y+=(ROW_H-ROW_GAP-58)/2;
          paint.icon(*CHANNEL_ICONS[opt(CHAN_SET[i])],33,y+29,(on||trig)?C(S_COL_ACCENT):C(S_COL_MUTED));
          const u8 *name=chan_name(i,buf);
          if(trig){
            if(on)paint.fit({&f_label,&f_body,&f_small},name,54,y+20,140,C(S_COL_TEXT),LEFT);
            else paint.block({&f_label,&f_body,&f_small},1,name,54,y+29,140,C(S_COL_TEXT),2,LEFT);
            if(on)paint.fit({&f_small},txt(T_TRIGGERED),54,y+40,140,C(S_COL_OK),LEFT);
            paint.icon(i_right,208,y+29,C(S_COL_MUTED));
          }else{
            paint.block({&f_label,&f_body,&f_small},1,name,54,y+29,112,C(S_COL_TEXT),3,LEFT);
            paint.rect(172,y+16,46,26,13,on?C(S_COL_ACCENT):blend(C(S_COL_CARD),C(S_COL_MUTED),5));
            paint.circle(on?205:185,y+29,10,on?C(S_COL_ON_ACCENT):C(S_COL_TEXT));
          }
        }
        if(!row)paint.para(f_body,txt(T_NOLIGHTS),120,pick(160,140),220,C(S_COL_TEXT));
        if(pages()>1){
          bool off=opt(S_SHOW_ALLOFF)&&switchable();
          if(off){
            paint.rect(10,OFF_Y,124,OFF_H,14,C(S_COL_CARD));
            paint.icon(i_power,32,OFF_Y+OFF_H/2,C(S_COL_ACCENT));
            paint.block({&f_body,&f_small},0,txt(T_ALLOFF),52,OFF_Y+OFF_H/2,76,C(S_COL_TEXT),2,LEFT);
          }
          pager(off?142:10,off?88:220);
        }else if(opt(S_SHOW_ALLOFF)&&switchable()){
          paint.rect(10,OFF_Y,220,OFF_H,14,C(S_COL_CARD));
          paint.icon(i_power,36,OFF_Y+OFF_H/2,C(S_COL_ACCENT));
          paint.block({&f_label,&f_body,&f_small},1,txt(T_ALLOFF),59,OFF_Y+OFF_H/2,162,C(S_COL_TEXT),2,LEFT);
        }
        break;
      }
      case View::LEARN:
        header(T_H_ENROLL);message();
        paint.block({&f_body,&f_small},1,user_name(enroll_slot,buf),120,pick(322,298),224,C(S_COL_ACCENT));
        break;
      case View::UPDATE:update_screen();break;
      case View::PAIR:pair_screen();break;
      case View::BOOT:{
        if(first_run){setup_screen();break;}
        if(net_help()&&!linked){net_screen();break;}
        draw_badge();
        if(linked){paint.block({&f_title2,&f_head,&f_label,&f_small},2,txt(T_BOOT_OK),120,pick(200,180),224,C(S_COL_OK));break;}
        int lines=paint.block({&f_title2,&f_head,&f_label,&f_small},2,txt(T_BOOT),120,pick(200,180),224,C(S_COL_TEXT));
        const u8 *d=txt(T_BOOT_D);
        paint.para(Painter::count_lines(f_body,d,code_len(d),224,3)||!d[0]?f_body:f_small,d,120,lines>1?pick(234,214):pick(232,212),224,C(S_COL_MUTED));
        paint.block({&f_small},0,txt(T_BOOT_SKIP),120,pick(334,296),220,C(S_COL_MUTED));
        break;}
      case View::IDENT:
        header(T_H_ENROLL);message();
        if(seen_slot>0)paint.block({&f_label,&f_body,&f_small},2,user_name(seen_slot,buf),120,pick(322,298),224,C(S_COL_ACCENT));
        break;
      case View::NOTICE:
        if(over_home()){home();break;}
        message(notice_n);
        if(approving())paint.fit({&f_body,&f_small},fixed(L("Abbrechen","Cancel"),buf),120,pick(322,284),220,C(S_COL_ACCENT));
        else if(!ringing()&&!after_ring())paint.block({&f_body,&f_small},0,txt(T_NEXT),120,pick(322,284),220,C(S_COL_ACCENT));
        break;
      case View::WAIT:home();break;
      case View::FATAL:message();break;
      case View::CAL:
        paint.block({&f_head,&f_label,&f_body,&f_small},1,txt(T_CALIBRATE),120,pick(146,126),224,C(S_COL_TEXT));
        paint.para(f_body,txt(T_CALIBRATE_D),120,pick(184,164),200,C(S_COL_MUTED));
        paint.icon(i_touch,(point==1||point==2)?216:24,point>=2?H-24:24,C(S_COL_ACCENT));
        break;
    }
  }
  // Taste zum Weiterblättern mit der aktuellen Seite.
  void pager(int x,int w){
    char b[6]={char('1'+page),'/',char('0'+pages()),0};u8 buf[MAX_TEXT+1];
    paint.rect(x,OFF_Y,w,OFF_H,14,C(S_COL_CARD));
    paint.fit({&f_label},fixed(b,buf),x+w/2-10,OFF_Y+OFF_H/2,w-40,C(S_COL_TEXT));
    paint.icon(i_right,x+w-20,OFF_Y+OFF_H/2,C(S_COL_ACCENT));
  }
  u8 keys[10]={1,2,3,4,5,6,7,8,9,0};
  void arrange(View v){
    for(int i=0;i<10;++i)keys[i]=(i+1)%10;
    if(v!=View::ENTER||!opt(S_SCRAMBLE))return;
    for(int i=9;i>0;--i){int j=(random32()>>8)%(i+1);u8 k=keys[i];keys[i]=keys[j];keys[j]=k;}
  }
  void change(View v,u32 time=0) {
    if(keypad(v))arrange(v);
    if(v!=View::ENTER&&v!=View::WAIT)twofa_slot=twofa_tag=0;
    if(v!=View::PINREPEAT)clear_mem(pending,6);
    clear_mem(entered,7);digits=0;
    if(v!=View::LEARN)enroll_slot=0;
    if(view==View::IDENT&&v!=View::IDENT)send_up(proto::EVENT+proto::EV_IDENT_END);
    if(v==View::HOME){menu_login=false;session=0;allowed=plus::ALL;}
    if(!(v==View::ENTER||v==View::WAIT||(v==View::NOTICE&&notice==T_CHECKING))){asking=-1;asked=0;}
    if(v!=View::LIGHT)triggered=-1;
    if(v!=view)page=0;
    if(!(v==View::NOTICE&&(notice==T_CHECKING||notice==T_APPROVE)))hold_ms=0;
    if(audio.looping&&!(v==View::NOTICE&&notice==T_RING))audio.stop();
    view=v;since=anim_at=anim_last=now;anim_done=false;anim_wait=true;anim_frame=-1;duration=time;render();
  }
  void note(int s,View next=View::HOME,u32 time=0,int n=0){
    notice=s;notice_n=n;back=next;change(View::NOTICE,time?time:opt(S_NOTICE_S)*1000u);
    if(s==T_FAILED||s==T_REFUSED||s==T_NOANSWER||s==T_EARLY||s==T_NOPREFIX||s==T_OUTTIME||s==T_EXPIRED||s==T_DISABLED||s==T_CONDITION||s==T_BADPIN||s==T_DENIED||s==T_LOCKED||s==T_NOACCESS||s==T_NOHA)cue(S_TRACK_ERR);
    if(s==T_MISSED)cue(S_TRACK_DECLINE);
  }
  void error(){output=Event::NONE;change(View::FATAL);}
  bool save(Record next){
    if(!storage("creds2",next,true)){error();return false;}data=next;return true;
  }
  bool save_codes(Codes next){
    if(!storage("codes",next,true)){error();return false;}codes=next;return true;
  }
  bool geometry(const Points& pts,int x,int y,int& u,int& v)const{
    const auto &p=pts.p;
    const int ax=(p[1][0]+p[2][0]-p[0][0]-p[3][0])/2,ay=(p[1][1]+p[2][1]-p[0][1]-p[3][1])/2;
    const int bx=(p[2][0]+p[3][0]-p[0][0]-p[1][0])/2,by=(p[2][1]+p[3][1]-p[0][1]-p[1][1])/2;
    const int det=ax*by-ay*bx;
    if(det>-2800000 && det<2800000)return false;
    const int dx=x-(p[0][0]+p[1][0]+p[2][0]+p[3][0])/4;
    const int dy=y-(p[0][1]+p[1][1]+p[2][1]+p[3][1])/4;
    u=120+(int)(192LL*(dx*by-dy*bx)/det);v=H/2+(int)((H-48LL)*(dy*ax-dx*ay)/det);
    return true;
  }
  bool valid(const Points& pts)const{
    for(int i=0;i<4;i++){
      int x,y;if(!geometry(pts,pts.p[i][0],pts.p[i][1],x,y))return false;
      int dx=x-(i==1||i==2?216:24),dy=y-(i>=2?H-24:24);
      if(dx>12||dx< -12||dy>12||dy< -12)return false;
    }
    return true;
  }
  void setup(u32 t){
    now=t;ready=true;hw_load();
    bool had_cfg=cfg.load();
    for(int i=0;i<SETTING_COUNT;++i)if(cfg.set[i]<SETTING_DEFS[i].lo||cfg.set[i]>SETTING_DEFS[i].hi)cfg.set[i]=SETTING_DEFS[i].def;
    for(auto &s:cfg.text){s[MAX_TEXT]=0;for(u8 &ch:s)if(ch>127)ch=0;}
    lang=-1;load_lang();
    if(!storage("guard",guard,false))guard=Guard{};
    calm_at=now;
    if(!storage("creds2",data,false)||!storage(TOUCH_KEY,cal,false)){error();return;}
    if(!data.used){
      OldRecord old;
      if(storage("creds",old,false)){
        for(int i=0;i<6;++i){
          bool any=false;for(u8 b:old.keys[i])any|=b!=0;
          if(any){memcpy(data.tags[i].key,old.keys[i],16);data.tags[i].owner=i+1;}
        }
        memcpy(data.salt,old.salt,16);memcpy(data.verifier,old.verifier,sizeof(old.verifier));
        data.pins=old.pins&63;data.failed=old.failed;
      }
      data.used=1;
      if(configured()&&!storage("creds2",data,true)){error();return;}
    }
    for(Tag &g:data.tags)if(g.owner>USERS)g=Tag{};
    if(!storage("codes",codes,false)){error();return;}
    // Hat eine ältere Firmware inzwischen ein neues Salz erzeugt, passen die Codes nicht mehr.
    if(memcmp(codes.salt,data.salt,16))codes=Codes{};
    for(Code &c:codes.c)if(c.owner>USERS)c=Code{};
    blocked=data.failed>=opt(S_ATTEMPTS);blocked_at=now;cal_ok=valid(cal);
    // Bereits benutzte Geräte aus älteren Versionen gelten als eingerichtet.
    if(!storage("paired",paired,false))paired=0;
    if(paired!=1&&paired!=2)mark_paired(had_cfg||cal_ok||configured()?2:1);
    change(cal_ok?View::HOME:View::CAL);
  }
  void recalibrate(u32 t){
    if(!ready||view==View::FATAL||view==View::WAIT||view==View::UPDATE||view==View::PAIR)return;
    now=t;point=0;trial=Points{};cal_ok=false;paint.known=false;change(View::CAL);
  }
  void unblock(){Record next=data;next.failed=0;if(save(next)){blocked=false;calm_at=now;}}
  // Das Freigabesignal gilt nur für den gewöhnlichen Zutritt.
  void grant(int what=-1){
    cue(S_TRACK_OK,grant_track);granted=what;
    if(what<0)output=Event::GRANT;change(View::GOOD,opt(S_WELCOME_S)*1000u);
  }
  u32 stored_cost(){
    KdfInfo info;
    if(storage("kdf",info,false)&&info.cost&&!memcmp(info.salt,data.salt,16))return info.cost;
    return KDF_LEGACY;
  }
  void begin_job(){
    if(target==View::PINREPEAT&&!any_pin()){salt_bytes(job.salt);job.cost=KDF_COST;}
    else{memcpy(job.salt,data.salt,16);job.cost=stored_cost();}
    job.kdf.begin(job.pin,job.salt,job.cost);clear_mem(job.pin,6);
    job.active=true;job.done=false;job_at=now;
  }
  static constexpr u32 JOB_MS=20000;
  u32 job_at=0;
  bool working()const{return job.active;}
  // Rechnet einen Teil der PIN-Ableitung.
  void work(int rounds){
    if(!job.active||!job.kdf.step(rounds))return;
    job.kdf.result(job.result);clear_mem(&job.kdf,sizeof(Kdf));
    job.active=false;job.done=true;
  }
  void abort_job(){clear_mem(&job.kdf,sizeof(Kdf));clear_mem(job.result,32);job.active=job.done=false;remote_pin=false;}
  void verify(){
    // Bei der Anmeldung wird jede Länge gleich geprüft, damit die Reaktion nichts verrät.
    if(view==View::ENTER?!digits:!pin_ready())return;
    if(view==View::PINSET&&opt(S_STRONG_PIN)&&weak_pin(entered)){note(T_WEAKPIN,View::PINSET);return;}
    if(view==View::PINSET){memcpy(pending,entered,6);change(View::PINREPEAT);return;}
    if(view==View::PINREPEAT&&!equal_bytes(pending,entered,6)){note(T_MISMATCH,View::PINSET);return;}
    if(view==View::ENTER&&blocked){note(T_LOCKED);return;}
    target=view;req_prefix=-1;clear_mem(job.pin,6);
    if(prefixing()&&(digits==5||digits==7)){req_prefix=entered[0]-'0';memcpy(job.pin,entered+1,digits-1);}
    else memcpy(job.pin,entered,6);
    change(View::WAIT);begin_job();
  }
  void finish(){
    job.done=false;
    Record next=data;
    int matched=0;
    for(int slot=1;slot<=USERS;++slot)
      if((data.pins&(1u<<(slot-1)))&&equal_bytes(job.result,data.verifier[slot-1],32))matched=slot;
    int code=0;
    for(int k=1;k<=CODES;++k)
      if(codes.c[k-1].owner&&equal_bytes(job.result,codes.c[k-1].verifier,32)){code=k;matched=USERS+k;}
    if(target==View::PINREPEAT){
      bool remote=remote_pin;remote_pin=false;
      if(matched&&matched!=pin_slot){
        clear_mem(job.result,32);
        if(remote)send_up(proto::NACK+proto::PIN_ITEM+pin_slot);else note(T_PINTAKEN,View::PINSET);
        return;
      }
      if(memcmp(data.salt,job.salt,16)){
        KdfInfo info;memcpy(info.salt,job.salt,16);info.cost=job.cost;
        if(!storage("kdf",info,true)){clear_mem(job.result,32);error();return;}
      }
      memcpy(next.salt,job.salt,16);
      if(pin_slot>USERS){
        Codes more_codes=codes;memcpy(more_codes.salt,job.salt,16);
        Code &c=more_codes.c[pin_slot-USERS-1];memcpy(c.verifier,job.result,32);c.owner=code_owner;
        clear_mem(job.result,32);
        if(memcmp(data.salt,job.salt,16)&&!save(next))return;
        if(!save_codes(more_codes))return;
        report_code(pin_slot-USERS-1);
        if(remote)send_up(proto::PIN_OK+pin_slot);
        else{cue(S_TRACK_OK);note(T_PINSAVED);}
        report_status();
        if(remote&&view==View::HOME)render();
        return;
      }
      memcpy(next.verifier[pin_slot-1],job.result,32);
      clear_mem(job.result,32);
      next.pins|=1u<<(pin_slot-1);
      if(!save(next))return;
      if(remote)send_up(proto::PIN_OK+pin_slot);
      else{cue(S_TRACK_OK);note(T_PINSAVED);}
      report_status();
      if(remote&&view==View::HOME)render();
      return;
    }
    clear_mem(job.result,32);
    int both=twofa_slot,both_tag=twofa_tag,prefix=req_prefix;req_prefix=-1;
    if(both&&matched!=both)matched=0;
    if(!matched){
      if(next.failed<250)++next.failed;
      if(next.failed>=opt(S_ATTEMPTS)){
        blocked=true;blocked_at=now;
        if(opt(S_ESCALATE)&&guard.level<20){++guard.level;keep();}
      }
      if(save(next)){
        send_up(proto::EVENT+(blocked?proto::EV_LOCKOUT:proto::EV_BADPIN));
        note(blocked?T_LOCKED:T_BADPIN);
      }
      return;
    }
    if(next.failed){next.failed=0;if(!save(next))return;}
    if(both){if(prefix>=0)start_more(matched,0,prefix,both_tag);else start_request(matched,1,both_tag,true);return;}
    if(code){start_more(codes.c[code-1].owner,matched-1,prefix);return;}
    // Ohne Schlüssel lehnt Home Assistant ab. Fehlt die Verbindung, lehnt das Gerät selbst ab.
    if(needs_both(matched)&&!(status&2)){note(T_NOACCESS);return;}
    if(prefix>=0)start_more(matched,matched-1,prefix);else start_request(matched,1);
  }
  void tick(u32 t,u8 lamp){
    if(!ready)return;
    now=t;
    if(view==View::FATAL||view==View::UPDATE)return;
    heartbeat(t);
    rescue_tick(t);
    hw_tick(t,lamp);
    if(view==View::BOOT){if(cfg_redraw&&now-cfg_at>=400){cfg_redraw=false;render();}boot_tick();animate();return;}
    if(remote_pin&&job.done)finish();
    if(remote_pin&&now-job_at>=JOB_MS){abort_job();send_up(proto::NACK+proto::PIN_ITEM+pin_slot);}
    if(cfg_redraw&&now-cfg_at>=400){cfg_redraw=false;if(view==View::HOME){anim_done=false;anim_frame=-1;}render();}
    if(cfg_dirty&&now-cfg_at>=3000)flush_cfg();
    if(!dim&&view==View::HOME&&dim_ms&&t-last_activity>=dim_ms){dim=true;render();}
    if(ringing()&&now-since>=active_ring_ms){note(T_MISSED);return;}
    if(checking()&&now-since>=request_ms()){
      bool deny=request&&alone;request=0;note(approving()?T_NOANSWER:deny?T_NOACCESS:T_NOHA);return;
    }
    if(blocked && now-blocked_at>=lock_ms())unblock();
    // Nach einem ruhigen Tag beginnt die Steigerung von vorn.
    if(!blocked&&guard.level&&now-calm_at>=86400000u)calm();
    info_tick();
    if(view==View::WAIT){if(job.done)finish();else if(now-since>=JOB_MS){abort_job();note(T_TIMEOUT);}}
    else if(duration && now-since>=duration)change(view==View::NOTICE?back:View::HOME);
    else if(view==View::IDENT&&now-since>=proto::IDENT_S*1000u)change(View::HOME);
    else if((keypad(view)||view==View::LEARN||view==View::LIGHT||view==View::CHOOSE)&&now-since>=menu_ms())change(View::HOME);
    if(triggered>=0&&now-triggered_at>=1500){int i=triggered;triggered=-1;redraw_chan(i);}
    if((lights&7)!=lamp){
      int diff=(lights&7)^lamp;lights=(lights&~7)|lamp;
      if(view==View::LIGHT)render();else for(int i=0;i<3;++i)if(diff>>i&1)redraw_chan(i);
    }
    deliver();
    animate();
  }
  void tag(const std::string &uid,u32 t){
    if(!has_reader())return;
    // Der Hinweis auf fehlendes WLAN hält keinen Zutritt auf.
    if(view==View::BOOT&&net_help()&&!linked&&!uid.empty())end_boot();
    if(!ready||!cal_ok||view==View::FATAL||view==View::WAIT||view==View::GOOD||view==View::BOOT||view==View::UPDATE||view==View::PAIR||uid.empty()||remote_pin)return;
    now=t;
    if(view==View::LEARN && now-since>=menu_ms()){change(View::HOME);return;}
    u8 key[16];if(!tag_id(uid,key)){error();return;}
    int known=0,tag=0,spare=-1;
    for(int i=0;i<TAGS;i++){
      if(!data.tags[i].owner){if(spare<0)spare=i;}
      else if(equal_bytes(data.tags[i].key,key,16)){known=data.tags[i].owner;tag=i+1;}
    }
    if(view==View::IDENT){
      // Nur anzeigen und melden, keinen Zutritt anfordern.
      since=seen_at=anim_at=now;seen_tag=tag;seen_slot=known;
      anim_done=false;anim_wait=true;anim_frame=-1;
      send_up(proto::SEEN+tag*32+known);
      cue(known?S_TRACK_OK:S_TRACK_ERR);
      render();return;
    }
    if(view==View::LEARN){
      if(known){note(T_SAME);return;}
      if(spare<0){note(T_TAGFULL);return;}
      int slot=enroll_slot;
      Record next=data;memcpy(next.tags[spare].key,key,16);next.tags[spare].owner=slot;
      if(save(next)){report_tag(spare);report_status();cue(S_TRACK_OK);note(T_STORED,View::HOME,4500,slot);}
      return;
    }
    if(view==View::PINSET||view==View::PINREPEAT||(view==View::NOTICE&&back==View::PINSET))return;
    if(checking()||view==View::CHOOSE||!opt(S_RFID_ON))return;
    if(!configured()){note(T_NOTSET);return;}
    if(known&&twofa_slot==known&&view==View::ENTER)return;
    if(known&&needs_both(known)&&!bit(S_BLOCKED0,tag-1)){
      if(!(data.pins&(1u<<(known-1)))){note(T_NOACCESS);return;}
      if(blocked){note(T_LOCKED);return;}
      twofa_slot=known;twofa_tag=tag;change(View::ENTER);return;
    }
    if(known)start_request(known,0,tag);else{send_up(proto::EVENT+proto::EV_UNKNOWN);note(T_DENIED);}
  }
  void raw(int x,int y,u32 t) {
    if(!ready||x<1||y<1||x>4094||y>4094||view==View::UPDATE)return;
    now=t;
    if(view==View::BOOT){if(!in_setup()&&now-since>=500)end_boot();return;}
    if(view==View::CAL){
      if(now-since<330)return;
      trial.p[point][0]=x;trial.p[point][1]=y;
      if(++point<4){since=now;render();return;}
      point=0;
      // Bei gedrehtem Display erscheinen die Punkte gegenüber. Die Kalibrierung bleibt in der normalen Lage.
      if(opt(S_ROTATE_180)){Points n=trial;trial.p[0][0]=n.p[2][0];trial.p[0][1]=n.p[2][1];trial.p[1][0]=n.p[3][0];trial.p[1][1]=n.p[3][1];trial.p[2][0]=n.p[0][0];trial.p[2][1]=n.p[0][1];trial.p[3][0]=n.p[1][0];trial.p[3][1]=n.p[1][1];}
      if(!valid(trial)){note(T_CALERROR,View::CAL);return;}
      if(!storage(TOUCH_KEY,trial,true)){error();return;}
      cal=trial;cal_ok=true;if(first_run){linked=false;hello_at=now-10000;change(View::BOOT);}else change(View::HOME);report_status();return;
    }
    int u,v;
    if(cal_ok&&geometry(cal,x,y,u,v)){
      if(opt(S_ROTATE_180)){u=W-1-u;v=H-1-v;}
      touch(u,v,t);
    }
  }
  void touch(int x,int y,u32 t){
    now=t;
    if(x<0||x>=W||y<0||y>=H||!ready||remote_pin||now-since<170)return;
    if(view==View::BOOT){if(!in_setup())end_boot();return;}
    if(approving()&&request&&y>=pick(300,266)){request=0;send_up(proto::EVENT+proto::EV_CANCEL);change(View::HOME);return;}
    if(ringing()||checking())return;
    if(view==View::PAIR){if(y>=pick(276,238)){pair_cancel=true;end_pair(t);}return;}
    if(view==View::NOTICE){if(y>=pick(276,238)&&!after_ring())change(back);return;}
    if(view==View::GOOD||view==View::FATAL||view==View::WAIT||view==View::CAL||view==View::UPDATE)return;
    if(view!=View::HOME&&view!=View::IDENT&&now-since>=menu_ms()){change(View::HOME);return;}
    if(view!=View::HOME&&x<58&&y<57){change(View::HOME);return;}
    if(view==View::HOME){
      if(gridded()){
        for(int k=0;k<TILES;++k){int c=tile(k),i=c?tile_chan(c):-1;if(i>=0&&in(tile_box(c),x,y)){use(i);return;}}
      }
      if(in(home_box(0),x,y)){
        if(!any_pin())note(T_NOTSET);else if(blocked)note(T_LOCKED);else change(View::ENTER);
      }else if(in(home_box(1),x,y)){
        if(!opt(S_LIGHT_LOGIN))change(View::LIGHT);else login(-1);
      }else if(on_bell(x,y))ring();
    } else if(keypad(view)){
      int ky=y-KEY_Y+2;
      if(x<8||x>=232||ky<0||ky>=4*KEY_H)return;
      int col=(x-8)/75,row=ky/KEY_H;
      if((x-8)%75>=73||ky%KEY_H>=KEY_H-2)return;
      int v=3*row+col+1;since=now;
      if(v!=12)cue(S_TRACK_KEY);
      if(v==12){verify();return;}
      if(v==10){if(digits)entered[--digits]=0;}
      else if(digits<(prefixing()?7:6))entered[digits++]='0'+keys[v==11?9:v-1];
      if(!paint.busy()){redraw(56,96,0,240);}else render();
    }else if(view==View::LIGHT||view==View::CHOOSE){
      since=now;
      bool list=view==View::CHOOSE;int m=list?choices:shown();
      for(int row=0;row<per_page();++row){
        int i=nth(m,page*per_page()+row);if(i<0)break;
        if(y>=ROW_Y+row*ROW_H&&y<ROW_Y+row*ROW_H+ROW_H-ROW_GAP){
          if(list){choose(i);return;}
          use(i);
          return;
        }
      }
      if(y<OFF_Y||y>=OFF_Y+OFF_H)return;
      int off=!list&&opt(S_SHOW_ALLOFF)?switchable():0;
      if(pages()>1&&(!off||x>=138)){next_page();return;}
      if(off){
        output=Event::ALL_OFF;
        for(int i=3;i<CHANNELS;++i)if(off>>i&1)set_extra(i,false);
      }
    }
  }
  void login(int chan){
    if(!configured())note(T_NOTSET);
    else if(blocked)note(T_LOCKED);
    else{menu_login=true;asking=chan;change(View::ENTER);}
  }
  // Bedient einen Kanal im Menü oder auf der Startseite.
  void use(int i){
    if(!session&&(guarded()>>i&1)){login(i);return;}
    static const Event events[]={Event::CH1,Event::CH2,Event::CH3};
    if(i<3)output=events[i];else set_extra(i,!(lights>>i&1));
    if(is_trigger(i)){triggered=i;triggered_at=now;redraw_chan(i);}
  }
  void ring(){
    active_ring_ms=ring_ms;output=Event::BELL;note(T_RING,View::HOME,active_ring_ms+1000);
    cue(S_TRACK_RING);
  }
  Event pop(){
    Event e=output;output=Event::NONE;
    if(e>=Event::CH1&&e<=Event::CH3)hw_trigger(int(e)-int(Event::CH1));
    return e;
  }

  // ---- Einstellbare Hardware ----
  hw::Layout layout,hw_stage;hw::Live part[hw::PARTS];hw::Io io;
  int board=0;bool hw_held=false,hw_watch=false,hw_staged=false,hw_reboot=false;u32 hw_reboot_at=0;
  u8 hw_lamps=0,hw_want=0,hw_flip=0;  // Kanäle, die ein Ausgang umschalten möchte
  bool has_reader()const{return layout.pin[hw::CS]!=hw::OFF;}
  bool has_pir()const{return layout.pin[hw::PIR]!=hw::OFF;}
  bool has_audio()const{return layout.pin[hw::AUDIO]!=hw::OFF;}
  void hw_apply(){
    audio.off=!has_audio();if(audio.off)audio.n=0;
    lang=-1;load_lang();
    for(int i=0;i<hw::PARTS;++i){
      part[i]=hw::Live{};
      int k=layout.part[i].kind;
      if(hw::is_out(k))part[i].v[0]=0;
      if(k==hw::WS2812)part[i].v[1]=part[i].rgb>>3;
    }
  }
  void hw_load(){
    layout.defaults(board);hw_held=false;
    hw::Stored s;
    if(storage("hw",s,false)&&s.magic==hw::MAGIC&&s.board==board){
      hw::Layout l;
      for(int i=0;i<hw::WORDS;++i)l.set(i,s.w[i]);
      if(l.valid(board)){layout=l;hw_held=s.held&&l.any();}
    }
    hw_apply();
  }
  bool hw_store(const hw::Layout &l,bool held){
    hw::Stored s;s.magic=hw::MAGIC;s.board=board;s.held=held;
    for(int i=0;i<hw::WORDS;++i)s.w[i]=l.word(i);
    return storage("hw",s,true);
  }
  bool hw_active()const{return !hw_held&&!hw_reboot;}
  void hw_forget(){for(hw::Live &l:part)for(int &v:l.told)v=-1;}
  void hw_head(){send_up(hw::UP_HEAD+((hw_held?4:0)+board)*16384+layout.crc());}
  void hw_frame(int p){
    int v=p;
    if(p<hw::D_COMMIT){
      int i=v>>11;if(i>=hw::WORDS)return;
      if(!hw_staged){hw_stage=layout;hw_staged=true;}
      hw_stage.set(i,v&0x7FF);return;}
    if(p<hw::D_SET){
      v=p-hw::D_COMMIT;
      if(hw_reboot){send_up(hw::UP_RESULT+hw::RES_OK);return;}
      hw::Layout next=hw_staged?hw_stage:layout;hw_staged=false;
      int r=hw::RES_OK;
      if(next.crc()!=v)r=hw::RES_CRC;
      else if(!next.valid(board))r=hw::RES_INVALID;
      else if(next.same(layout))r=hw::RES_SAME;
      else if(activity()!=proto::ST_READY&&activity()!=proto::ST_CAL)r=hw::RES_BUSY;
      else if(!hw_store(next,next.any()&&(hw_held||next.rewired(layout))))r=hw::RES_STORE;
      if(r==hw::RES_OK){
        // Ausgänge vor dem Neustart abschalten.
        for(int i=0;i<hw::PARTS;++i)if(hw::is_out(layout.part[i].kind)&&hw_active()&&io.write)io.write(i,layout.part[i],0,part[i].rgb);
        flush_cfg();hw_reboot=true;hw_reboot_at=now;
      }
      send_up(hw::UP_RESULT+r);return;}
    if(p<hw::D_CMD){
      v=p-hw::D_SET;int i=v>>7;if(i>=hw::PARTS)return;
      if(hw_active()&&hw::is_out(layout.part[i].kind))hw_set(i,v&127,true);
      part[i].told[0]=-1;hw_send(i,0,now);return;}
    switch(p-hw::D_CMD){
      case hw::C_HEAD:hw_watch=true;hw_head();return;
      case hw::C_DUMP:
        for(int i=0;i<hw::WORDS;++i)if(i<hw::FIRST||layout.part[(i-hw::FIRST)/2].kind)send_up(hw::UP_WORD+i*2048+layout.word(i));
        hw_head();return;
      case hw::C_BEGIN:hw_stage=layout;hw_staged=true;send_up(hw::UP_ECHO);return;
      case hw::C_RELEASE:
        if(hw_held&&!hw_reboot&&hw_store(layout,false)){hw_held=false;hw_apply();if(io.start)io.start();}
        hw_watch=true;hw_head();return;
      case hw::C_STATES:hw_watch=true;hw_forget();return;
    }
  }
  bool hw_due(u32 t)const{return hw_reboot&&((!up_n&&t-hw_reboot_at>=1000)||t-hw_reboot_at>=5000);}
  void hw_color(int i,int rgb){
    if(i<0||!hw_active()||layout.part[i].kind!=hw::WS2812)return;
    part[i].rgb=rgb;part[i].v[1]=rgb>>3;part[i].dirty=true;
  }
  // remote: aus Home Assistant. Ein gekoppelter Kanal folgt dann dem Ausgang.
  void hw_set(int i,int v,bool remote){
    const hw::Part &c=layout.part[i];hw::Live &l=part[i];
    v=c.kind==hw::RELAY?(v?1:0):hw::clampi(v,100);
    if(v&&c.kind!=hw::RELAY)l.level=v;
    if(v!=l.v[0]||(v&&c.kind==hw::RELAY)){l.on_at=now;l.off_ms=c.kind==hw::RELAY?c.param*1000u:0;}
    l.v[0]=v;l.dirty=true;
    if(remote&&c.role&&!is_trigger(c.role-1)){
      u8 m=1<<(c.role-1);hw_flip|=m;hw_want=v?hw_want|m:hw_want&~m;
      for(int j=0;j<hw::PARTS;++j)
        if(j!=i&&hw::is_out(layout.part[j].kind)&&layout.part[j].role==c.role&&bool(part[j].v[0])!=bool(v))hw_set(j,v?hw_full(j):0,false);
    }
  }
  int hw_full(int i)const{return layout.part[i].kind==hw::RELAY?1:part[i].level;}
  void hw_trigger(int ch){
    if(!hw_active()||!is_trigger(ch))return;
    for(int i=0;i<hw::PARTS;++i){
      const hw::Part &c=layout.part[i];
      if(c.kind==hw::RELAY&&c.role==ch+1){hw_set(i,1,false);part[i].on_at=now;part[i].off_ms=(c.param?c.param:opt(S_PULSE_S))*1000u;}
      else if(hw::is_out(c.kind)&&c.role==ch+1)hw_set(i,part[i].v[0]?0:hw_full(i),false);
    }
  }
  // Liefert die Kanäle, wie sie nach Wünschen der Ausgänge stehen sollen.
  u8 hw_channels(u8 lamp){u8 r=(lamp&~hw_flip)|(hw_want&hw_flip);hw_lamps^=(r^lamp);hw_flip=0;return r;}
  void hw_value(int i,int k,int v){part[i].v[k]=v;}
  void hw_input(int i,bool level,u32 t){
    const hw::Part &c=layout.part[i];hw::Live &l=part[i];
    // Taster und Kontakt schalten gegen Masse. Beim Kontakt heißt offen: Leitung getrennt.
    bool on=(c.kind==hw::BUTTON?!level:level)!=bool(c.inv);
    if(!l.known){l.known=true;l.raw=on;l.v[0]=c.kind==hw::BUTTON?0:on;l.pending=c.kind==hw::BUTTON&&on;l.raw_at=t;return;}
    if(l.pending){if(!on){l.pending=false;l.raw=false;}return;}  // Beim Start gedrückt: erst loslassen.
    if(on!=l.raw){l.raw=on;l.raw_at=t;}
    if(on==bool(l.v[0])||t-l.raw_at<40)return;
    // Ein kurzer Druck bleibt lange genug stehen, damit er gemeldet wird.
    if(c.kind==hw::BUTTON&&!on&&(t-l.on_at<500||(hw_watch&&(status&2)&&l.told[0]!=1&&t-l.on_at<3000)))return;
    l.v[0]=on;
    if(on){
      l.on_at=t;
      if(c.kind==hw::BUTTON&&c.role==1&&cal_ok&&!remote_pin){
        if(view==View::BOOT&&!in_setup())end_boot();
        if(view==View::HOME||(view==View::NOTICE&&!ringing()&&!checking()&&back==View::HOME)){wake(t);ring();}
      }
    }
  }
  void hw_tick(u32 t,u8 lamp){
    u8 changed=lamp^hw_lamps;hw_lamps=lamp;
    if(!hw_active())return;
    if(io.poll)io.poll(t);
    for(int i=0;i<hw::PARTS;++i){
      const hw::Part &c=layout.part[i];hw::Live &l=part[i];
      if(hw::is_in(c.kind)){if(io.read)hw_input(i,io.read(c.pin),t);continue;}
      if(!hw::is_out(c.kind))continue;
      if(c.role&&!is_trigger(c.role-1)){
        u8 m=1<<(c.role-1);
        if((changed&m)&&bool(lamp&m)!=bool(l.v[0]))hw_set(i,lamp&m?hw_full(i):0,false);
      }
      if(l.v[0]&&l.off_ms&&t-l.on_at>=l.off_ms){l.off_ms=0;hw_set(i,0,true);}
      if(l.dirty){l.dirty=false;if(io.write)io.write(i,c,l.v[0],l.rgb);}
    }
  }
  void hw_send(int i,int k,u32 t){
    hw::Live &l=part[i];l.told[k]=l.v[k];l.told_at[k]=t;
    send_up(hw::UP_VALUE+(i*4+k)*8192+l.v[k]);
  }
  void hw_report(u32 t){
    if(!hw_active())return;
    for(int i=0;i<hw::PARTS;++i){
      int kind=layout.part[i].kind;
      for(int k=0;k<hw::values(kind);++k){
        const hw::Live &l=part[i];
        if(l.v[k]==l.told[k])continue;
        if(hw::is_sensor(kind)&&l.told[k]>=0&&l.told[k]!=hw::NA&&l.v[k]!=hw::NA){
          // Messwerte nur bei spürbarer Änderung oder nach längerer Zeit.
          int d=l.v[k]>l.told[k]?l.v[k]-l.told[k]:l.told[k]-l.v[k];
          int step=kind==hw::ANALOG?40:kind==hw::BH1750?(l.told[k]/10>3?l.told[k]/10:3):k==1?10:k==2?5:2;
          if(t-l.told_at[k]<(wifi?2000u:10000u)||(d<step&&t-l.told_at[k]<600000))continue;
        }
        hw_send(i,k,t);return;
      }
    }
  }
};
inline Panel ui;
} // namespace panel
