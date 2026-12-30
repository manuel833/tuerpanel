"""Sucht auf GitHub nach neuer Firmware und lädt sie herunter."""

import asyncio
import hashlib
import json
import logging
import time

import aiohttp

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import protocol as P
from .registry import DOMAIN

_LOGGER = logging.getLogger(__name__)
REPO = "manuel833/tuerpanel"
BASE = f"https://github.com/{REPO}/releases"
LATEST = f"{BASE}/latest/download/updates.json"
EVERY = 6 * 3600  # Sekunden zwischen zwei Suchen
RETRY = 1800  # Abstand nach einer fehlgeschlagenen Suche
FRESH = 60  # so lange teilen sich mehrere Geräte ein Ergebnis
ERRORS = (aiohttp.ClientError, TimeoutError, ValueError)


async def _get(hass, url, limit, timeout=20):
    async with asyncio.timeout(timeout), async_get_clientsession(hass).get(url) as resp:
        resp.raise_for_status()
        data = bytearray()
        async for chunk in resp.content.iter_chunked(65536):
            data += chunk
            if len(data) > limit:
                raise ValueError("size")
        return bytes(data)


async def latest(hass, force=False):
    """Neuestes Release oder None, wenn die Suche fehlschlug."""
    cache = hass.data.setdefault(f"{DOMAIN}_releases", {"lock": asyncio.Lock(), "at": 0.0, "found": None})
    async with cache["lock"]:
        age = time.monotonic() - cache["at"]
        if cache["found"] and age < (FRESH if force else EVERY - 300):
            return cache["found"]
        try:
            cache["found"] = P.parse_release(json.loads(await _get(hass, LATEST, 65536)))
            cache["at"] = time.monotonic()
        except ERRORS as err:
            _LOGGER.debug("Türpanel: Suche nach Updates fehlgeschlagen (%s)", err)
            return None
        return cache["found"]


def notes(version):
    return f"{BASE}/tag/v{version}"


async def download(hass, offer, model):
    data = await _get(hass, f"{BASE}/download/v{offer['version']}/{offer['file']}", offer["size"], 120)
    if (len(data) != offer["size"] or hashlib.sha256(data).hexdigest() != offer["sha256"]
            or P.firmware_info(data) != (model, offer["version"])):
        raise ValueError("checksum")
    return data
