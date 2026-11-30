"""User step: portal selection without a default, URL validation."""
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.cantina.api import SchulessenAuthError
from custom_components.cantina.config_flow import _normalize_base_url
from custom_components.cantina.const import DOMAIN, KNOWN_INSTANCES

FLOW_CLIENT = "custom_components.cantina.config_flow.SchulessenClient"
SETUP = "custom_components.cantina.async_setup_entry"


async def _start(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_base_url_has_no_default(hass: HomeAssistant) -> None:
    """The portal must be chosen explicitly; known instances are offered."""
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    field = next(k for k in result["data_schema"].schema if k == "base_url")
    # Must not be vol.Required: the frontend prefills required select fields
    # with their first option (computeInitialHaFormData).
    assert isinstance(field, vol.Optional)
    assert field.default is vol.UNDEFINED
    assert (field.description or {}).get("suggested_value") is None

    selector = result["data_schema"].schema[field]
    config = selector.config
    assert not config.get("custom_value")
    custom = next(k for k in result["data_schema"].schema if k == "custom_url")
    assert isinstance(custom, vol.Optional)
    assert custom.default is vol.UNDEFINED
    values = [o["value"] for o in config["options"]]
    assert values == [url for _, url, _ in KNOWN_INSTANCES]
    labels = {o["value"]: o["label"] for o in config["options"]}
    assert labels["https://schulessen-bestellung.lspb.de"].startswith("✅")
    assert labels["https://ibbenbueren.ddns.opc-asp.de"].startswith("⚠️")


async def test_custom_url_is_normalized(hass: HomeAssistant) -> None:
    """A typed URL is accepted, trimmed and used for login and unique ID."""
    result = await _start(hass)
    with patch(FLOW_CLIENT) as client_cls, patch(SETUP, return_value=True):
        client_cls.return_value.login = AsyncMock()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"custom_url": " https://meine-schule.ddns.opc-asp.de/ ", "kartennummer": "1", "passwort": "pw"},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Schulessen"  # default name
    assert "name" not in result["data"]
    assert "custom_url" not in result["data"]
    assert result["data"]["base_url"] == "https://meine-schule.ddns.opc-asp.de"
    assert client_cls.call_args.kwargs["base_url"] == "https://meine-schule.ddns.opc-asp.de"
    assert result["result"].unique_id == "https://meine-schule.ddns.opc-asp.de_1"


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


async def test_invalid_url(hass: HomeAssistant) -> None:
    """Plain http or a bare host name never reaches the login."""
    for raw in ("lspb.de", "http://schulessen-bestellung.lspb.de"):
        result = await _start(hass)
        with patch(FLOW_CLIENT) as client_cls:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"custom_url": raw, "kartennummer": "1", "passwort": "pw"},
            )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"custom_url": "invalid_url"}
        client_cls.assert_not_called()


async def test_error_keeps_input_but_not_password(hass: HomeAssistant) -> None:
    """After a failed login the chosen portal stays filled in, the password does not."""
    result = await _start(hass)
    with patch(FLOW_CLIENT) as client_cls:
        client_cls.return_value.login = AsyncMock(side_effect=SchulessenAuthError("nope"))
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"base_url": "https://kfgbonn.ddns.opc-asp.de", "kartennummer": "1", "passwort": "pw"},
        )
    assert result["errors"] == {"base": "invalid_auth"}
    suggested = {
        str(k): (k.description or {}).get("suggested_value") for k in result["data_schema"].schema
    }
    assert suggested["base_url"] == "https://kfgbonn.ddns.opc-asp.de"
    assert suggested["kartennummer"] == "1"
    assert suggested["passwort"] is None


def test_known_instances_are_normalized() -> None:
    """Picking a list entry must not be rejected or changed by the check."""
    for _, url, _ in KNOWN_INSTANCES:
        assert _normalize_base_url(url) == url


async def test_description_placeholder(hass: HomeAssistant) -> None:
    """The example URL comes from the code (hassfest forbids URLs in strings)."""
    result = await _start(hass)
    assert result["description_placeholders"]["example_url"].startswith("https://")


async def test_missing_url(hass: HomeAssistant) -> None:
    """Submitting without a portal shows an error instead of picking one."""
    for user_input in (
        {"kartennummer": "1", "passwort": "pw"},
        {"custom_url": "  ", "kartennummer": "1", "passwort": "pw"},
    ):
        result = await _start(hass)
        with patch(FLOW_CLIENT) as client_cls:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
        assert result["errors"] == {"base": "url_required"}
        client_cls.assert_not_called()


async def test_list_and_custom_url_both_set(hass: HomeAssistant) -> None:
    """List entry and own address at the same time is ambiguous: ask again."""
    result = await _start(hass)
    with patch(FLOW_CLIENT) as client_cls:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "base_url": "https://schulessen-bestellung.lspb.de",
                "custom_url": "https://meine-schule.ddns.opc-asp.de",
                "kartennummer": "1",
                "passwort": "pw",
            },
        )
    assert result["errors"] == {"base": "url_both"}
    client_cls.assert_not_called()


async def test_list_entry_is_used(hass: HomeAssistant) -> None:
    """A portal picked from the list is stored as base URL."""
    result = await _start(hass)
    with patch(FLOW_CLIENT) as client_cls, patch(SETUP, return_value=True):
        client_cls.return_value.login = AsyncMock()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"base_url": "https://kfgbonn.ddns.opc-asp.de", "kartennummer": "1", "passwort": "pw"},
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["base_url"] == "https://kfgbonn.ddns.opc-asp.de"
