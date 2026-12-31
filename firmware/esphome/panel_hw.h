#pragma once
#include "panel_config.h"
#include <stdint.h>
#include <string.h>
#include <math.h>

// Einstellbare Hardware ab 0.15.1. Gegenstück in custom_components/tuerpanel/hardware.py.
namespace panel {
namespace hw {
using namespace hwdef;
constexpr int OFF=63, BUS=4, FIRST=6, WORDS=FIRST+2*PARTS, VALUES=3;
enum { CS=0, RST=1, PIR=2, AUDIO=3, SDA=4, SCL=5 };
// Befehle in der oberen Hälfte von Rahmen 5 der Erweiterung (17 Bit).
constexpr int HALF=1<<17, D_WORD=0, D_COMMIT=65536, D_SET=81920, D_CMD=86016;
enum { C_HEAD=0, C_DUMP=1, C_BEGIN=2, C_RELEASE=3, C_STATES=4 };
// Farben in Rahmen 6 ab COLOR: 2 Bit für den Streifen, dann RGB565.
constexpr int COLOR=65536;
// Meldungen liegen unter den übrigen, wo das Gerät sonst nichts sendet.
constexpr int UP_HEAD=3000000, UP_WORD=3140000, UP_RESULT=3180000, UP_ECHO=3181000, UP_VALUE=3200000;
constexpr int NA=8191;
enum { RES_OK=0, RES_CRC=1, RES_INVALID=2, RES_BUSY=3, RES_STORE=4, RES_SAME=5 };

inline bool is_i2c(int k){return k==BME280||k==SHT3X||k==BH1750;}
inline bool is_out(int k){return k==RELAY||k==DIMMER||k==WS2812;}
inline bool is_in(int k){return k==BUTTON||k==CONTACT;}
inline bool is_sensor(int k){return k==ANALOG||k==DS18B20||is_i2c(k);}
inline int values(int k){return k==BME280?3:k==SHT3X||k==WS2812?2:k?1:0;}
inline int clampi(int v,int hi=NA-1){return v<0?0:v>hi?hi:v;}
inline int enc_temp(float c){return clampi(int(lroundf((c+60)*10)));}
inline int enc_hum(float h){return clampi(int(lroundf(h*10)),1000);}
inline int enc_press(float p){return clampi(int(lroundf(p*5)));}
inline int enc_lux(float l){int v=int(lroundf(l));return v<4000?clampi(v):clampi(4000+(v-4000)/16);}

struct Part {
  uint8_t kind=0,pin=0,inv=0,role=0,param=0;
  bool operator==(const Part &o)const{return kind==o.kind&&pin==o.pin&&inv==o.inv&&role==o.role&&param==o.param;}
};
struct Layout {
  uint8_t pin[FIRST]{};
  Part part[PARTS];
  void defaults(int board){
    for(int i=0;i<4;++i)pin[i]=BUILTIN[board][i];
    pin[SDA]=pin[SCL]=OFF;
    for(Part &p:part)p=Part{};
  }
  int word(int i)const{
    if(i<FIRST)return pin[i];
    const Part &p=part[(i-FIRST)/2];
    return (i-FIRST)%2?(p.role<<8|p.param):(p.kind<<7|p.pin<<1|p.inv);
  }
  void set(int i,int v){
    if(i<FIRST){pin[i]=v>63?64:v;return;}
    Part &p=part[(i-FIRST)/2];
    if((i-FIRST)%2){p.role=v>>8;p.param=v&255;}else{p.kind=v>>7;p.pin=(v>>1)&63;p.inv=v&1;}
  }
  int crc()const{
    uint32_t h=2166136261u;
    for(int i=0;i<WORDS;++i){int v=word(i);h=(h^uint8_t(v&255))*16777619u;h=(h^uint8_t(v>>8))*16777619u;}
    return (h^(h>>14))&0x3FFF;
  }
  bool same(const Layout &o)const{for(int i=0;i<WORDS;++i)if(word(i)!=o.word(i))return false;return true;}
  bool bus()const{for(const Part &p:part)if(is_i2c(p.kind))return true;return false;}
  bool valid(int board)const{
    uint64_t used=0;
    auto take=[&](int g,int need){
      if(g>62||(CAPS[board][g]&need)!=need||(used>>g&1))return false;
      used|=uint64_t(1)<<g;return true;
    };
    if((pin[CS]==OFF)!=(pin[RST]==OFF))return false;
    for(int i=0;i<4;++i)if(pin[i]!=OFF&&!take(pin[i],BUILTIN_NEED[i]))return false;
    if(bus()){if(!take(pin[SDA],CAP_IN|CAP_OUT|CAP_PULL)||!take(pin[SCL],CAP_IN|CAP_OUT|CAP_PULL))return false;}
    else if(pin[SDA]!=OFF||pin[SCL]!=OFF)return false;
    int strips=0;
    for(int i=0;i<PARTS;++i){
      const Part &p=part[i];
      if(p.kind>KINDS||p.role>3)return false;
      if(p.kind==NONE){if(!(p==Part{}))return false;continue;}
      if(is_i2c(p.kind)){
        if(p.pin||p.role||p.param)return false;
        for(int j=0;j<i;++j)if(part[j]==p)return false;
        continue;
      }
      if(!take(p.pin,KIND_NEED[p.kind]))return false;
      switch(p.kind){
        case BUTTON:if(p.role>1||p.param)return false;break;
        case CONTACT:if(p.role||p.param)return false;break;
        case RELAY:if(p.param>60)return false;break;
        case DIMMER:if(p.param)return false;break;
        case ANALOG:if(p.role>1||p.param)return false;break;
        case DS18B20:if(p.inv||p.role||p.param)return false;break;
        case WS2812:if(!p.param||++strips>STRIPS)return false;break;
      }
    }
    return true;
  }
  // Neue oder anders angeschlossene eigene Bauteile bleiben aus, bis die Verkabelung bestätigt ist.
  bool rewired(const Layout &old)const{
    for(int i=0;i<PARTS;++i){
      const Part &p=part[i],&o=old.part[i];
      if(!p.kind)continue;
      if(p.kind!=o.kind||p.pin!=o.pin||(is_out(p.kind)&&p.kind!=WS2812&&p.inv!=o.inv))return true;
      if(is_i2c(p.kind)&&(pin[SDA]!=old.pin[SDA]||pin[SCL]!=old.pin[SCL]))return true;
    }
    return false;
  }
  // Platz des n-ten LED-Streifens oder -1.
  int strip(int n)const{for(int i=0;i<PARTS;++i)if(part[i].kind==WS2812&&!n--)return i;return -1;}
  bool any()const{for(const Part &p:part)if(p.kind)return true;return false;}
};
struct Stored { uint32_t magic=0; uint8_t board=0,held=0; uint16_t w[WORDS]{}; };
constexpr uint32_t MAGIC=0x54504831;

// Laufzeitzustand eines Bauteils.
struct Live {
  int v[VALUES]{NA,NA,NA},told[VALUES]{-1,-1,-1};
  uint32_t told_at[VALUES]{};
  bool raw=false,dirty=true,known=false;
  uint32_t raw_at=0,on_at=0,off_ms=0;
  int level=100,rgb=0xFFFF;bool pending=false;
};

// Zugriff auf die Pins. Auf dem Gerät füllt ihn panel_io.h.
struct Io {
  bool (*read)(int pin)=nullptr;
  void (*write)(int slot,const Part &p,int level,int rgb)=nullptr;
  void (*start)()=nullptr;
  void (*poll)(uint32_t now)=nullptr;
};

// Umrechnung der Messwerte.
inline uint8_t crc8(const uint8_t *d,int n,uint8_t poly,uint8_t init,bool lsb){
  uint8_t c=init;
  for(int i=0;i<n;++i){
    c^=d[i];
    for(int b=0;b<8;++b)c=lsb?((c&1)?(c>>1)^poly:c>>1):((c&0x80)?(c<<1)^poly:c<<1);
  }
  return c;
}
// Scratchpad eines DS18B20 oder DS18S20.
inline bool dallas(const uint8_t *d,bool s20,float &t){
  bool zero=true;for(int i=0;i<9;++i)zero&=!d[i];
  if(zero||crc8(d,8,0x8C,0,true)!=d[8])return false;
  int16_t raw=int16_t(d[0]|d[1]<<8);
  if(s20){if(!d[7])return false;t=(raw>>1)+(d[7]-d[6])/float(d[7])-0.25f;return true;}
  if(raw==85*16&&d[6]==0x0C)return false;  // Startwert nach dem Einschalten
  t=raw/16.0f;return t>=-55&&t<=125;
}
inline bool sht(const uint8_t *d,float &t,float &h){
  if(crc8(d,2,0x31,0xFF,false)!=d[2]||crc8(d+3,2,0x31,0xFF,false)!=d[5])return false;
  t=175.0f*(d[0]<<8|d[1])/65535.0f-45;h=100.0f*(d[3]<<8|d[4])/65535.0f;return true;
}
struct Bme {
  uint16_t t1=0,p1=0;int16_t t2=0,t3=0,p[8]{},h2=0,h4=0,h5=0;uint8_t h1=0,h3=0;int8_t h6=0;
  static int s12(int v){return v&0x800?v-4096:v;}
  // a: 26 Byte ab 0x88, b: 7 Byte ab 0xE1
  void load(const uint8_t *a,const uint8_t *b){
    auto u=[&](int i){return uint16_t(a[i]|a[i+1]<<8);};
    t1=u(0);t2=u(2);t3=u(4);p1=u(6);for(int i=0;i<8;++i)p[i]=u(8+2*i);h1=a[25];
    h2=int16_t(b[0]|b[1]<<8);h3=b[2];h4=s12(b[3]<<4|(b[4]&15));h5=s12(b[5]<<4|b[4]>>4);h6=int8_t(b[6]);
  }
  // d: 8 Byte ab 0xF7. Formeln aus dem Datenblatt von Bosch.
  bool read(const uint8_t *d,float &t,float &hpa,float &h)const{
    int32_t ap=(d[0]<<12|d[1]<<4|d[2]>>4),at=(d[3]<<12|d[4]<<4|d[5]>>4),ah=d[6]<<8|d[7];
    if(at==0x80000||!p1)return false;
    int32_t v1=(((at>>3)-(int32_t(t1)<<1))*t2)>>11,x=(at>>4)-t1,v2=(((x*x)>>12)*t3)>>14,fine=v1+v2;
    t=((fine*5+128)>>8)/100.0f;
    int64_t a=int64_t(fine)-128000,b=a*a*p[4];
    b+=int64_t(a)*p[3]*131072;b+=int64_t(p[2])*34359738368LL;
    a=((a*a*p[1])>>8)+int64_t(a)*p[0]*4096;
    a=(((int64_t(1)<<47)+a)*p1)>>33;
    if(!a)return false;
    int64_t q=1048576-ap;
    q=(((q<<31)-b)*3125)/a;
    a=(int64_t(p[7])*(q>>13)*(q>>13))>>25;b=(int64_t(p[6])*q)>>19;
    q=((q+a+b)>>8)+int64_t(p[5])*16;
    hpa=q/25600.0f;
    int32_t r=fine-76800;
    r=(((((ah<<14)-(int32_t(h4)<<20)-(h5*r))+16384)>>15)*(((((((r*h6)>>10)*(((r*h3)>>11)+32768))>>10)+2097152)*h2+8192)>>14));
    r=r-(((((r>>15)*(r>>15))>>7)*h1)>>4);
    r=r<0?0:r>419430400?419430400:r;
    h=(r>>12)/1024.0f;return true;
  }
};
}
}
