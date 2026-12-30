"""Terminal finden und koppeln. Die Konfiguration erfolgt im Türpanel-Panel."""

import asyncio
import re

import probatio

from homeassistant.components import zeroconf
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import i18n, link
from .registry import DOMAIN, WIFI_PREFIX, supported_devices, wifi_id

MANUAL = "manual"
FOUND = f"{DOMAIN}_found"  # Kennung -> (Adresse, Port) der im Netz gefundenen Geräte


def title(device_id):
    return f"Türpanel {device_id[-6:].upper()}"


def parse_address(text):
    text = text.strip()
    host, sep, port = text.rpartition(":")
    if sep and ":" not in host and port.isdigit() and 0 < int(port) < 65536:
        return host, int(port)
    return text, link.PORT


class PanelFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self.host, self.port, self.device_id = "", link.PORT, ""
        self.session = None
        self.pending = None  # gekoppelt, aber noch ohne Hotspot-Passwort
        self.fresh = False

    @callback
    def async_remove(self):
        self._close()
        if d := self.pending:
            self.pending = None
            if self.source == SOURCE_REAUTH:
                # Der neue Schlüssel bleibt erhalten, nach dem Passwort fragt die Verwaltung.
                entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
                if entry:
                    self.hass.config_entries.async_update_entry(entry, data=d)
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
            elif self.fresh:
                # Abgebrochene Einrichtung: Das Gerät wartet wieder auf eine Kopplung.
                self.hass.async_create_background_task(
                    link.unpair(d["host"], d["port"], d["id"], bytes.fromhex(d["key"])), "Türpanel: Kopplung aufheben")

    def _close(self):
        if self.session:
            self.session.close()
            self.session = None

    def _uid(self, device_id):
        # Ältere Einträge behalten ihre Kennung, damit ihre Entitäten erhalten bleiben.
        return next((e.unique_id for e in self._async_current_entries(include_ignore=True)
                     if wifi_id(e.unique_id) == device_id), WIFI_PREFIX + device_id)

    # ---- Auswahl ----
    async def async_step_user(self, user_input=None):
        known = {entry.unique_id for entry in self._async_current_entries(include_ignore=False)}
        devices = {k: d for k, d in supported_devices(self.hass) if k not in known}
        known = {wifi_id(k) for k in known}
        found = {k: v for k, v in self.hass.data.get(FOUND, {}).items() if k not in known}
        if user_input is None and not devices and not found:
            found = await self._search(known)
            if not found:
                return await self.async_step_manual()
        if user_input is not None:
            choice = user_input["terminal"]
            if choice == MANUAL:
                return await self.async_step_manual()
            if choice in devices:
                await self.async_set_unique_id(choice)
                self._abort_if_unique_id_configured()
                device = devices[choice]
                return self.async_create_entry(title=device.name_by_user or device.name or "Türpanel", data={})
            if choice in found:
                self.device_id, (self.host, self.port) = choice, found[choice]
                await self.async_set_unique_id(self._uid(choice), raise_on_progress=False)
                self._abort_if_unique_id_configured()
                return await self.async_step_pair({})
            return self.async_abort(reason="no_device")
        choices = {k: f"{d.name_by_user or d.name} ({k.removeprefix('zigbee2mqtt_')})" for k, d in devices.items()}
        choices |= {k: f"{title(k)} ({host})" for k, (host, _) in found.items()}
        choices[MANUAL] = "Enter IP address" if i18n.english(self.hass.config.language) else "IP-Adresse eingeben"
        return self.async_show_form(step_id="user", data_schema=probatio.Schema({
            probatio.Required("terminal", default=next(iter(choices))): probatio.In(choices)}))

    async def _search(self, known):
        """Sucht kurz im Netz, falls Home Assistant die Geräte noch nicht gemeldet hat."""
        from zeroconf import ServiceStateChange
        from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

        names = set()

        def seen(zeroconf, service_type, name, state_change):
            if state_change is ServiceStateChange.Added:
                names.add(name)

        aiozc = await zeroconf.async_get_async_instance(self.hass)
        browser = AsyncServiceBrowser(aiozc.zeroconf, [link.SERVICE], handlers=[seen])
        try:
            await asyncio.sleep(1.5)
        finally:
            await browser.async_cancel()
        found = self.hass.data.setdefault(FOUND, {})
        for name in names:
            info = AsyncServiceInfo(link.SERVICE, name)
            if await info.async_request(aiozc.zeroconf, 1500) and info.addresses:
                device_id = (info.decoded_properties.get("id") or "").lower()
                if re.fullmatch(r"[0-9a-f]{12}", device_id):
                    found[device_id] = (info.parsed_addresses()[0], info.port or link.PORT)
        return {k: v for k, v in found.items() if k not in known}

    async def async_step_zeroconf(self, discovery_info):
        device_id = str(discovery_info.properties.get("id") or "").lower()
        if not re.fullmatch(r"[0-9a-f]{12}", device_id):
            return self.async_abort(reason="no_device")
        host = next((str(a) for a in discovery_info.ip_addresses if a.version == 4), discovery_info.host)
        port = discovery_info.port or link.PORT
        self.hass.data.setdefault(FOUND, {})[device_id] = (host, port)
        entry = await self.async_set_unique_id(self._uid(device_id), raise_on_progress=False)
        if entry and entry.data.get("key") and (entry.data["host"], entry.data["port"]) != (host, port):
            # Die neue Adresse gilt erst, wenn das Gerät dort den Schlüssel kennt.
            try:
                async with link.session(host, port, device_id) as s:
                    await s.resume(bytes.fromhex(entry.data["key"]))
            except (link.Lost, link.Denied):
                pass
            else:
                self.hass.config_entries.async_update_entry(entry, data={**entry.data, "host": host, "port": port})
                if terminal := getattr(entry, "runtime_data", None):
                    terminal.wifi.move(host, port)
        self._abort_if_unique_id_configured()
        await self.async_set_unique_id(self._uid(device_id))
        self.device_id, self.host, self.port = device_id, host, port
        self.context["title_placeholders"] = {"name": title(device_id)}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return await self.async_step_pair({})
        return self.async_show_form(step_id="confirm", description_placeholders={"name": title(self.device_id)})

    async def async_step_manual(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.host, self.port = parse_address(user_input["host"])
            try:
                async with link.session(self.host, self.port) as s:
                    device_id = s.id
            except link.Lost:
                errors["base"] = "cannot_connect"
            else:
                if self.source == SOURCE_REAUTH:
                    if device_id != wifi_id(self._get_reauth_entry().unique_id):
                        return self.async_abort(reason="wrong_device")
                else:
                    await self.async_set_unique_id(self._uid(device_id), raise_on_progress=False)
                    self._abort_if_unique_id_configured()
                self.device_id = device_id
                return await self.async_step_pair({})
        return self.async_show_form(step_id="manual", errors=errors, data_schema=probatio.Schema({
            probatio.Required("host", default=self.host or probatio.UNDEFINED): str}))

    # ---- Erneut koppeln ----
    async def async_step_reauth(self, entry_data):
        if not entry_data.get("id"):
            return await self.async_step_manual()
        self.device_id, self.host, self.port = entry_data["id"], entry_data["host"], entry_data["port"]
        self.host, self.port = self.hass.data.get(FOUND, {}).get(self.device_id, (self.host, self.port))
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        if user_input is not None:
            return await self.async_step_pair({})
        return self.async_show_form(step_id="reauth_confirm",
                                    description_placeholders={"name": self._get_reauth_entry().title})

    # ---- Kopplung ----
    async def _begin(self):
        """Fordert einen neuen Code an. Liefert einen Fehler oder None."""
        self._close()
        try:
            self.session = await link.Session.open(self.host, self.port)
            if self.session.id != self.device_id:
                raise link.Denied("other")
            await self.session.begin_pairing()
        except link.Lost:
            self._close()
            return "cannot_connect"
        except link.Denied as err:
            self._close()
            return str(err) if str(err) in ("closed", "wait", "busy") else "cannot_connect"
        return None

    async def async_step_pair(self, user_input=None):
        errors = {}
        if user_input is not None:
            error = await self._begin()
            if not error:
                return self._code_form()
            errors["base"] = error
        return self.async_show_form(step_id="pair", errors=errors, data_schema=probatio.Schema({}))

    def _code_form(self, error=None):
        return self.async_show_form(step_id="code", errors={"base": error} if error else {},
                                    data_schema=probatio.Schema({probatio.Required("code"): str}))

    async def async_step_code(self, user_input=None):
        if user_input is None:
            return self._code_form()
        code = re.sub(r"[\s-]", "", user_input["code"])
        if not re.fullmatch(r"[0-9]{6}", code):
            return self._code_form("format")
        error = "expired"
        if self.session and not self.session.closed:
            try:
                key = await self.session.finish_pairing(int(code))
            except link.Denied:
                error = "wrong"
            except link.Lost:
                pass
            else:
                data = {"host": self.host, "port": self.port, "id": self.device_id,
                        "model": self.session.model, "key": key.hex()}
                self.fresh = not self.session.paired
                known = self.session.state.get("hotspot")
                self._close()
                if self.source == SOURCE_REAUTH:
                    if known:
                        return self._finish(data)
                    if old := self._get_reauth_entry().data.get("hotspot"):
                        return self._finish({**data, "hotspot": old})
                self.pending = data
                return await self.async_step_hotspot()
        # Jeder Versuch braucht einen neuen Code.
        self._close()
        await asyncio.sleep(0.2)
        if failed := await self._begin():
            return self.async_show_form(step_id="pair", errors={"base": failed}, data_schema=probatio.Schema({}))
        return self._code_form(error)

    def _finish(self, data):
        self.pending = None
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data=data)
        return self.async_create_entry(title=title(self.device_id), data=data)

    # ---- Passwort für das Einrichtungs-WLAN ----
    async def async_step_hotspot(self, user_input=None):
        errors = {}
        if user_input is not None:
            password = user_input.get("password", "")
            if problem := link.hotspot_problem(password):
                errors["password"] = f"hotspot_{problem}"
            elif password != user_input.get("repeat", ""):
                errors["repeat"] = "hotspot_repeat"
            else:
                d = dict(self.pending)
                if not await link.store_hotspot(d["host"], d["port"], d["id"], bytes.fromhex(d["key"]), password):
                    # Wird nachgereicht, sobald das Gerät erreichbar ist und eine passende Firmware hat.
                    d["hotspot"] = password
                return self._finish(d)
        secret = selector.TextSelector(selector.TextSelectorConfig(
            type=selector.TextSelectorType.PASSWORD, autocomplete="new-password"))
        return self.async_show_form(step_id="hotspot", errors=errors, data_schema=probatio.Schema({
            probatio.Required("password"): secret, probatio.Required("repeat"): secret}))
