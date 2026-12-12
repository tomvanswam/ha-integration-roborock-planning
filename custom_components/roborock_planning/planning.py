"""Planningen uit de routines van de Roborock-app halen (zonder Home Assistant-afhankelijkheden).

De Roborock-app bewaart een planning als TIMER-trigger in een routine (scene). De
cloud-API geeft die terug in het veld ``param`` (JSON in JSON). De bibliotheek
``python-roborock`` gooit dat veld weg; hier wordt het zelf gelezen.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import json
import logging
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cronsim import CronSim, CronSimError

from .const import ONE_OFF_HORIZON

_LOGGER = logging.getLogger(__name__)


@dataclass
class Schedule:
    """Eén tijdtrigger van een routine."""

    routine: str
    routine_id: int
    cron: str
    enabled: bool
    repeated: bool
    time_zone: str
    steps: list[str]
    next_run: datetime | None

    def as_attribute(self) -> dict[str, Any]:
        """Weergave als statusattribuut."""
        return {
            "routine": self.routine,
            "cron": self.cron,
            "aan": self.enabled,
            "herhalend": self.repeated,
            "stappen": self.steps,
            "volgende": self.next_run.isoformat() if self.next_run else None,
        }


@dataclass
class DevicePlanning:
    """Alle planningen van één apparaat en de eerstvolgende."""

    name: str
    schedules: list[Schedule] = field(default_factory=list)

    @property
    def next(self) -> Schedule | None:
        """De eerstvolgende actieve planning."""
        upcoming = [s for s in self.schedules if s.next_run is not None]
        return min(upcoming, key=lambda s: s.next_run) if upcoming else None


def _json(value: Any) -> dict[str, Any]:
    """Lees een JSON-string (of al gedecodeerde dict); ongeldig = leeg."""
    if isinstance(value, dict):
        return value
    if not value:
        return {}
    try:
        result = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return result if isinstance(result, dict) else {}


def _fixed_date(cron: str) -> bool:
    """True als dag én maand vaststaan (bijv. ``25 22 12 12 *``)."""
    fields = cron.split()
    return len(fields) == 5 and fields[2].isdigit() and fields[3].isdigit()


def next_run(cron: str, repeated: bool, tz: ZoneInfo, now: datetime) -> datetime | None:
    """Eerstvolgende keer na ``now`` volgens de cron-regel, in tijdzone ``tz``."""
    try:
        nxt = next(CronSim(cron, now.astimezone(tz)))
    except (CronSimError, StopIteration, ValueError) as err:
        _LOGGER.warning("Onleesbare cron-regel %r: %s", cron, err)
        return None
    if not repeated and _fixed_date(cron) and nxt - now > ONE_OFF_HORIZON:
        return None
    return nxt


def parse_scenes(
    name: str, scenes: list[dict[str, Any]], now: datetime, default_tz: str
) -> DevicePlanning:
    """Zet de ruwe routines van één apparaat om in planningen."""
    planning = DevicePlanning(name=name)
    for scene in scenes:
        param = _json(scene.get("param"))
        triggers = [t for t in param.get("triggers") or [] if t.get("type") == "TIMER"]
        if not triggers:
            continue
        steps: list[str] = []
        for item in (param.get("action") or {}).get("items") or []:
            step = item.get("name")
            if step and step not in steps:
                steps.append(step)
        for trigger in triggers:
            tparam = _json(trigger.get("param"))
            cron = tparam.get("cron")
            if not cron:
                continue
            tz_name = tparam.get("timeZoneId") or default_tz
            try:
                tz = ZoneInfo(tz_name)
            except (ZoneInfoNotFoundError, ValueError):
                tz_name = default_tz
                tz = ZoneInfo(default_tz)
            enabled = bool(tparam.get("enabled", True)) and bool(scene.get("enabled", True))
            repeated = bool(tparam.get("repeated", False))
            planning.schedules.append(
                Schedule(
                    routine=scene.get("name") or str(scene.get("id")),
                    routine_id=scene.get("id"),
                    cron=cron,
                    enabled=enabled,
                    repeated=repeated,
                    time_zone=tz_name,
                    steps=steps,
                    next_run=next_run(cron, repeated, tz, now) if enabled else None,
                )
            )
    return planning
