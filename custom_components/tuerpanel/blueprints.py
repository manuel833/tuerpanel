"""Stellt die mitgelieferten Vorlagen für Automationen bereit."""

import hashlib
import logging
from pathlib import Path

from homeassistant.helpers.storage import Store

from .i18n import english
from .registry import DOMAIN

_LOGGER = logging.getLogger(__name__)
SOURCE = Path(__file__).parent / "blueprints"
NAMES = {
    "reply_from_phone": "Vom Handy auf das Klingeln antworten",
    "auto_decline": "Bei Abwesenheit automatisch absagen",
    "speaker_bell": "Klingeln auf Lautsprechern mit Ruhezeit",
    "quiet_hours": "Klingel am Gerät nachts leiser stellen",
    "day_night": "Farbschema für Tag und Nacht",
    "limited_access": "Einmal- oder Besucherzutritt freigeben",
    "presence": "Nach dem Zutritt Anwesenheit setzen",
    "repeated_denials": "Warnung bei mehreren verweigerten Zutritten",
    "offline_alert": "Warnung bei Verbindungsabbruch",
    "access_rule": "Zutritt an eine Bedingung knüpfen",
}
NAMES_EN = {
    "reply_from_phone": "Answer the doorbell from your phone",
    "auto_decline": "Decline automatically when away",
    "speaker_bell": "Ring on speakers with quiet hours",
    "quiet_hours": "Lower the doorbell volume at night",
    "day_night": "Color scheme for day and night",
    "limited_access": "Grant one-time or visitor access",
    "presence": "Set presence after access",
    "repeated_denials": "Alert on repeated access denials",
    "offline_alert": "Alert when disconnected",
    "access_rule": "Tie access to a condition",
}
KEY = f"{DOMAIN}_blueprints"


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _install(folder, known, source=SOURCE):
    """Kopiert neue Vorlagen. Selbst geänderte oder gelöschte Vorlagen bleiben unangetastet."""
    target = folder / DOMAIN
    known = dict(known)
    for src in sorted(source.glob("*.yaml")):
        data, dst = src.read_bytes(), target / src.name
        new, old = _hash(data), known.get(src.name)
        if new == old:
            continue
        if dst.exists():
            if _hash(dst.read_bytes()) not in (old, new):
                continue
        elif old:
            continue
        target.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        known[src.name] = new
    return known, [n for n in NAMES if (target / f"{n}.yaml").exists()]


async def install(hass):
    folder = Path(hass.config.path("blueprints", "automation"))
    try:
        manager = None
        if "automation" in hass.config.components:
            from homeassistant.components.automation.helpers import async_get_blueprints
            manager = async_get_blueprints(hass)
            await manager.async_populate()
        elif not await hass.async_add_executor_job(folder.exists):
            return  # Sonst würde Home Assistant seine eigenen Beispiele nicht anlegen.
        store = Store(hass, 1, KEY)
        known = await store.async_load() or {}
        en = english(hass.config.language)
        now, present = await hass.async_add_executor_job(_install, folder, known, SOURCE / "en" if en else SOURCE)
        if now != known:
            await store.async_save(now)
            if manager:
                await manager.async_reset_cache()
        hass.data[KEY] = [{"path": f"{DOMAIN}/{n}.yaml", "name": (NAMES_EN if en else NAMES)[n]} for n in present]
    except Exception:  # noqa: BLE001 - ohne Vorlagen läuft das Türpanel weiter
        _LOGGER.exception("Türpanel: Vorlagen für Automationen konnten nicht bereitgestellt werden")


def available(hass):
    return hass.data.get(KEY, [])
