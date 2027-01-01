"""Link state of every port."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SwitchConfigEntry
from .entity import SwitchEntity

PARALLEL_UPDATES = 0

LINK = BinarySensorEntityDescription(
    key="link",
    translation_key="port_link",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SwitchConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one link sensor per port."""
    coordinator = entry.runtime_data
    async_add_entities(
        PortLinkSensor(coordinator, LINK, port) for port in coordinator.info.ports
    )


class PortLinkSensor(SwitchEntity, BinarySensorEntity):
    """Shows whether a port has a link."""

    @property
    def is_on(self) -> bool | None:
        """Return the link state."""
        return self.port_state.link
