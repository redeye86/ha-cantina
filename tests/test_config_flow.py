"""Setup flow: step 1 portal (list or own address), step 2 credentials."""
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cantina.api import SchulessenAuthError
from custom_components.cantina.config_flow import _normalize_base_url
from custom_components.cantina.const import DOMAIN, KNOWN_INSTANCES

FLOW_CLIENT = "custom_components.cantina.config_flow.SchulessenClient"
SETUP = "custom_components.cantina.async_setup_entry"
PADERBORN = "https://schulessen-bestellung.lspb.de"
CREDS = {"name": "Max", "kartennummer": "1", "passwort": "pw"}


async def _start(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def _portal(hass: HomeAssistant, step1: dict):
    result = await _start(hass)
    return await hass.config_entries.flow.async_configure(result["flow_id"], step1)


def _field(schema: vol.Schema, name: str):
    return next(k for k in schema.schema if k == name)


async def test_step1_has_no_default_and_lists_portals(hass: HomeAssistant) -> None:
    """Nothing preselected; list sorted by name; tested ones get a thin check mark."""
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    schema = result["data_schema"]

    field = _field(schema, "base_url")
    # Must not be vol.Required: the frontend prefills required select fields
    # with their first option (computeInitialHaFormData).
    assert isinstance(field, vol.Optional)
    assert field.default is vol.UNDEFINED

    config = schema.schema[field].config
    assert not config.get("custom_value")
    names = sorted((name for name, _, _ in KNOWN_INSTANCES), key=str.casefold)
    assert [o["label"].split(" · ")[0].removesuffix(" ✓") for o in config["options"]] == names
    labels = {o["value"]: o["label"] for o in config["options"]}
    assert labels[PADERBORN] == "Stadt Paderborn ✓ · schulessen-bestellung.lspb.de"
    assert labels["https://kfgbonn.ddns.opc-asp.de"] == "Mensa KFG Bonn · kfgbonn.ddns.opc-asp.de"
    assert not any("⚠" in label or "✅" in label for label in labels.values())

    custom = _field(schema, "custom")
    assert isinstance(custom, vol.Optional)
    assert schema.schema[custom].options["collapsed"] is True


async def test_list_entry_then_credentials(hass: HomeAssistant) -> None:
    """Picking from the list leads to step 2, titled with the portal name."""
    result = await _portal(hass, {"base_url": PADERBORN})
    assert result["step_id"] == "credentials"
    assert result["description_placeholders"]["portal"] == "Stadt Paderborn"
    assert {str(k) for k in result["data_schema"].schema} == {"name", "kartennummer", "passwort"}
    name = _field(result["data_schema"], "name")
    # No asterisk and no prefilled value; empty falls back to "Schulessen".
    assert isinstance(name, vol.Optional)
    assert name.default is vol.UNDEFINED

    with patch(FLOW_CLIENT) as client_cls, patch(SETUP, return_value=True):
        client_cls.return_value.login = AsyncMock()
        result = await hass.config_entries.flow.async_configure(result["flow_id"], CREDS)
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Max"
    assert result["data"] == {"base_url": PADERBORN, "kartennummer": "1", "passwort": "pw"}
    assert result["result"].unique_id == f"{PADERBORN}_1"
    assert client_cls.call_args.kwargs["mandant"] is None


async def test_own_address_is_normalized(hass: HomeAssistant) -> None:
    """An address from the collapsed section is cleaned up and used."""
    result = await _portal(
        hass, {"custom": {"custom_url": " https://Meine-Schule.ddns.opc-asp.de/login/ "}}
    )
    assert result["step_id"] == "credentials"
    assert result["description_placeholders"]["portal"] == "meine-schule.ddns.opc-asp.de"

    with patch(FLOW_CLIENT) as client_cls, patch(SETUP, return_value=True):
        client_cls.return_value.login = AsyncMock()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "  ", "kartennummer": "1", "passwort": "pw"}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Schulessen"  # empty name falls back
    assert result["data"]["base_url"] == "https://meine-schule.ddns.opc-asp.de"
    assert client_cls.call_args.kwargs["base_url"] == "https://meine-schule.ddns.opc-asp.de"


@pytest.mark.parametrize(
    ("step1", "error"),
    [
        ({}, "url_required"),
        ({"custom": {}}, "url_required"),
        ({"custom": {"custom_url": "  "}}, "url_required"),
        ({"base_url": PADERBORN, "custom": {"custom_url": "https://x.ddns.opc-asp.de"}}, "url_both"),
        ({"custom": {"custom_url": "lspb.de"}}, "invalid_url"),
        ({"custom": {"custom_url": "http://schulessen-bestellung.lspb.de"}}, "invalid_url"),
    ],
)
async def test_step1_errors(hass: HomeAssistant, step1: dict, error: str) -> None:
    """Step 1 stays open with a hint and never tries a login."""
    with patch(FLOW_CLIENT) as client_cls:
        result = await _portal(hass, step1)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": error}
    client_cls.assert_not_called()


async def test_login_error_keeps_input_but_not_password(hass: HomeAssistant) -> None:
    """After a failed login step 2 keeps name and card number, not the password."""
    result = await _portal(hass, {"base_url": PADERBORN})
    with patch(FLOW_CLIENT) as client_cls:
        client_cls.return_value.login = AsyncMock(side_effect=SchulessenAuthError("nope"))
        result = await hass.config_entries.flow.async_configure(result["flow_id"], CREDS)
    assert result["step_id"] == "credentials"
    assert result["errors"] == {"base": "invalid_auth"}
    suggested = {
        str(k): (k.description or {}).get("suggested_value") for k in result["data_schema"].schema
    }
    assert suggested == {"name": "Max", "kartennummer": "1", "passwort": None}


async def test_already_configured_aborts_before_login(hass: HomeAssistant) -> None:
    """Same portal and card number: abort without sending the password again."""
    MockConfigEntry(domain=DOMAIN, unique_id=f"{PADERBORN}_1", data={}).add_to_hass(hass)
    result = await _portal(hass, {"base_url": PADERBORN})
    with patch(FLOW_CLIENT) as client_cls:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], CREDS)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    client_cls.assert_not_called()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://kfgbonn.ddns.opc-asp.de", "https://kfgbonn.ddns.opc-asp.de"),
        ("HTTPS://KFGBonn.DDNS.opc-asp.de/", "https://kfgbonn.ddns.opc-asp.de"),
        ("https://kfgbonn.ddns.opc-asp.de/login", "https://kfgbonn.ddns.opc-asp.de"),
        ("https://www.opc-asp.de/kvrpk/login/", "https://www.opc-asp.de/kvrpk"),
        ("https://www.opc-asp.de/kvrpk?x=1#y", "https://www.opc-asp.de/kvrpk"),
        ("http://kfgbonn.ddns.opc-asp.de", None),
        ("kfgbonn.ddns.opc-asp.de", None),
        ("https://", None),
        ("", None),
    ],
)
def test_normalize_base_url(raw: str, expected: str | None) -> None:
    assert _normalize_base_url(raw) == expected


def test_known_instances_are_normalized() -> None:
    """Picking a list entry must not be rejected or changed by the check."""
    for _, url, _ in KNOWN_INSTANCES:
        assert _normalize_base_url(url) == url
