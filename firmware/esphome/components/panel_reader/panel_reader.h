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
  int cs_no_=0, rst_no_=0;
  bool off_=false;
  void failed() {
    ESP_LOGW("panel.rfid","SPI FEHLER. 3V3, GND, SDA/CS=%d, RST=%d, SCK, MOSI und MISO pruefen. Neuer Test in 5 s.",cs_no_,rst_no_);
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
  // Vor setup() aufrufen.
  void place(int cs, int rst) {
    cs_no_=cs; rst_no_=rst;
    static_cast<InternalGPIOPin*>(cs_)->set_pin(gpio_num_t(cs));
    static_cast<InternalGPIOPin*>(reset_pin_)->set_pin(gpio_num_t(rst));
  }
  void off() { off_=true; }
  void setup() override {
    if(off_){this->disable_loop();return;}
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
    if(off_)return;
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
