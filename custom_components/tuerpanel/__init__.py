"""Türpanel: Einrichtung und Verwaltungspanel."""

import asyncio
import hashlib
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import api, blueprints, i18n, link, services
from .registry import DOMAIN, is_wifi, supported_devices
from .terminal import Terminal

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.EVENT, Platform.LIGHT, Platform.NUMBER, Platform.SELECT, Platform.SENSOR, Platform.SWITCH]


def platforms(entry):
    return [*PLATFORMS, Platform.UPDATE] if is_wifi(entry.unique_id) else PLATFORMS


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
FRONTEND = Path(__file__).parent / "frontend"


async def async_setup(hass, config):
    i18n.LANGUAGE = hass.config.language
    api.register(hass)

    services.register(hass)
    async_at_started(hass, blueprints.install)
    await hass.http.async_register_static_paths([StaticPathConfig(f"/{DOMAIN}_static", str(FRONTEND), False)])
    return True


async def async_setup_entry(hass, entry):
    device = None
    if is_wifi(entry.unique_id):
        if not entry.data.get("key"):
            raise ConfigEntryAuthFailed("Das Gerät muss gekoppelt werden")
    else:
        device = dict(supported_devices(hass)).get(entry.unique_id)
        if device is None:
            raise ConfigEntryNotReady("Das zugehörige Gerät wurde nicht gefunden")
    i18n.LANGUAGE = hass.config.language
    terminal = Terminal(hass, entry, device)
    entry.runtime_data = terminal
    await terminal.start()
    try:
        await hass.config_entries.async_forward_entry_setups(entry, platforms(entry))
    except Exception:
        await terminal.close()
        raise
    # Mehrere Geräte starten gleichzeitig, das Panel wird aber nur einmal angelegt.
    async with hass.data.setdefault(f"{DOMAIN}_panel_lock", asyncio.Lock()):
        if DOMAIN not in hass.data.get(frontend.DATA_PANELS, {}):
            digest = await hass.async_add_executor_job(
                lambda: hashlib.sha256(b"".join((FRONTEND / f).read_bytes() for f in ("panel.js", "preview.wasm", "preview-small.wasm", "en.json", "messages_en.json"))).hexdigest()[:10])
            await panel_custom.async_register_panel(
                hass, frontend_url_path=DOMAIN, webcomponent_name="tuerpanel-panel",
                sidebar_title="Türpanel", sidebar_icon="mdi:doorbell-video",
                module_url=f"/{DOMAIN}_static/panel.js?v={digest}",
                require_admin=True, config_panel_domain=DOMAIN)
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, platforms(entry)):
        return False
    await entry.runtime_data.close()
    if not [e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id]:
        frontend.async_remove_panel(hass, DOMAIN, warn_if_unknown=False)
    return True


async def async_remove_entry(hass, entry):
    if is_wifi(entry.unique_id) and (d := entry.data).get("key"):
        # Gibt das Gerät für eine neue Kopplung frei.
        await link.unpair(d["host"], d["port"], d["id"], bytes.fromhex(d["key"]))
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
