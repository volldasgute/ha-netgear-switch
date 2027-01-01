"""Sidebar panel, dashboard card and the data they show."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import CONF_SHOW_PANEL, DOMAIN

PANEL_URL_PATH = "netgear-switch"
SCRIPT_URL = f"/{DOMAIN}/netgear-switch-panel.js"
SCRIPT_PATH = Path(__file__).parent / "frontend" / "netgear-switch-panel.js"


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Serve the script and its data, once for all switches."""
    websocket_api.async_register_command(hass, ws_overview)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(SCRIPT_URL, str(SCRIPT_PATH), True)]
    )
    # The changing address makes browsers load the new file after an update.
    changed = await hass.async_add_executor_job(lambda: int(SCRIPT_PATH.stat().st_mtime))
    hass.data[DOMAIN] = f"{SCRIPT_URL}?v={changed}"
    frontend.add_extra_js_url(hass, hass.data[DOMAIN])


async def async_update_panel(hass: HomeAssistant, leaving: str | None = None) -> None:
    """Show the panel while a loaded switch wants it. `leaving` is being unloaded."""
    wanted = any(
        entry.options.get(CONF_SHOW_PANEL, True)
        for entry in hass.config_entries.async_entries(DOMAIN, include_disabled=False)
        if entry.entry_id != leaving
    )
    shown = PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {})
    if wanted and not shown:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name="netgear-switch-panel",
            module_url=hass.data[DOMAIN],
            sidebar_title="Switch",
            sidebar_icon="mdi:switch",
            require_admin=True,
        )
    elif shown and not wanted:
        frontend.async_remove_panel(hass, PANEL_URL_PATH)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/overview",
        vol.Optional("switch"): str,
        vol.Optional("port"): int,
    }
)
@websocket_api.require_admin
@callback
def ws_overview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send one switch, and the names of all others."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    entry = next(
        (e for e in entries if e.entry_id == msg.get("switch")),
        entries[0] if entries else None,
    )
    connection.send_result(
        msg["id"],
        {
            "switches": [{"id": e.entry_id, "name": e.title} for e in entries],
            "switch": _overview(entry, msg.get("port")) if entry else None,
        },
    )


def _overview(entry: Any, port: int | None) -> dict[str, Any]:
    coordinator = entry.runtime_data
    info, state = coordinator.info, coordinator.data
    boot = coordinator.boot_time
    return {
        "id": entry.entry_id,
        "name": info.name,
        "model": info.model,
        "firmware": info.firmware,
        "online": coordinator.last_update_success,
        "boot_time": boot.isoformat() if boot else None,
        "poe_usage": state.poe_usage,
        "poe_budget": state.poe_budget,
        "ports": [
            {"number": p.number, "alias": p.alias, **asdict(state.ports[p.number])}
            for p in info.ports
        ],
        "history": coordinator.history.total(),
        "port_history": {"port": port, "points": coordinator.history.port(port)}
        if port in state.ports
        else None,
    }
