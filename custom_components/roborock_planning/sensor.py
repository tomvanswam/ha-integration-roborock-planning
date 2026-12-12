"""Sensor met de volgende geplande schoonmaak."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ROBOROCK_DOMAIN
from .coordinator import PlanningConfigEntry, PlanningCoordinator
from .planning import DevicePlanning


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PlanningConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Eén sensor per Roborock-apparaat dat al in Home Assistant bestaat."""
    coordinator = entry.runtime_data
    registry = dr.async_get(hass)
    async_add_entities(
        NextCleaningSensor(coordinator, duid)
        for duid in coordinator.data
        # Geen nieuwe (lege) apparaten maken: alleen aanhaken bij bestaande Roborock-apparaten.
        if registry.async_get_device(identifiers={(ROBOROCK_DOMAIN, duid)})
    )


class NextCleaningSensor(CoordinatorEntity[PlanningCoordinator], SensorEntity):
    """Tijdstip van de eerstvolgende geplande schoonmaak."""

    _attr_has_entity_name = True
    _attr_name = "Volgende schoonmaak"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: PlanningCoordinator, duid: str) -> None:
        """Initialiseer."""
        super().__init__(coordinator)
        self._duid = duid
        self._attr_unique_id = f"{duid}_volgende_schoonmaak"
        self._attr_device_info = DeviceInfo(identifiers={(ROBOROCK_DOMAIN, duid)})

    @property
    def _planning(self) -> DevicePlanning | None:
        return (self.coordinator.data or {}).get(self._duid)

    @property
    def available(self) -> bool:
        """Blijf de laatst bekende planning tonen als de cloud even onbereikbaar is."""
        return self._planning is not None

    @property
    def native_value(self) -> datetime | None:
        """Eerstvolgende geplande moment; leeg als er geen planning is."""
        planning = self._planning
        nxt = planning.next if planning else None
        return nxt.next_run if nxt else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Details van de volgende en alle planningen."""
        planning = self._planning
        if planning is None:
            return {}
        nxt = planning.next
        return {
            "routine": nxt.routine if nxt else None,
            "stappen": nxt.steps if nxt else [],
            "herhalend": nxt.repeated if nxt else None,
            "planningen": [s.as_attribute() for s in planning.schedules],
            "laatst_opgehaald_ok": self.coordinator.last_update_success,
        }
