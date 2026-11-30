"""The Cantina – Schul- und Kantinenessen (OPC) integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import SchulessenClient
from .const import (
    CONF_BASE_URL,
    CONF_KARTENNUMMER,
    CONF_MANDANT,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    MIN_SCAN_INTERVAL_MINUTES,
)
from .coordinator import CantinaConfigEntry, SchulessenCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

SERVICE_REFRESH = "refresh"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration-wide refresh action."""

    async def _async_handle_refresh(call: ServiceCall) -> None:
        """Force an immediate re-fetch of all loaded accounts."""
        entry: CantinaConfigEntry
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                await entry.runtime_data.async_request_refresh()

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _async_handle_refresh)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CantinaConfigEntry) -> bool:
    # Dedicated session per config entry: the portal login is cookie based
    # (XSRF-TOKEN + session cookie), and those cookies must not live in Home
    # Assistant's shared session that every other integration uses. Home
    # Assistant detaches it automatically when this entry is unloaded.
    session = async_create_clientsession(hass)
    client = SchulessenClient(
        session=session,
        base_url=entry.data[CONF_BASE_URL],
        kartennummer=entry.data[CONF_KARTENNUMMER],
        passwort=entry.data["passwort"],
        mandant=entry.data.get(CONF_MANDANT),
    )

    # Clamp as well: entries saved before the lower bound existed may hold a
    # smaller value.
    scan_interval = max(
        entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL_MINUTES),
        MIN_SCAN_INTERVAL_MINUTES,
    )
    coordinator = SchulessenCoordinator(hass, entry, client, scan_interval)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: CantinaConfigEntry) -> None:
    # Options or the entry title (= device name) changed.
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: CantinaConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
