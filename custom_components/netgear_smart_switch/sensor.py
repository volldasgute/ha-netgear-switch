"""Sensors for the switch and its ports."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfDataRate,
    UnitOfInformation,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .coordinator import SwitchConfigEntry, SwitchCoordinator
from .entity import SwitchEntity
from .model import POE_STATES, PortState

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PortSensorDescription(SensorEntityDescription):
    """Describes a port sensor."""

    value: Callable[[PortState], StateType]
    # Decides on the first poll whether the switch delivers this value.
    exists: Callable[[PortState], bool]


@dataclass(frozen=True, kw_only=True)
class SwitchSensorDescription(SensorEntityDescription):
    """Describes a sensor of the whole switch."""

    value: Callable[[SwitchCoordinator], StateType | datetime]
    exists: Callable[[SwitchCoordinator], bool] = lambda _: True


PORT_SENSORS = (
    PortSensorDescription(
        key="rx_rate",
        translation_key="port_rx_rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        suggested_display_precision=1,
        value=lambda port: port.rx_rate,
        exists=lambda port: port.rx_bytes is not None,
    ),
    PortSensorDescription(
        key="tx_rate",
        translation_key="port_tx_rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        suggested_display_precision=1,
        value=lambda port: port.tx_rate,
        exists=lambda port: port.tx_bytes is not None,
    ),
    PortSensorDescription(
        key="poe_status",
        translation_key="port_poe_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(POE_STATES.values()),
        value=lambda port: port.poe_status,
        exists=lambda port: port.poe_status is not None,
    ),
    PortSensorDescription(
        key="poe_power",
        translation_key="port_poe_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value=lambda port: port.poe_power,
        exists=lambda port: port.poe_power is not None,
    ),
    PortSensorDescription(
        key="speed",
        translation_key="port_speed",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        suggested_display_precision=0,
        value=lambda port: port.speed,
        exists=lambda port: port.speed is not None,
    ),
    PortSensorDescription(
        key="rx_bytes",
        translation_key="port_rx_bytes",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIGABYTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda port: port.rx_bytes,
        exists=lambda port: port.rx_bytes is not None,
    ),
    PortSensorDescription(
        key="tx_bytes",
        translation_key="port_tx_bytes",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIGABYTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda port: port.tx_bytes,
        exists=lambda port: port.tx_bytes is not None,
    ),
)

SWITCH_SENSORS = (
    SwitchSensorDescription(
        key="ports_up",
        translation_key="ports_up",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda c: sum(port.link is True for port in c.data.ports.values()),
    ),
    SwitchSensorDescription(
        key="poe_usage",
        translation_key="poe_usage",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value=lambda c: c.data.poe_usage,
        exists=lambda c: c.data.poe_usage is not None,
    ),
    SwitchSensorDescription(
        key="poe_budget",
        translation_key="poe_budget",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda c: c.data.poe_budget,
        exists=lambda c: c.data.poe_budget is not None,
    ),
    SwitchSensorDescription(
        key="boot_time",
        translation_key="boot_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda c: c.boot_time,
        exists=lambda c: c.boot_time is not None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SwitchConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add every sensor the switch has values for."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        SwitchSensor(coordinator, description)
        for description in SWITCH_SENSORS
        if description.exists(coordinator)
    ]
    entities.extend(
        PortSensor(coordinator, description, port)
        for port in coordinator.info.ports
        for description in PORT_SENSORS
        if description.exists(coordinator.data.ports[port.number])
    )
    async_add_entities(entities)


class SwitchSensor(SwitchEntity, SensorEntity):
    """A sensor of the whole switch."""

    entity_description: SwitchSensorDescription

    @property
    def native_value(self) -> StateType | datetime:
        """Return the value."""
        return self.entity_description.value(self.coordinator)


class PortSensor(SwitchEntity, SensorEntity):
    """A sensor of one port."""

    entity_description: PortSensorDescription

    @property
    def native_value(self) -> StateType:
        """Return the value."""
        return self.entity_description.value(self.port_state)
