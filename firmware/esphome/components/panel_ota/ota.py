"""Nimmt Firmware-Updates über die verschlüsselte Verbindung zur Integration an."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components.ota import BASE_OTA_SCHEMA, OTAComponent, ota_to_code
from esphome.const import CONF_ID, CONF_MODEL, CONF_VERSION

DEPENDENCIES = ["panel_link"]
AUTO_LOAD = ["sha256"]
PanelOTA = cg.esphome_ns.namespace("panel_ota").class_("PanelOTA", OTAComponent)
CONFIG_SCHEMA = cv.Schema({
    cv.GenerateID(): cv.declare_id(PanelOTA),
    cv.Required(CONF_MODEL): cv.string_strict,
    cv.Required(CONF_VERSION): cv.string_strict,
}).extend(BASE_OTA_SCHEMA).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    # Die Kennung steht im Abbild. Gerät und Integration prüfen damit, ob ein Update passt.
    marker = f"TUERPANEL-FW:{config[CONF_MODEL]}:{config[CONF_VERSION]};"
    var = cg.new_Pvariable(config[CONF_ID], marker, len(f"TUERPANEL-FW:{config[CONF_MODEL]}:"))
    await ota_to_code(var, config)
    await cg.register_component(var, config)
