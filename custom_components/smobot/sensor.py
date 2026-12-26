"""Sensors for the Smobot integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .api import SmobotStatus
from .cooktimer import format_elapsed
from .coordinator import SmobotConfigEntry, SmobotCoordinator
from .entity import SmobotEntity


@dataclass(frozen=True, kw_only=True)
class SmobotSensorDescription(SensorEntityDescription):
    """Sensor description with a value extractor."""

    value_fn: Callable[[SmobotStatus], StateType]


SENSORS: tuple[SmobotSensorDescription, ...] = (
    SmobotSensorDescription(
        key="pit_temperature",
        translation_key="pit_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        value_fn=lambda s: s.grill_temp,
    ),
    SmobotSensorDescription(
        key="food_probe_1",
        translation_key="food_probe_1",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        value_fn=lambda s: s.food1_temp,
    ),
    SmobotSensorDescription(
        key="food_probe_2",
        translation_key="food_probe_2",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        value_fn=lambda s: s.food2_temp,
    ),
    SmobotSensorDescription(
        key="setpoint",
        translation_key="setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        value_fn=lambda s: s.setpoint,
    ),
    SmobotSensorDescription(
        key="damper_position",
        translation_key="damper_position",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:valve",
        value_fn=lambda s: s.damper_position,
    ),
    SmobotSensorDescription(
        key="control_error",
        translation_key="control_error",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        device_class=SensorDeviceClass.TEMPERATURE,
        value_fn=lambda s: s.control_error,
    ),
    SmobotSensorDescription(
        key="damper_state",
        translation_key="damper_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.damper_state,
    ),
    SmobotSensorDescription(
        key="sot",
        translation_key="sot",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.sot,
    ),
    SmobotSensorDescription(
        key="flags",
        translation_key="flags",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.flags,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmobotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Smobot sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(SmobotSensor(coordinator, description) for description in SENSORS),
            SmobotCookTimerSensor(coordinator),
        ]
    )


class SmobotSensor(SmobotEntity, SensorEntity):
    """A Smobot sensor driven by an entity description."""

    entity_description: SmobotSensorDescription

    def __init__(
        self,
        coordinator: SmobotCoordinator,
        description: SmobotSensorDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType:
        if (status := self.coordinator.data) is None:
            return None
        return self.entity_description.value_fn(status)


class SmobotCookTimerSensor(SmobotEntity, SensorEntity):
    """Elapsed cook time as HH:MM:SS, kept by Home Assistant.

    The controller's own ``time`` field never leaves 00:00:00 (see
    cooktimer.py). Stays available with the grill off so the last cook's
    final time remains readable. Same unique id as the sensor that used to
    pass the controller's field through, so the entity id is unchanged.
    """

    _attr_translation_key = "cook_timer"
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: SmobotCoordinator) -> None:
        super().__init__(coordinator, "cook_timer")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return format_elapsed(self.coordinator.cook_timer.elapsed(dt_util.utcnow()))

    @property
    def extra_state_attributes(self) -> dict[str, StateType]:
        timer = self.coordinator.cook_timer
        return {
            "running": timer.running,
            "started_at": timer.started_at.isoformat() if timer.started_at else None,
        }
