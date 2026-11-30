"""Base entity for the Cantina integration."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CantinaConfigEntry, SchulessenCoordinator


class CantinaEntity(CoordinatorEntity[SchulessenCoordinator]):
    """One device per account (person); entity names come from translations.

    The device is named after the config entry title, i.e. the name entered
    during setup ("Max", "Lena", ...), so entity IDs become e.g.
    sensor.max_aktuelles_essen. Entities created by versions up to 0.1.2 keep
    their stored sensor.schulessen_* IDs, because the entity registry holds
    on to them by unique ID.
    """

    _attr_has_entity_name = True

    def __init__(self, entry: CantinaConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data)
        self._entry = entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="OPC AG",
            model="OPC WebApp",
        )
