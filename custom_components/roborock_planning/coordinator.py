"""Coordinator: haalt de routines met planning op uit de Roborock-cloud."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import logging
from typing import Any

from roborock.data import UserData
from roborock.exceptions import RoborockException
from roborock.web_api import RoborockApiClient

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_ROBOROCK_ENTRY_ID, DOMAIN, REFRESH_AFTER_RUN, UPDATE_INTERVAL
from .planning import DevicePlanning, parse_scenes

_LOGGER = logging.getLogger(__name__)

# Overgangen van de stofzuiger na een (geplande) schoonmaak: daarna opnieuw ophalen.
_BUSY_STATES = {"cleaning", "returning", "paused"}

type PlanningConfigEntry = ConfigEntry[PlanningCoordinator]


class PlanningCoordinator(DataUpdateCoordinator[dict[str, DevicePlanning]]):
    """Planningen per apparaat (sleutel: Roborock-duid)."""

    config_entry: PlanningConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PlanningConfigEntry) -> None:
        """Initialiseer."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.roborock_entry_id: str = entry.data[CONF_ROBOROCK_ENTRY_ID]
        self._api: RoborockApiClient | None = None
        self._api_key: tuple[str, str | None] | None = None
        self._devices: list[tuple[str, str]] | None = None
        self._unsub_point: Callable[[], None] | None = None

    def _client(self) -> tuple[RoborockApiClient, UserData]:
        """API-client op basis van de (actuele) login van de Roborock-integratie.

        Leest de gegevens elke keer opnieuw, zodat een herauthenticatie van de
        Roborock-integratie vanzelf wordt overgenomen. Logt zelf nooit in.
        """
        rr_entry = self.hass.config_entries.async_get_entry(self.roborock_entry_id)
        if rr_entry is None:
            raise UpdateFailed("De Roborock-integratie bestaat niet meer")
        data = rr_entry.data
        user_data = UserData.from_dict(data["user_data"])
        key = (data["username"], data.get("base_url"))
        if self._api is None or self._api_key != key:
            self._api = RoborockApiClient(
                data["username"],
                base_url=data.get("base_url"),
                session=async_get_clientsession(self.hass),
            )
            self._api_key = key
        return self._api, user_data

    async def _raw_scenes(
        self, api: RoborockApiClient, user_data: UserData, duid: str
    ) -> list[dict[str, Any]]:
        """Ruwe routines van één apparaat, inclusief ``param`` met de triggers."""
        path = f"/user/scene/device/{duid}"
        response = await api._rriot_request(user_data, path).request("get", path)  # noqa: SLF001
        if not response or not response.get("success"):
            raise RoborockException(f"Routines ophalen mislukt: {response}")
        result = response.get("result")
        return result if isinstance(result, list) else []

    async def _async_update_data(self) -> dict[str, DevicePlanning]:
        """Haal de planningen op."""
        api, user_data = self._client()
        now = dt_util.utcnow()
        try:
            if self._devices is None:
                home = await api.get_home_data_v3(user_data)
                self._devices = [(d.duid, d.name) for d in home.get_all_devices()]
            result: dict[str, DevicePlanning] = {}
            for duid, name in self._devices:
                scenes = await self._raw_scenes(api, user_data, duid)
                result[duid] = parse_scenes(name, scenes, now, self.hass.config.time_zone)
        except RoborockException as err:
            raise UpdateFailed(f"Roborock-cloud gaf een fout: {err}") from err
        self._schedule_refresh_after_next_run(result)
        return result

    @callback
    def _schedule_refresh_after_next_run(self, data: dict[str, DevicePlanning]) -> None:
        """Ververs kort na het eerstvolgende geplande moment."""
        if self._unsub_point:
            self._unsub_point()
            self._unsub_point = None
        runs = [p.next.next_run for p in data.values() if p.next and p.next.next_run]
        if not runs:
            return

        @callback
        def _refresh(_now: datetime) -> None:
            self._unsub_point = None
            self.hass.async_create_task(self.async_request_refresh())

        self._unsub_point = async_track_point_in_utc_time(
            self.hass, _refresh, dt_util.as_utc(min(runs)) + REFRESH_AFTER_RUN
        )

    @callback
    def async_start_listeners(self) -> None:
        """Ververs ook zodra een Roborock-stofzuiger klaar is met schoonmaken."""
        registry = er.async_get(self.hass)
        vacuums = [
            e.entity_id
            for e in er.async_entries_for_config_entry(registry, self.roborock_entry_id)
            if e.domain == "vacuum"
        ]
        if vacuums:
            self.config_entry.async_on_unload(
                async_track_state_change_event(self.hass, vacuums, self._vacuum_changed)
            )
        self.config_entry.async_on_unload(self._cancel_point)

    @callback
    def _cancel_point(self) -> None:
        if self._unsub_point:
            self._unsub_point()
            self._unsub_point = None

    @callback
    def _vacuum_changed(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        # Alleen een echte overgang van bezig naar gedockt; unavailable/unknown en
        # attribuutwijzigingen (zelfde state) tellen niet.
        if old and new and old.state in _BUSY_STATES and new.state == "docked":
            self.hass.async_create_task(self.async_request_refresh())
