#pragma once
#include "esphome/components/rc522/rc522.h"
#include "esphome/components/spi/spi.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome::panel_reader {
// Register addresses in ESPHome's PcdRegister are already shifted left.
// MFRC522 data sheet 8.1.2. Keep the ESPHome tag parser and callbacks.
class Reader final : public rc522::RC522,
                     public spi::SPIDevice<spi::BIT_ORDER_MSB_FIRST,spi::CLOCK_POLARITY_LOW,
                                           spi::CLOCK_PHASE_LEADING,spi::DATA_RATE_1MHZ> {
  enum Phase {START, PULSE, CHECK, READY, FAILED};
  Phase phase_=START;
  uint32_t since_=0;
  uint8_t version_=0;
  void failed() {
#ifdef USE_ESP32_VARIANT_ESP32H2
    ESP_LOGW("panel.rfid","SPI FEHLER. 3V3, GND, SDA/CS=11, RST=12, SCK=4, MOSI=5, MISO=0 pruefen. Neuer Test in 5 s.");
#else
    ESP_LOGW("panel.rfid","SPI FEHLER. 3V3, GND, SDA/CS, RST, SCK, MOSI und MISO pruefen. Neuer Test in 5 s.");
#endif
    since_=millis();
    phase_=FAILED;
  }
  bool probe() {
    uint8_t a=pcd_read_register(VERSION_REG), b=pcd_read_register(VERSION_REG), c=pcd_read_register(VERSION_REG);
    ESP_LOGI("panel.rfid","VersionReg = %02X / %02X / %02X",a,b,c);
    if(a==0 || a==255 || a!=b || a!=c) return false;
    version_=a;
    // The following two patterns only touch the reader timer while idle.
    // initialize_() immediately replaces them with the standard timeout.
    pcd_write_register(T_RELOAD_REG_L,0xA5);
    uint8_t p=pcd_read_register(T_RELOAD_REG_L);
    pcd_write_register(T_RELOAD_REG_L,0x5A);
    uint8_t q=pcd_read_register(T_RELOAD_REG_L);
    ESP_LOGI("panel.rfid","Registertest A5 / 5A -> %02X / %02X",p,q);
    return p==0xA5 && q==0x5A;
  }
 public:
  bool bus_ok() const { return phase_==READY && error_counter_==0; }
  void setup() override {
    // The stock RC522 also invokes setup() from inside await_transceive_.
    // Only register once and restart on the next loop, after it returns.
    if(phase_==START){
      this->spi_setup();
      reset_pin_->setup();
      reset_pin_->pin_mode(gpio::FLAG_OUTPUT);
    }
    phase_=PULSE;
  }
  void loop() override {
    const uint32_t now=millis();
    if(phase_==FAILED && now-since_>=5000) phase_=PULSE;
    if(phase_==PULSE) {
      reset_pin_->digital_write(false);
      delayMicroseconds(30);
      reset_pin_->digital_write(true);
      reset_timeout_=millis();
      reset_count_=error_counter_=uid_idx_=0;
      awaiting_comm_=false;
      state_=STATE_SETUP;
      phase_=CHECK;
    } else if(phase_==CHECK && now-reset_timeout_>=100) {
      if(!probe()){failed();return;}
      this->initialize_();
      if(state_!=STATE_INIT || pcd_read_register(T_RELOAD_REG_L)!=0xE8 || pcd_read_register(T_MODE_REG)!=0x80) {
        failed();return;
      }
      phase_=READY;
      ESP_LOGI("panel.rfid","SPI OK, 1 MHz. Karte einzeln vorhalten.");
    } else if(phase_==READY) {
      rc522::RC522::loop();
    }
  }
  void update() override {
    if(phase_!=READY || state_!=STATE_INIT) return;
    if(pcd_read_register(VERSION_REG)!=version_ || pcd_read_register(T_RELOAD_REG_L)!=0xE8) {
      failed();return;
    }
    rc522::RC522::update();
  }
 protected:
  uint8_t pcd_read_register(PcdRegister r) override {return this->read_register(uint8_t(0x80|r));}
  void pcd_write_register(PcdRegister r,uint8_t v) override {this->write_register(uint8_t(r),v);}
  void pcd_write_register(PcdRegister r,uint8_t len,uint8_t *src) override {this->write_registers(uint8_t(r),src,len);}
  void pcd_read_register(PcdRegister r,uint8_t len,uint8_t *dst,uint8_t align) override {
    if(!len || align>7) return;
    const uint8_t addr=0x80|r;
    this->enable();
    this->write_byte(addr);
    for(unsigned i=0;i<len;++i){
      uint8_t next=this->transfer_byte(i+1<len?addr:0);
      if(!i && align){
        unsigned keep=(1u<<align)-1;
        next=(next&~keep)|(dst[0]&keep);
      }
      dst[i]=next;
    }
    this->disable();
  }
};
}
