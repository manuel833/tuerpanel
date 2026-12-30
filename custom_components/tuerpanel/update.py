"""Firmware-Update für das WLAN-Modell."""

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature

from . import protocol as P
from . import releases
from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    terminal = entry.runtime_data
    if terminal.wifi:
        async_add_entities([FirmwareUpdate(terminal)])


class FirmwareUpdate(LiveEntity, UpdateEntity):
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS
    _attr_title = "Türpanel"

    def __init__(self, terminal):
        super().__init__(terminal, "firmware_update")

    @property
    def available(self):
        return self.terminal.updating or self.terminal.wifi.available

    @property
    def installed_version(self):
        return self.terminal.installed() or None

    @property
    def latest_version(self):
        offer = (self.terminal.offer or {}).get("version")
        return offer if P.newer(offer, self.installed_version) else self.installed_version

    @property
    def release_url(self):
        offer = self.terminal.offer or {}
        return releases.notes(offer["version"]) if offer.get("remote") and P.newer(offer["version"], self.installed_version) else None

    @property
    def in_progress(self):
        return self.terminal.updating

    @property
    def update_percentage(self):
        return self.terminal.update["progress"] if self.terminal.updating else None

    async def async_install(self, version, backup, **kwargs):
        await self.terminal.install_update(wait=True)
