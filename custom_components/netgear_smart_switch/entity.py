"""Base entity for the Netgear Smart Switch integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import SwitchCoordinator
from .model import PortInfo, PortState


class SwitchEntity(CoordinatorEntity[SwitchCoordinator]):
    """An entity of the switch, or of one of its ports."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwitchCoordinator,
        description: EntityDescription,
        port: PortInfo | None = None,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._port = port
        info = coordinator.info
        entry = coordinator.config_entry
        base = entry.unique_id or entry.entry_id
        self._attr_unique_id = (
            f"{base}_port{port.number}_{description.key}"
            if port
            else f"{base}_{description.key}"
        )
        if port:
            self._attr_translation_placeholders = {"port": port.label}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, base)},
            connections={(CONNECTION_NETWORK_MAC, info.mac)} if info.mac else set(),
            manufacturer=MANUFACTURER,
            model=info.model,
            name=info.name or f"{MANUFACTURER} {info.model}",
            sw_version=info.firmware,
            configuration_url=f"http://{entry.data[CONF_HOST]}",
        )

    @property
    def port_state(self) -> PortState:
        """Return the values of this port."""
        assert self._port is not None
        return self.coordinator.data.ports[self._port.number]
