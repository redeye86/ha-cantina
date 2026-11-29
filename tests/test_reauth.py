"""Reauth flow, auth failure handling and scan interval bounds."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cantina.api import SchulessenAuthError, SchulessenConnectionError
from custom_components.cantina.const import DOMAIN

DATA = {
    "kartennummer": "12345",
    "passwort": "alt",
    "base_url": "https://example.invalid",
}

CLIENT = "custom_components.cantina.SchulessenClient"
FLOW_CLIENT = "custom_components.cantina.config_flow.SchulessenClient"


def _entry(options=None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Schulessen",
        data=DATA,
        options=options or {},
        unique_id=f"{DATA['base_url']}_{DATA['kartennummer']}",
    )


async def test_auth_error_starts_reauth(hass: HomeAssistant) -> None:
    """A rejected login stops the entry and opens a reauth flow."""
    entry = _entry()
    entry.add_to_hass(hass)
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(side_effect=SchulessenAuthError("nope"))
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is config_entries.ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == config_entries.SOURCE_REAUTH


async def test_connection_error_retries(hass: HomeAssistant) -> None:
    """A connection error stays a retry, no reauth."""
    entry = _entry()
    entry.add_to_hass(hass)
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(side_effect=SchulessenConnectionError("down"))
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (SchulessenAuthError("nope"), "invalid_auth"),
        (SchulessenConnectionError("down"), "cannot_connect"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_reauth_flow(hass: HomeAssistant, side_effect, error) -> None:
    """Wrong password shows an error, the right one updates the entry."""
    entry = _entry()
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["kartennummer"] == "12345"

    with patch(FLOW_CLIENT) as client_cls:
        client_cls.return_value.login = AsyncMock(side_effect=side_effect)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"passwort": "falsch"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert entry.data["passwort"] == "alt"

    with (
        patch(FLOW_CLIENT) as client_cls,
        patch("custom_components.cantina.async_setup_entry", return_value=True),
    ):
        client_cls.return_value.login = AsyncMock(return_value=None)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"passwort": "neu"})
        await hass.async_block_till_done()
        # The check used the stored card number and URL plus the new password.
        kwargs = client_cls.call_args.kwargs
        assert kwargs["kartennummer"] == "12345"
        assert kwargs["base_url"] == "https://example.invalid"
        assert kwargs["passwort"] == "neu"

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {**DATA, "passwort": "neu"}


async def test_options_reject_short_interval(hass: HomeAssistant) -> None:
    """The options flow enforces the lower bound."""
    entry = _entry()
    entry.add_to_hass(hass)
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.options.async_init(entry.entry_id)
        with pytest.raises(Exception):
            await hass.config_entries.options.async_configure(
                result["flow_id"], {"scan_interval": 5, "switch_hour": 14}
            )
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"scan_interval": 30, "switch_hour": 14}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["scan_interval"] == 30


async def test_stored_short_interval_is_clamped(hass: HomeAssistant) -> None:
    """Entries saved before the bound existed poll at 30 minutes at most."""
    entry = _entry(options={"scan_interval": 1})
    entry.add_to_hass(hass)
    with patch(CLIENT) as client_cls:
        client_cls.return_value.get_menu_week = AsyncMock(return_value=[])
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator.update_interval.total_seconds() == 30 * 60
    assert coordinator.config_entry is entry
