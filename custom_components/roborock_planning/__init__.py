"""Roborock planning: de volgende geplande schoonmaak uit de routines van de Roborock-app.

Aanvulling op de ingebouwde Roborock-integratie, die de planningen niet toont. Gebruikt
de login van die integratie (leest alleen) en hangt de sensor aan hetzelfde apparaat.
"""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import ROBOROCK_DOMAIN
from .coordinator import PlanningConfigEntry, PlanningCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: PlanningConfigEntry) -> bool:
    """Zet de integratie op."""
    coordinator = PlanningCoordinator(hass, entry)
    rr_entry = hass.config_entries.async_get_entry(coordinator.roborock_entry_id)
    if rr_entry is None or rr_entry.domain != ROBOROCK_DOMAIN:
        raise ConfigEntryNotReady("De Roborock-integratie is niet gevonden")
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.async_start_listeners()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PlanningConfigEntry) -> bool:
    """Ruim de integratie op."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
