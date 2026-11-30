"""Sensor entities for the Schulessen integration."""
from __future__ import annotations

from datetime import date

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_SWITCH_HOUR, DEFAULT_SWITCH_HOUR
from .coordinator import CantinaConfigEntry
from .entity import CantinaEntity
from .helpers import count_advance_orders, next_school_day, relevant_day, sorted_from


def _day_to_dict(day) -> dict:
    return {
        "date": day.the_date.isoformat(),
        "weekday": day.weekday,
        "has_order": day.has_order,
        "note": ", ".join(day.notes) or None,
        "options": [
            {
                "column": o.column,
                "description": o.description,
                "price": o.price,
                "ordered": o.ordered,
            }
            for o in day.options
        ],
    }


async def async_setup_entry(
    hass: HomeAssistant, entry: CantinaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        [
            SchulessenOrderedTodaySensor(entry, "ordered_today"),
            SchulessenNextSchoolDaySensor(entry, "next_school_day"),
            SchulessenMenuplanSensor(entry, "menuplan"),
            SchulessenAdvanceOrdersSensor(entry, "advance_orders"),
        ]
    )


class _BaseSchulessenSensor(CantinaEntity, SensorEntity):
    """Common base for all sensors of one account."""


class SchulessenOrderedTodaySensor(_BaseSchulessenSensor):
    """What's ordered for the currently relevant day.

    Before the configured switch hour (default 14:00) that's today; from
    then on it switches to the next school day, since ordering closes at
    15:00 the day before and today's order is already locked in by then.
    `date`/`weekday`/`is_today` are exposed as attributes (not baked into
    the state string) so a dashboard card can format them however it wants.
    """

    _attr_icon = "mdi:food"

    def _switch_hour(self) -> int:
        return self._entry.options.get(CONF_SWITCH_HOUR, DEFAULT_SWITCH_HOUR)

    def _relevant_day(self):
        return relevant_day(self.coordinator.data or [], switch_hour=self._switch_hour())

    @property
    def native_value(self) -> str | None:
        day = self._relevant_day()
        if day is None:
            return None
        if not day.ordered_options:
            return "Nichts bestellt"
        return ", ".join(o.description for o in day.ordered_options)

    @property
    def extra_state_attributes(self) -> dict:
        day = self._relevant_day()
        if day is None:
            return {}
        attrs = _day_to_dict(day)
        attrs["is_today"] = day.the_date == date.today()
        return attrs


class SchulessenNextSchoolDaySensor(_BaseSchulessenSensor):
    """The next day with offers - the one you can still order/change.

    Ordering closes at 15:00 on the day before, so this is the day that
    actually matters for a "did I forget to order?" automation.
    """

    _attr_icon = "mdi:calendar-arrow-right"

    @property
    def native_value(self) -> str | None:
        day = next_school_day(self.coordinator.data or [])
        if day is None:
            return None
        if not day.ordered_options:
            return "Nichts bestellt"
        return ", ".join(o.description for o in day.ordered_options)

    @property
    def extra_state_attributes(self) -> dict:
        day = next_school_day(self.coordinator.data or [])
        return _day_to_dict(day) if day else {}


class SchulessenMenuplanSensor(_BaseSchulessenSensor):
    """Full forward-looking menu plan (current + next week) as an attribute list."""

    _attr_icon = "mdi:calendar-text"
    _attr_native_unit_of_measurement = "Tage"

    @property
    def native_value(self) -> int:
        days = sorted_from(self.coordinator.data or [])
        return sum(1 for d in days if d.has_offers)

    @property
    def extra_state_attributes(self) -> dict:
        days = sorted_from(self.coordinator.data or [])
        # Days without offers but with a notice (e.g. "keine
        # Mensaverpflegung") are listed too, so a dashboard can show why
        # there is nothing to order; they have empty `options` and a `note`.
        return {"days": [_day_to_dict(d) for d in days if d.has_offers or d.notes]}


class SchulessenAdvanceOrdersSensor(_BaseSchulessenSensor):
    """How many upcoming school days already have an order placed."""

    _attr_icon = "mdi:calendar-check"
    _attr_native_unit_of_measurement = "Tage"

    @property
    def native_value(self) -> int:
        return count_advance_orders(self.coordinator.data or [])
