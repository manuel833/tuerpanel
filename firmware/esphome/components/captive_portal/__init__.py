"""Einrichtungsseite des Türpanels. Ersetzt das captive_portal von ESPHome und lädt keinen Firmware-Upload."""
import esphome.codegen as cg
import esphome.config_validation as cv
import esphome.final_validate as fv
from esphome.components import network, web_server_base, web_server_idf, wifi
from esphome.components.web_server_base import CONF_WEB_SERVER_BASE_ID
from esphome.const import CONF_AP, CONF_ID, PLATFORM_ESP32
from esphome.core import coroutine_with_priority
from esphome.coroutine import CoroPriority

AUTO_LOAD = ["web_server_base", "socket"]
DEPENDENCIES = ["wifi"]
DOMAIN = "captive_portal"
Portal = cg.esphome_ns.namespace("captive_portal").class_("CaptivePortal", cg.Component)


def _plain_http(config):
    web_server_idf.require_plain_http(DOMAIN)
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema({
        cv.GenerateID(): cv.declare_id(Portal),
        cv.GenerateID(CONF_WEB_SERVER_BASE_ID): cv.use_id(web_server_base.WebServerBase),
    }).extend(cv.COMPONENT_SCHEMA),
    cv.only_on([PLATFORM_ESP32]),
    _plain_http,
    network.require_ipv4(DOMAIN),
)


def _final_validate(config):
    if CONF_AP not in fv.full_config.get().get("wifi", {}):
        raise cv.Invalid("captive_portal benötigt wifi.ap")
    web_server_base.consume_captive_dns_sockets(config, DOMAIN)


FINAL_VALIDATE_SCHEMA = _final_validate


@coroutine_with_priority(CoroPriority.CAPTIVE_PORTAL)
async def to_code(config):
    base = await cg.get_variable(config[CONF_WEB_SERVER_BASE_ID])
    var = cg.new_Pvariable(config[CONF_ID], base)
    await cg.register_component(var, config)
    cg.add_define("USE_CAPTIVE_PORTAL")
    wifi.request_wifi_scan_results_lock()
