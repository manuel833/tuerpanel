"""Robust transport for the ESPHome RC522 state machine."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import rc522, spi
from esphome.components.esp32 import include_builtin_idf_component
from esphome.const import CONF_ID, CONF_RESET_PIN

DEPENDENCIES = ["spi"]
AUTO_LOAD = ["rc522"]
Reader = cg.esphome_ns.namespace("panel_reader").class_("Reader", rc522.RC522, spi.SPIDevice)
CONFIG_SCHEMA = cv.All(
    rc522.RC522_SCHEMA.extend({cv.GenerateID(): cv.declare_id(Reader)})
    .extend(spi.spi_device_schema(cs_pin_required=True)),
    cv.has_at_least_one_key(CONF_RESET_PIN),
)
FINAL_VALIDATE_SCHEMA = spi.final_validate_device_schema("panel_reader", require_mosi=True, require_miso=True)

async def to_code(config):
    # Treiber für die einstellbaren Bauteile in panel_io.h.
    for name in ("esp_adc", "esp_driver_ledc", "esp_driver_rmt"):
        include_builtin_idf_component(name)
    reader = cg.new_Pvariable(config[CONF_ID])
    await rc522.setup_rc522(reader, config)
    await spi.register_spi_device(reader, config)
