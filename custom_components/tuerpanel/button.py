"""Klingelantworten und Anlernen."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory

from . import protocol as P
from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    terminal = entry.runtime_data
    actions = [(P.CMD_COMING, "coming"), (P.CMD_DECLINE, "decline"), (0, "sync")]
    actions.extend((P.CMD_REPLY + k, f"reply{k + 1}") for k in range(P.REPLIES))
    actions.extend((P.CMD_ENROLL + slot, f"enroll_{slot}") for slot in range(1, 7))
    actions.extend((P.CMD_PIN + slot, f"pin_{slot}") for slot in range(1, 7))
    async_add_entities(PanelButton(terminal, value, key) for value, key in actions)


class PanelButton(LiveEntity, ButtonEntity):
    def __init__(self, terminal, value, key):
        super().__init__(terminal, key)
        self._value = value
        self._attr_translation_key = key
        if value not in (P.CMD_COMING, P.CMD_DECLINE) and not key.startswith("reply"):
            self._attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self):
        if P.CMD_REPLY <= self._value < P.CMD_REPLY + P.REPLIES:
            return self.terminal.connected and self._value in self.terminal.replies()
        return not self._value or self.terminal.connected

    async def async_press(self):
        if self._value:
            await self.terminal.send_command(self._value)
        else:
            self.terminal.reconnect()
