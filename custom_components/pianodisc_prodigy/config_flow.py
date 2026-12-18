"""Config flow for PianoDisc Prodigy II.

Three entry paths, all keyed on the Prodigy protocol device ID so the same physical unit
never gets added twice:

* ``async_step_user``  — manual IP (always available).
* ``async_step_mqtt``  — zero-config when the unit is already publishing
  ``PianoDisc-Prodigy/<deviceID>/ready`` (manifest "mqtt" key).
* ``async_step_dhcp``  — passive, on DHCP lease for ``prodigy2-*`` / ``pianodisc-*``.

``async_step_reconfigure`` lets the user set or correct the host IP afterwards — the
MQTT-discovered path has no IP, so the HTTP half (firmware, library, cold-start seed)
cannot compose until one is supplied.

The options flow links an optional dedicated power outlet and configures MIDI Show
Control channel entities.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.mqtt import MqttServiceInfo
import voluptuous as vol

from .const import (
    CONF_DEVICE_ID,
    CONF_MSC_CHANNELS,
    CONF_NETWORK_MAC,
    CONF_HIDE_POWER_SWITCH,
    CONF_POWER_SWITCH,
    DEFAULT_HIDE_POWER_SWITCH,
    DEFAULT_MSC_CHANNELS,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    MAX_MSC_CHANNELS,
    MQTT_PAYLOAD_OFFLINE,
    MQTT_TOPIC_ROOT,
)
from .power_outlet import async_release_outlet, hidden_outlet
from .transports.http import HttpTransport

_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_NAME): str,
    }
)

# Entities that can act as the piano's power outlet (a smart plug, relay, or a virtual
# toggle). Driven via the generic homeassistant.turn_on/off, which dispatches by domain.
_POWER_SWITCH_DOMAINS = ["switch", "input_boolean", "light"]


def _default_name(device_id: str) -> str:
    """A human default name. The per-unit ``device_name`` is the generic "Prodigy2",
    so we suffix the deviceID tail (e.g. "PianoDisc Prodigy II 6789AB")."""
    return f"{MANUFACTURER} {MODEL} {device_id[-6:]}"


class PianoDiscConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for PianoDisc Prodigy II."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._device_id: str | None = None
        self._network_mac: str | None = None
        self._name: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PianoDiscOptionsFlow:
        """Return the options flow (power outlet and show-control channels)."""
        return PianoDiscOptionsFlow()

    # -- manual ------------------------------------------------------------
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            try:
                device_id, name = await self._async_probe(host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or name,
                    data={
                        CONF_HOST: host,
                        CONF_DEVICE_ID: device_id,
                        CONF_NAME: user_input.get(CONF_NAME) or name,
                    },
                )
        return self.async_show_form(
            step_id="user", data_schema=_USER_SCHEMA, errors=errors
        )

    # -- MQTT discovery ----------------------------------------------------
    async def async_step_mqtt(
        self, discovery_info: MqttServiceInfo
    ) -> ConfigFlowResult:
        # topic = PianoDisc-Prodigy/<deviceID>/ready
        parts = discovery_info.topic.split("/")
        if len(parts) < 3 or parts[0] != MQTT_TOPIC_ROOT:
            return self.async_abort(reason="invalid_discovery_info")
        # The payload is the piano's readiness word (WARMING_UP, READY, NO_SD, FAULT)
        # or the OFFLINE last-will. Any readiness word means the piano is on the broker.
        payload = str(discovery_info.payload).strip().upper()
        if not payload or payload == MQTT_PAYLOAD_OFFLINE:
            return self.async_abort(reason="device_offline")
        device_id = parts[1]
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured()
        self._device_id = device_id
        self._name = _default_name(device_id)
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_discovery_confirm()

    # -- DHCP discovery ----------------------------------------------------
    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        network_mac = format_mac(discovery_info.macaddress)
        try:
            device_id, name = await self._async_probe(discovery_info.ip)
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: discovery_info.ip, CONF_NETWORK_MAC: network_mac}
        )
        self._host = discovery_info.ip
        self._device_id = device_id
        self._network_mac = network_mac
        self._name = discovery_info.hostname or name
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._device_id is not None
        if user_input is not None:
            return self.async_create_entry(
                title=self._name or self._device_id,
                data={
                    CONF_HOST: self._host or "",
                    CONF_DEVICE_ID: self._device_id,
                    CONF_NAME: self._name or self._device_id,
                    **(
                        {CONF_NETWORK_MAC: self._network_mac}
                        if self._network_mac is not None
                        else {}
                    ),
                },
            )
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={"name": self._name or self._device_id},
        )

    # -- reconfigure (set/correct the host IP) -----------------------------
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set or correct the device's IP.

        An MQTT-discovered entry has no host, so the HTTP half (firmware sensors,
        library browse, cold-start seed) cannot compose until one is supplied. The
        new IP is probed and must resolve to the *same* deviceID, so a typo can't
        point this entry at a different piano.
        """
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            try:
                device_id, _name = await self._async_probe(host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                if device_id != entry.unique_id:
                    errors["base"] = "wrong_device"
                else:
                    return self.async_update_reload_and_abort(
                        entry, data_updates={CONF_HOST: host}
                    )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST, "")): str}
            ),
            errors=errors,
            description_placeholders={"name": entry.title},
        )

    # -- helpers -----------------------------------------------------------
    async def _async_probe(self, host: str) -> tuple[str, str]:
        """Resolve ``(device_id, default_name)`` from a host over HTTP.

        ``GET /debugJson?type=request`` is the only HTTP source of the Prodigy protocol
        deviceID and both firmware versions. Never key on the
        editable ``device_name`` — it is the generic "Prodigy2" on ``/status.json``.
        """
        transport = HttpTransport(async_get_clientsession(self.hass), host)
        info = await transport.async_get_device_info()
        if not info:
            raise CannotConnect
        device_id = info["device_id"]
        return device_id, _default_name(device_id)


class PianoDiscOptionsFlow(OptionsFlowWithReload):
    """Configure a dedicated power outlet and MIDI Show Control channels.

    The selected entity becomes the piano's power authority: TURN_ON energizes it and
    waits for the piano to come online, TURN_OFF gracefully stops then de-energizes it,
    and its on/off state shows on the media_player. Empty disables power control.

    Home Assistant reloads the entry when the options change, so the coordinator
    re-reads them and the media_player recomputes its supported features.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            # An empty outlet removes the link; zero MSC channels is a deliberate
            # disable value and must survive instead of being filtered as falsy.
            data: dict[str, Any] = {
                CONF_MSC_CHANNELS: int(user_input[CONF_MSC_CHANNELS])
            }
            if user_input.get(CONF_POWER_SWITCH):
                data[CONF_POWER_SWITCH] = user_input[CONF_POWER_SWITCH]
                data[CONF_HIDE_POWER_SWITCH] = bool(
                    user_input.get(CONF_HIDE_POWER_SWITCH, DEFAULT_HIDE_POWER_SWITCH)
                )
            # Give back an outlet the new options no longer hide. Setup takes over the
            # new one, if any, when the entry reloads.
            previous = hidden_outlet(self.config_entry.options)
            if previous is not None and previous != hidden_outlet(data):
                async_release_outlet(self.hass, self.config_entry, previous)
            return self.async_create_entry(title="", data=data)

        current = self.config_entry.options.get(CONF_POWER_SWITCH)
        current_hide = bool(
            self.config_entry.options.get(
                CONF_HIDE_POWER_SWITCH, DEFAULT_HIDE_POWER_SWITCH
            )
        )
        current_msc = int(
            self.config_entry.options.get(CONF_MSC_CHANNELS, DEFAULT_MSC_CHANNELS)
        )
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_POWER_SWITCH,
                    description={"suggested_value": current},
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=_POWER_SWITCH_DOMAINS)
                ),
                vol.Required(
                    CONF_HIDE_POWER_SWITCH, default=current_hide
                ): selector.BooleanSelector(),
                vol.Required(CONF_MSC_CHANNELS, default=current_msc): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0,
                        max=MAX_MSC_CHANNELS,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)


class CannotConnect(Exception):
    """Raised when a host cannot be reached during probing."""
