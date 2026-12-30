"""Find supported Zigbee2MQTT devices and resolve their registered entities."""

from homeassistant.helpers import device_registry as dr, entity_registry as er

DOMAIN = "tuerpanel"
WIFI_PREFIX = "wifi_"
LEGACY_PREFIX = "esphome_"  # bis 0.11.0 über die ESPHome-Integration
PORTS = {
    "scan": ("sensor", "Kartenanfrage", "analog_input"),
    "reply": ("number", "Terminalantwort", "analog_output"),
    "bell": ("binary_sensor", "Klingel", None),
    "light1": ("switch", "Aussenlicht 1", None),
    "light2": ("switch", "Aussenlicht 2", None),
    "light3": ("switch", "Aussenlicht 3", None),
    "ring": ("number", "Klingeldauer", "analog_output_20"),
    "dim": ("number", "Abdunkelzeit", "analog_output_21"),
}


def is_wifi(external_id):
    return (external_id or "").startswith((WIFI_PREFIX, LEGACY_PREFIX))


def supported_devices(hass):
    for device in dr.async_get(hass).devices:
        if (device.model_id or "").lower() not in ("tuerpanel",):
            continue
        for platform, external_id in device.identifiers:
            if platform == "mqtt" and external_id.startswith("zigbee2mqtt_"):
                yield external_id, device
                break


def resolve_ports(hass, device):
    entries = er.async_entries_for_device(er.async_get(hass), device.id)
    ports = {}
    for key, (domain, name, suffix) in PORTS.items():
        candidates = [
            entry for entry in entries
            if entry.platform == "mqtt" and entry.domain == domain and not entry.disabled
        ]
        exact = [entry for entry in candidates if entry.original_name == name]
        matching = exact or [
            entry for entry in candidates
            if suffix and entry.unique_id.endswith(f"_{suffix}_zigbee2mqtt")
        ]
        if len(matching) == 1:
            ports[key] = matching[0].entity_id
    return ports


def own_ports(hass, unique_id):
    """Eigene Schalter eines direkt verbundenen Geräts."""
    registry = er.async_get(hass)
    found = {f"light{i}": registry.async_get_entity_id("switch", DOMAIN, f"{unique_id}_light{i}") for i in (1, 2, 3)}
    return {k: v for k, v in found.items() if v}


def wifi_id(unique_id):
    """Kennung des Geräts aus der Kennung des Eintrags."""
    return (unique_id or "").removeprefix(WIFI_PREFIX).removeprefix(LEGACY_PREFIX).replace(":", "")
