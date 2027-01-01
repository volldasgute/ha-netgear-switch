"""Config flow for the Netgear Smart Switch integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .client import (
    AUTH_PROTOCOLS,
    PRIV_PROTOCOLS,
    NotASwitchError,
    SwitchAuthError,
    SwitchError,
)
from .const import (
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    CONF_SHOW_PANEL,
    CONF_SNMP_VERSION,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    VERSION_2C,
    VERSION_3,
)
from .coordinator import SwitchConfigEntry, async_create_client
from .model import SwitchInfo

_LOGGER = logging.getLogger(__name__)

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _select(options: list[str], key: str) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=options, translation_key=key))


STEP_V2C = vol.Schema({vol.Required(CONF_COMMUNITY): PASSWORD})
STEP_V3 = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(),
        vol.Required(CONF_AUTH_PROTOCOL, default="sha"): _select(
            list(AUTH_PROTOCOLS), "auth_protocol"
        ),
        vol.Required(CONF_AUTH_KEY): PASSWORD,
        vol.Required(CONF_PRIV_PROTOCOL, default="aes128"): _select(
            list(PRIV_PROTOCOLS), "priv_protocol"
        ),
        vol.Optional(CONF_PRIV_KEY): PASSWORD,
    }
)


class SwitchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: SwitchConfigEntry) -> SwitchOptionsFlow:
        """Return the options flow."""
        return SwitchOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address and the SNMP version."""
        if user_input is not None:
            self._data = {**user_input, CONF_PORT: int(user_input[CONF_PORT])}
            return await self._async_step_credentials()
        defaults: Mapping[str, Any] = {}
        if self.source == SOURCE_RECONFIGURE:
            defaults = self._get_reconfigure_entry().data
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST, default=defaults.get(CONF_HOST, vol.UNDEFINED)
                ): TextSelector(),
                vol.Required(
                    CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1, max=65535, step=1, mode=NumberSelectorMode.BOX
                    )
                ),
                vol.Required(
                    CONF_SNMP_VERSION,
                    default=defaults.get(CONF_SNMP_VERSION, VERSION_2C),
                ): _select([VERSION_2C, VERSION_3], "snmp_version"),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address or the credentials."""
        return await self.async_step_user()

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Ask for new credentials after the switch rejected the old ones."""
        self._data = {
            key: entry_data[key] for key in (CONF_HOST, CONF_PORT, CONF_SNMP_VERSION)
        }
        return await self._async_step_credentials()

    async def _async_step_credentials(self) -> ConfigFlowResult:
        if self._data[CONF_SNMP_VERSION] == VERSION_2C:
            return await self.async_step_v2c()
        return await self.async_step_v3()

    async def async_step_v2c(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the community."""
        return await self._async_handle(VERSION_2C, "v2c", STEP_V2C, user_input)

    async def async_step_v3(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the SNMPv3 user."""
        return await self._async_handle(VERSION_3, "v3", STEP_V3, user_input)

    async def _async_handle(
        self,
        version: str,
        step_id: str,
        schema: vol.Schema,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if version == VERSION_3:
                errors = _check_keys(user_input)
            if not errors:
                data = {**self._data, **user_input}
                info, error = await self._async_try(data)
                if info:
                    return await self._async_finish(data, info)
                errors["base"] = error
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def _async_try(self, data: dict[str, Any]) -> tuple[SwitchInfo | None, str]:
        """Connect once."""
        try:
            client = await async_create_client(self.hass, data)
            try:
                return await client.async_discover(), ""
            finally:
                client.close()
        except SwitchAuthError:
            return None, "invalid_auth"
        except NotASwitchError:
            return None, "no_ports"
        except SwitchError:
            return None, "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error")
            return None, "unknown"

    async def _async_finish(
        self, data: dict[str, Any], info: SwitchInfo
    ) -> ConfigFlowResult:
        if info.mac:
            await self.async_set_unique_id(info.mac)
        if self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE):
            entry = (
                self._get_reauth_entry()
                if self.source == SOURCE_REAUTH
                else self._get_reconfigure_entry()
            )
            if info.mac and entry.unique_id:
                self._abort_if_unique_id_mismatch(reason="wrong_device")
            return self.async_update_reload_and_abort(entry, data=data)
        if info.mac:
            self._abort_if_unique_id_configured()
        else:
            self._async_abort_entries_match({CONF_HOST: data[CONF_HOST]})
        return self.async_create_entry(title=info.name or info.model, data=data)


def _check_keys(user_input: dict[str, Any]) -> dict[str, str]:
    """SNMPv3 keys need at least eight characters."""
    errors: dict[str, str] = {}
    if len(user_input[CONF_AUTH_KEY]) < 8:
        errors[CONF_AUTH_KEY] = "key_too_short"
    if (
        user_input[CONF_PRIV_PROTOCOL] != "none"
        and len(user_input.get(CONF_PRIV_KEY, "")) < 8
    ):
        errors[CONF_PRIV_KEY] = "key_too_short"
    return errors


class SwitchOptionsFlow(OptionsFlowWithReload):
    """Change the polling interval and the panel."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_SHOW_PANEL: user_input[CONF_SHOW_PANEL],
                }
            )
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_SHOW_PANEL,
                    default=self.config_entry.options.get(CONF_SHOW_PANEL, True),
                ): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
