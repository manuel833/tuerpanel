#pragma once
#include "panel.h"
#include <driver/gpio.h>
#include <driver/uart.h>
#include <driver/ledc.h>
#include <driver/rmt_tx.h>
#include <initializer_list>
#include <esp_rom_sys.h>
#ifndef USE_ESP32_VARIANT_ESP32H2
#include <esp_adc/adc_oneshot.h>
#include <esp_adc/adc_cali.h>
#include <esp_adc/adc_cali_scheme.h>
#endif
#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "esphome/components/panel_reader/panel_reader.h"

// Steuert die einstellbaren Pins über die Treiber von ESP-IDF an.
namespace panel {
namespace io {
constexpr uart_port_t AUDIO_UART=UART_NUM_1;  // UART0 gehört dem Protokoll.
inline bool audio_up=false;
inline gpio_num_t G(int p){return gpio_num_t(p);}
inline void mode(int p,gpio_mode_t m,bool up=false,bool down=false){
  gpio_config_t c{};c.pin_bit_mask=1ULL<<p;c.mode=m;
  c.pull_up_en=up?GPIO_PULLUP_ENABLE:GPIO_PULLUP_DISABLE;c.pull_down_en=down?GPIO_PULLDOWN_ENABLE:GPIO_PULLDOWN_DISABLE;
  gpio_config(&c);
}
inline void out(int p,bool level){gpio_set_level(G(p),level);mode(p,GPIO_MODE_OUTPUT);gpio_set_level(G(p),level);}

struct Dev {
  int ch=-1;bool ok=false,busy=false,s20=false;u8 fails=0;u32 at=0,wait=0;
  rmt_channel_handle_t rmt=nullptr;u8 *buf=nullptr;
  hw::Bme bme;float avg=-1;
#ifndef USE_ESP32_VARIANT_ESP32H2
  adc_cali_handle_t cali=nullptr;
#endif
};
inline Dev dev[hw::PARTS];
inline rmt_encoder_handle_t encoder=nullptr;

// ---- 1-Wire ----
inline void low(int p){gpio_set_level(G(p),0);}
inline void rel(int p){gpio_set_level(G(p),1);}
inline bool ow_reset(int p){
  rel(p);esp_rom_delay_us(10);
  if(!gpio_get_level(G(p)))return false;
  low(p);esp_rom_delay_us(480);
  bool hit;
  {esphome::InterruptLock lock;rel(p);esp_rom_delay_us(70);hit=!gpio_get_level(G(p));}
  esp_rom_delay_us(420);return hit;
}
inline void ow_write(int p,u8 v){
  for(int i=0;i<8;++i,v>>=1){
    {esphome::InterruptLock lock;low(p);esp_rom_delay_us(v&1?6:60);rel(p);}
    esp_rom_delay_us(v&1?64:10);
  }
}
inline u8 ow_read(int p){
  u8 v=0;
  for(int i=0;i<8;++i){
    {esphome::InterruptLock lock;low(p);esp_rom_delay_us(4);rel(p);esp_rom_delay_us(10);if(gpio_get_level(G(p)))v|=1<<i;}
    esp_rom_delay_us(50);
  }
  return v;
}

// ---- I2C ----
// Software-I2C mit etwa 100 kHz. Ein fehlender Sensor kann so keinen Interrupt-Sturm auslösen.
inline int sda=-1,scl=-1;
inline void dly(){esp_rom_delay_us(4);}
inline bool clk_hi(){
  rel(scl);dly();
  for(int i=0;!gpio_get_level(G(scl));++i){if(i>100)return false;dly();}
  return true;
}
inline bool i_start(){
  rel(sda);dly();
  if(!clk_hi()||!gpio_get_level(G(sda)))return false;
  low(sda);dly();low(scl);dly();return true;
}
inline void i_stop(){low(sda);dly();clk_hi();rel(sda);dly();}
inline bool i_bit(bool v,bool &got){
  gpio_set_level(G(sda),v);dly();
  if(!clk_hi())return false;
  got=gpio_get_level(G(sda));low(scl);return true;
}
inline bool i_put(u8 v){
  bool g;
  for(int i=7;i>=0;--i)if(!i_bit(v>>i&1,g))return false;
  return i_bit(true,g)&&!g;
}
inline bool i_get(u8 &v,bool more){
  bool g;v=0;
  for(int i=0;i<8;++i){if(!i_bit(true,g))return false;v=v<<1|g;}
  return i_bit(!more,g);
}
inline bool xfer(int addr,const u8 *o,int no,u8 *in,int ni){
  bool ok=i_start();
  if(ok&&no){ok=i_put(addr<<1);for(int i=0;ok&&i<no;++i)ok=i_put(o[i]);if(ok&&ni)ok=i_start();}
  if(ok&&ni){ok=i_put(addr<<1|1);for(int i=0;ok&&i<ni;++i)ok=i_get(in[i],i<ni-1);}
  i_stop();return ok;
}
inline bool tx(Dev &d,u8 a){return xfer(d.ch,&a,1,nullptr,0);}
inline bool tx2(Dev &d,u8 a,u8 b){u8 v[2]={a,b};return xfer(d.ch,v,2,nullptr,0);}
inline bool rx(Dev &d,u8 *v,int n){return xfer(d.ch,nullptr,0,v,n);}
inline bool reg(Dev &d,u8 r,u8 *v,int n){return xfer(d.ch,&r,1,v,n);}
inline int address(const hw::Part &c){return c.kind==hw::BME280?0x76+c.inv:c.kind==hw::SHT3X?0x44+c.inv:c.inv?0x5C:0x23;}

// Startet eine Messung und liefert die Wartezeit in ms, 0 bei einem Fehler.
inline u32 measure(const hw::Part &c,Dev &d){
  switch(c.kind){
    case hw::DS18B20:
      if(!ow_reset(c.pin))return 0;
      if(!d.ok){u8 rom[8];ow_write(c.pin,0x33);for(u8 &b:rom)b=ow_read(c.pin);d.s20=rom[0]==0x10;d.ok=true;if(!ow_reset(c.pin))return 0;}
      ow_write(c.pin,0xCC);ow_write(c.pin,0x44);return 800;
    case hw::BME280:
      if(!d.ok){
        u8 id=0,a[26],b[7];
        if(!reg(d,0xD0,&id,1)||id!=0x60||!reg(d,0x88,a,26)||!reg(d,0xE1,b,7))return 0;
        d.bme.load(a,b);d.ok=true;
      }
      return tx2(d,0xF2,0x01)&&tx2(d,0xF4,0x25)?20:0;
    case hw::SHT3X:return tx2(d,0x24,0x00)?25:0;
    case hw::BH1750:return tx(d,0x20)?200:0;
  }
  return 0;
}
inline bool fetch(int i,const hw::Part &c,Dev &d){
  u8 b[9];float t=0,h=0,p=0;
  switch(c.kind){
    case hw::DS18B20:
      if(!ow_reset(c.pin))return false;
      ow_write(c.pin,0xCC);ow_write(c.pin,0xBE);for(u8 &v:b)v=ow_read(c.pin);
      if(!hw::dallas(b,d.s20,t))return false;
      ui.hw_value(i,0,hw::enc_temp(t));return true;
    case hw::BME280:
      if(!reg(d,0xF7,b,8)||!d.bme.read(b,t,p,h))return false;
      ui.hw_value(i,0,hw::enc_temp(t));ui.hw_value(i,1,hw::enc_hum(h));ui.hw_value(i,2,hw::enc_press(p));return true;
    case hw::SHT3X:
      if(!rx(d,b,6)||!hw::sht(b,t,h))return false;
      ui.hw_value(i,0,hw::enc_temp(t));ui.hw_value(i,1,hw::enc_hum(h));return true;
    case hw::BH1750:
      if(!rx(d,b,2))return false;
      ui.hw_value(i,0,hw::enc_lux((b[0]<<8|b[1])/1.2f));return true;
  }
  return false;
}

// ---- Analog ----
#ifndef USE_ESP32_VARIANT_ESP32H2
inline adc_oneshot_unit_handle_t adc=nullptr;
inline void adc_start(const hw::Part &c,Dev &d){
  adc_unit_t unit;adc_channel_t ch;
  if(adc_oneshot_io_to_channel(c.pin,&unit,&ch)!=ESP_OK||unit!=ADC_UNIT_1)return;
  if(!adc){
    adc_oneshot_unit_init_cfg_t u{};u.unit_id=ADC_UNIT_1;
#ifdef USE_ESP32_VARIANT_ESP32C6
    u.clk_src=ADC_DIGI_CLK_SRC_DEFAULT;
#endif
    if(adc_oneshot_new_unit(&u,&adc)!=ESP_OK){adc=nullptr;return;}
  }
  adc_oneshot_chan_cfg_t k{};k.atten=ADC_ATTEN_DB_12;k.bitwidth=ADC_BITWIDTH_DEFAULT;
  if(adc_oneshot_config_channel(adc,ch,&k)!=ESP_OK)return;
  d.ch=ch;
#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
  adc_cali_curve_fitting_config_t f{};f.unit_id=ADC_UNIT_1;f.chan=ch;f.atten=ADC_ATTEN_DB_12;f.bitwidth=ADC_BITWIDTH_DEFAULT;
  if(adc_cali_create_scheme_curve_fitting(&f,&d.cali)!=ESP_OK)d.cali=nullptr;
#elif ADC_CALI_SCHEME_LINE_FITTING_SUPPORTED
  adc_cali_line_fitting_config_t f{};f.unit_id=ADC_UNIT_1;f.atten=ADC_ATTEN_DB_12;f.bitwidth=ADC_BITWIDTH_DEFAULT;
#ifdef USE_ESP32_VARIANT_ESP32
  f.default_vref=1100;
#endif
  if(adc_cali_create_scheme_line_fitting(&f,&d.cali)!=ESP_OK)d.cali=nullptr;
#endif
}
inline void adc_poll(int i,Dev &d){
  if(d.ch<0)return;
  int sum=0,n=0,raw;
  for(int k=0;k<8;++k)if(adc_oneshot_read(adc,adc_channel_t(d.ch),&raw)==ESP_OK){sum+=raw;++n;}
  if(!n)return;
  int mv=sum/n*3300/4095;
  if(d.cali)adc_cali_raw_to_voltage(d.cali,sum/n,&mv);
  d.avg=d.avg<0?mv:d.avg*0.7f+mv*0.3f;
  ui.hw_value(i,0,hw::clampi(int(d.avg+0.5f),3300));
}
#endif

// ---- Ausgänge ----
inline rmt_symbol_word_t sym(int hi,int lo){rmt_symbol_word_t s{};s.level0=1;s.duration0=hi;s.level1=0;s.duration1=lo;return s;}
inline void strip_start(const hw::Part &c,Dev &d){
  if(!encoder){
    rmt_bytes_encoder_config_t e{};e.bit0=sym(5,15);e.bit1=sym(13,7);e.flags.msb_first=1;
    if(rmt_new_bytes_encoder(&e,&encoder)!=ESP_OK){encoder=nullptr;return;}
  }
  rmt_tx_channel_config_t k{};k.gpio_num=G(c.pin);k.clk_src=RMT_CLK_SRC_DEFAULT;k.resolution_hz=16000000;
  k.mem_block_symbols=SOC_RMT_MEM_WORDS_PER_CHANNEL;k.trans_queue_depth=1;
  if(rmt_new_tx_channel(&k,&d.rmt)!=ESP_OK){d.rmt=nullptr;return;}
  if(rmt_enable(d.rmt)!=ESP_OK){d.rmt=nullptr;return;}
  d.buf=new u8[c.param*3];
}
inline void write(int i,const hw::Part &c,int level,int rgb){
  Dev &d=dev[i];
  if(c.kind==hw::RELAY){gpio_set_level(G(c.pin),bool(level)!=bool(c.inv));return;}
  if(c.kind==hw::DIMMER&&d.ch>=0){
    ledc_set_duty(LEDC_LOW_SPEED_MODE,ledc_channel_t(d.ch),u32(level)*level*1024/10000);
    ledc_update_duty(LEDC_LOW_SPEED_MODE,ledc_channel_t(d.ch));return;
  }
  if(c.kind==hw::WS2812&&d.rmt){
    auto mix=[&](int v){return u8((v*level*level+5000)/10000);};
    u8 r=mix((rgb>>11)*255/31),g=mix(((rgb>>5)&63)*255/63),b=mix((rgb&31)*255/31);
    for(int k=0;k<c.param;++k){d.buf[3*k]=c.inv?r:g;d.buf[3*k+1]=c.inv?g:r;d.buf[3*k+2]=b;}
    rmt_transmit_config_t t{};
    if(rmt_transmit(d.rmt,encoder,d.buf,c.param*3,&t)==ESP_OK)rmt_tx_wait_all_done(d.rmt,50);
    esp_rom_delay_us(300);
  }
}
inline bool read(int p){return gpio_get_level(G(p));}

inline void start(){
  const hw::Layout &l=ui.layout;
  if(l.bus()){
    sda=l.pin[hw::SDA];scl=l.pin[hw::SCL];
    for(int p:{sda,scl}){rel(p);mode(p,GPIO_MODE_INPUT_OUTPUT_OD,true);rel(p);}
    // Hängende Sensoren mit neun Takten lösen.
    for(int i=0;i<9;++i){low(scl);dly();clk_hi();}
    i_stop();
  }
  bool timer=false;
  for(int i=0;i<hw::PARTS;++i){
    const hw::Part &c=l.part[i];Dev &d=dev[i];
    d.at=esphome::millis();d.wait=500+300*i;
    switch(c.kind){
      case hw::BUTTON:mode(c.pin,GPIO_MODE_INPUT,!c.inv,c.inv);break;
      case hw::CONTACT:mode(c.pin,GPIO_MODE_INPUT,true);break;
      case hw::RELAY:out(c.pin,c.inv);break;
      case hw::DIMMER:{
        if(!timer){
          ledc_timer_config_t t{};t.speed_mode=LEDC_LOW_SPEED_MODE;t.duty_resolution=LEDC_TIMER_10_BIT;
          t.timer_num=LEDC_TIMER_0;t.freq_hz=1000;t.clk_cfg=LEDC_AUTO_CLK;timer=ledc_timer_config(&t)==ESP_OK;
        }
        ledc_channel_config_t k{};k.gpio_num=c.pin;k.speed_mode=LEDC_LOW_SPEED_MODE;k.channel=ledc_channel_t(i);
        k.timer_sel=LEDC_TIMER_0;k.flags.output_invert=c.inv;
        if(timer&&ledc_channel_config(&k)==ESP_OK)d.ch=i;
        break;}
#ifndef USE_ESP32_VARIANT_ESP32H2
      case hw::ANALOG:adc_start(c,d);break;
#endif
      case hw::DS18B20:rel(c.pin);mode(c.pin,GPIO_MODE_INPUT_OUTPUT_OD,true);rel(c.pin);break;
      case hw::WS2812:strip_start(c,d);break;
      default:
        if(hw::is_i2c(c.kind))d.ch=address(c);
    }
  }
}
inline void poll(u32 now){
  for(int i=0;i<hw::PARTS;++i){
    const hw::Part &c=ui.layout.part[i];Dev &d=dev[i];
    if(!hw::is_sensor(c.kind)||now-d.at<d.wait)continue;
    d.at=now;
#ifndef USE_ESP32_VARIANT_ESP32H2
    if(c.kind==hw::ANALOG){adc_poll(i,d);d.wait=500;continue;}
#endif
    bool ok=true;
    if(!d.busy){d.wait=measure(c,d);d.busy=ok=d.wait>0;}
    else{d.busy=false;ok=fetch(i,c,d);d.wait=c.kind==hw::BH1750?5000:15000;}
    if(ok&&!d.busy)d.fails=0;
    if(!ok){
      if(d.fails<10)++d.fails;
      if(d.fails>=3){d.ok=false;for(int k=0;k<hw::values(c.kind);++k)ui.hw_value(i,k,hw::NA);}
      d.wait=d.fails>=3?15000:2000;
    }
    return;  // Höchstens ein Sensor je Durchlauf.
  }
}

inline void setup(esphome::panel_reader::Reader *reader){
#if defined(USE_ESP32_VARIANT_ESP32H2)
  ui.board=0;
#elif defined(USE_ESP32_VARIANT_ESP32)
  ui.board=1;
#elif defined(USE_ESP32_VARIANT_ESP32S3)
  ui.board=2;
#elif defined(USE_ESP32_VARIANT_ESP32C6)
  ui.board=3;
#else
#error "Unbekanntes Board"
#endif
  ui.hw_load();
  const u8 *p=ui.layout.pin;
  if(ui.has_reader())reader->place(p[hw::CS],p[hw::RST]);else reader->off();
  if(ui.has_pir())mode(p[hw::PIR],GPIO_MODE_INPUT);
  if(ui.has_audio()){
    uart_config_t u{};u.baud_rate=9600;u.data_bits=UART_DATA_8_BITS;u.parity=UART_PARITY_DISABLE;
    u.stop_bits=UART_STOP_BITS_1;u.flow_ctrl=UART_HW_FLOWCTRL_DISABLE;u.source_clk=UART_SCLK_DEFAULT;
    audio_up=uart_driver_install(AUDIO_UART,256,0,0,nullptr,0)==ESP_OK&&uart_param_config(AUDIO_UART,&u)==ESP_OK
      &&uart_set_pin(AUDIO_UART,p[hw::AUDIO],UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE)==ESP_OK;
    if(!audio_up)ESP_LOGW("panel.io","UART fuer den DFPlayer nicht verfuegbar");
  }
  ui.io.read=read;ui.io.write=write;ui.io.start=start;ui.io.poll=poll;
  if(ui.hw_active())start();
}
inline void audio(const u8 *f){if(audio_up)uart_write_bytes(AUDIO_UART,f,10);}
inline bool pir_on=false;inline u32 pir_at=0;
inline bool pir(u32 now){
  if(!ui.has_pir())return false;
  if(read(ui.layout.pin[hw::PIR])){pir_on=true;pir_at=now;}
  else if(pir_on&&now-pir_at>=1000)pir_on=false;
  return pir_on;
}
inline void tick(u32 now){if(ui.hw_due(now))esphome::App.safe_reboot();}
}
}
