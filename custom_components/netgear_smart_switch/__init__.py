"""Read-only SNMP integration for Netgear smart switches."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import SwitchConfigEntry, SwitchCoordinator, async_create_client

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SwitchConfigEntry) -> bool:
    """Set up a switch."""
    client = await async_create_client(hass, entry.data)
    entry.async_on_unload(client.close)
    coordinator = SwitchCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SwitchConfigEntry) -> bool:
    """Unload a switch."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
