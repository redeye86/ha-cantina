"""Entity naming: one device per person, IDs from the name, old IDs kept."""
from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cantina.const import DOMAIN

CLIENT = "custom_components.cantina.SchulessenClient"
FLOW_CLIENT = "custom_components.cantina.config_flow.SchulessenClient"

EXPECTED_DE = {
    "sensor.{n}_aktuelles_essen",
    "sensor.{n}_nachster_schultag",
    "sensor.{n}_menuplan",
    "sensor.{n}_bestellungen_im_voraus",
    "binary_sensor.{n}_nicht_bestellt",
}


async def _add_person(hass: HomeAssistant, name: str, card: str) -> config_entries.ConfigEntry:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"base_url": "https://schulessen-bestellung.lspb.de"}
    )
    with patch(FLOW_CLIENT) as flow_client:
        flow_client.return_value.login = AsyncMock()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": name, "kartennummer": card, "passwort": "pw"}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return result["result"]


def _ids(hass: HomeAssistant, entry) -> set[str]:
    return {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


async def test_two_children_get_own_devices_and_ids(hass: HomeAssistant) -> None:
    """Each person is a device named after them, with readable entity IDs."""
    hass.config.language = "de"
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        max_entry = await _add_person(hass, "Max", "1")
        lena_entry = await _add_person(hass, "Lena", "2")

    assert max_entry.title == "Max"
    assert _ids(hass, max_entry) == {i.format(n="max") for i in EXPECTED_DE}
    assert _ids(hass, lena_entry) == {i.format(n="lena") for i in EXPECTED_DE}

    devices = dr.async_get(hass)
    assert devices.async_get_device({(DOMAIN, max_entry.entry_id)}).name == "Max"
    assert hass.states.get("sensor.lena_aktuelles_essen").name == "Lena Aktuelles Essen"


async def test_existing_entity_ids_are_kept(hass: HomeAssistant) -> None:
    """Installs from <= 0.1.2 keep sensor.schulessen_* (same unique IDs)."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Schulessen",
        data={"kartennummer": "1", "passwort": "pw", "base_url": "https://example.invalid"},
        unique_id="https://example.invalid_1",
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = {
        ("sensor", "ordered_today"): "sensor.schulessen_bestellt_heute",
        ("sensor", "next_school_day"): "sensor.schulessen_naechster_schultag",
        ("sensor", "menuplan"): "sensor.schulessen_menueplan",
        ("sensor", "advance_orders"): "sensor.schulessen_bestellungen_im_voraus",
        ("binary_sensor", "not_ordered"): "binary_sensor.schulessen_nicht_bestellt",
    }
    for (platform, key), entity_id in old.items():
        registry.async_get_or_create(
            platform,
            DOMAIN,
            f"{entry.entry_id}_{key}",
            config_entry=entry,
            suggested_object_id=entity_id.split(".", 1)[1],
        )

    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert _ids(hass, entry) == set(old.values())
    for entity_id in old.values():
        assert hass.states.get(entity_id) is not None


async def test_refresh_action_without_entries(hass: HomeAssistant) -> None:
    """The action exists as soon as the integration is set up and survives unload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Max",
        data={"kartennummer": "1", "passwort": "pw", "base_url": "https://example.invalid"},
    )
    entry.add_to_hass(hass)
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.services.has_service(DOMAIN, "refresh")
        await hass.services.async_call(DOMAIN, "refresh", blocking=True)
        assert client_cls.return_value.get_menu_week.await_count >= 4  # 2 weeks x (setup + refresh)

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, "refresh")
    await hass.services.async_call(DOMAIN, "refresh", blocking=True)  # no loaded entry: no error


async def test_renaming_entry_renames_device(hass: HomeAssistant) -> None:
    """Renaming the entry in the UI updates the device name, IDs stay."""
    hass.config.language = "de"
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        entry = await _add_person(hass, "Max", "1")
        hass.config_entries.async_update_entry(entry, title="Maximilian")
        await hass.async_block_till_done()

    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    assert device.name == "Maximilian"
    assert "sensor.max_aktuelles_essen" in _ids(hass, entry)
