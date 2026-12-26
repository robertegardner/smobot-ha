"""Climate entity for the Smobot grill controller."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from homeassistant.util import dt as dt_util

from .api import SmobotError
from .const import MAX_TEMP_F, MIN_TEMP_F, TARGET_TEMP_STEP
from .cooktimer import format_elapsed
from .coordinator import SmobotConfigEntry
from .entity import SmobotEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmobotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Smobot climate entity."""
    async_add_entities([SmobotClimate(entry.runtime_data)])


class SmobotClimate(SmobotEntity, ClimateEntity):
    """The grill as a thermostat: pit temperature + damper-controlled setpoint.

    HEAT-only on purpose: the controller has no on/off API — when the grill
    is powered off the entity simply becomes unavailable.
    """

    _attr_name = None
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_hvac_mode = HVACMode.HEAT
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_min_temp = MIN_TEMP_F
    _attr_max_temp = MAX_TEMP_F
    _attr_target_temperature_step = TARGET_TEMP_STEP

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "climate")

    @property
    def current_temperature(self) -> float | None:
        return self.coordinator.data.grill_temp if self.coordinator.data else None

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.setpoint if self.coordinator.data else None

    @property
    def hvac_action(self) -> HVACAction | None:
        """HEATING while the damper is feeding air, IDLE when it's closed."""
        if (status := self.coordinator.data) is None:
            return None
        if status.damper_position is None:
            return None
        return HVACAction.HEATING if status.damper_position > 0 else HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if (status := self.coordinator.data) is None:
            return None
        return {
            "damper_position": status.damper_position,
            "lid_open": status.lid_open,
            "cook_timer": format_elapsed(
                self.coordinator.cook_timer.elapsed(dt_util.utcnow())
            ),
            "pid_kp": status.pid_kp,
            "pid_ki": status.pid_ki,
            "pid_kd": status.pid_kd,
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the grill setpoint."""
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        try:
            await self.coordinator.async_set_setpoint(int(round(temperature)))
        except SmobotError as err:
            raise HomeAssistantError(
                f"Failed to set Smobot setpoint: {err}"
            ) from err
