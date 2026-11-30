"""Binary sensor for the Cantina integration."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CantinaConfigEntry
from .entity import CantinaEntity
from .helpers import next_school_day


async def async_setup_entry(
    hass: HomeAssistant, entry: CantinaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([SchulessenNichtBestelltBinarySensor(entry, "not_ordered")])


class SchulessenNichtBestelltBinarySensor(CantinaEntity, BinarySensorEntity):
    """On when the next school day has offers but nothing has been ordered yet.

    Ordering closes at 15:00 on the day before, so the day worth warning
    about is the next school day, not today (today's order is already
    locked in by the time this matters).
    """

    _attr_icon = "mdi:alert"

    @property
    def is_on(self) -> bool | None:
        day = next_school_day(self.coordinator.data or [])
        if day is None:
            return False
        return not day.has_order

    @property
    def extra_state_attributes(self) -> dict:
        day = next_school_day(self.coordinator.data or [])
        if day is None:
            return {}
        return {"date": day.the_date.isoformat(), "weekday": day.weekday}
