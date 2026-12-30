"""Verschlüsselte Direktverbindung zwischen Gerät und Türpanel-Integration."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import socket
from esphome.const import CONF_ID, CONF_MODEL, CONF_PORT, CONF_VERSION

DEPENDENCIES = ["network"]
AUTO_LOAD = ["socket", "noise"]
Link = cg.esphome_ns.namespace("panel_link").class_("PanelLink", cg.Component)
CONFIG_SCHEMA = cv.All(
    cv.Schema({
        cv.GenerateID(): cv.declare_id(Link),
        cv.Required(CONF_MODEL): cv.string_strict,
        cv.Required(CONF_VERSION): cv.string_strict,
        cv.Optional(CONF_PORT, default=47810): cv.port,
    }).extend(cv.COMPONENT_SCHEMA),
    socket.consume_sockets(1, "panel_link", socket.SocketType.TCP_LISTEN),
    socket.consume_sockets(2, "panel_link"),
)


async def to_code(config):
    socket.require_tcp_listener()
    var = cg.new_Pvariable(config[CONF_ID], f"{config[CONF_MODEL]};{config[CONF_VERSION]}")
    cg.add(var.set_port(config[CONF_PORT]))
    await cg.register_component(var, config)
