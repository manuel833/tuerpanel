"""Übersetzt Meldungen der Integration. Die Tabelle teilt sie sich mit dem Verwaltungspanel."""

import json
import re
from pathlib import Path

TABLE = json.loads((Path(__file__).parent / "frontend/messages_en.json").read_text(encoding="utf-8"))
_PATTERNS = [(re.compile(re.escape(k).replace(r"\{\}", "(.+?)")), v) for k, v in TABLE.items() if "{}" in k]


def english(language):
    return bool(language) and not language.lower().startswith("de")


def translate(text, language):
    if not text or not english(language):
        return text
    if text in TABLE:
        return TABLE[text]
    for pattern, out in _PATTERNS:
        if m := pattern.fullmatch(text):
            parts = iter(TABLE.get(g, g) for g in m.groups())
            return re.sub(r"\{\}", lambda _: next(parts), out)
    return text


LANGUAGE = "de"


def _localized(base):
    class Localized(base):
        def __init__(self, message):
            super().__init__(translate(str(message), LANGUAGE))
    Localized.__name__ = base.__name__
    return Localized


try:
    from homeassistant import exceptions as _ha
except ImportError:  # Tests ohne Home Assistant
    pass
else:
    HomeAssistantError = _localized(_ha.HomeAssistantError)
    ServiceValidationError = _localized(_ha.ServiceValidationError)
