"""Diagnostics download. Leaves out everything that identifies the network."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import CONF_AUTH_KEY, CONF_COMMUNITY, CONF_PRIV_KEY
from .coordinator import SwitchConfigEntry

TO_REDACT = {
    CONF_HOST,
    CONF_USERNAME,
    CONF_COMMUNITY,
    CONF_AUTH_KEY,
    CONF_PRIV_KEY,
    "mac",
    "alias",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SwitchConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    info = asdict(coordinator.info)
    info.pop("name")
    info["ports"] = list(info["ports"])
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "info": async_redact_data(info, TO_REDACT),
        "state": asdict(coordinator.data),
    }
