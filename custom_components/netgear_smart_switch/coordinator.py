"""Polling for the Netgear Smart Switch integration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import (
    Credentials,
    SwitchAuthError,
    SwitchClient,
    SwitchError,
    create_engine,
)
from .const import (
    BOOT_TIME_TOLERANCE,
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .history import History
from .model import SwitchInfo, SwitchState

_LOGGER = logging.getLogger(__name__)

type SwitchConfigEntry = ConfigEntry[SwitchCoordinator]


async def async_create_client(
    hass: HomeAssistant, data: Mapping[str, Any]
) -> SwitchClient:
    """Create a client from config entry data."""
    engine = await hass.async_add_executor_job(create_engine)
    return SwitchClient(
        engine,
        data[CONF_HOST],
        data.get(CONF_PORT, DEFAULT_PORT),
        Credentials(
            community=data.get(CONF_COMMUNITY),
            username=data.get(CONF_USERNAME),
            auth_protocol=data.get(CONF_AUTH_PROTOCOL, "sha"),
            auth_key=data.get(CONF_AUTH_KEY),
            priv_protocol=data.get(CONF_PRIV_PROTOCOL, "none"),
            priv_key=data.get(CONF_PRIV_KEY),
        ),
    )


class SwitchCoordinator(DataUpdateCoordinator[SwitchState]):
    """Poll one switch."""

    config_entry: SwitchConfigEntry
    info: SwitchInfo

    def __init__(
        self, hass: HomeAssistant, entry: SwitchConfigEntry, client: SwitchClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self.boot_time: datetime | None = None
        self.history = History()

    async def _async_setup(self) -> None:
        """Read the static data once."""
        try:
            self.info = await self.client.async_discover()
        except SwitchAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SwitchError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_update_data(self) -> SwitchState:
        """Read the current values."""
        try:
            state = await self.client.async_poll(self.info, self.data)
        except SwitchAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SwitchError as err:
            raise UpdateFailed(str(err)) from err
        self.history.add(time.time(), state)
        if state.uptime is not None:
            boot = dt_util.utcnow().replace(microsecond=0) - timedelta(
                seconds=int(state.uptime)
            )
            if (
                self.boot_time is None
                or abs(boot - self.boot_time) > BOOT_TIME_TOLERANCE
            ):
                self.boot_time = boot
        return state
