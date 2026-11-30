"""Config flow for the Cantina – Schul- und Kantinenessen (OPC) integration."""
from __future__ import annotations

import logging
from urllib.parse import urlsplit, urlunsplit
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import SchulessenAuthError, SchulessenClient, SchulessenConnectionError
from .const import (
    CONF_BASE_URL,
    CONF_KARTENNUMMER,
    CONF_MANDANT,
    CONF_SWITCH_HOUR,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DEFAULT_SWITCH_HOUR,
    DOMAIN,
    KNOWN_INSTANCES,
    MIN_SCAN_INTERVAL_MINUTES,
)

_LOGGER = logging.getLogger(__name__)

CONF_PASSWORT = "passwort"

PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)

# Field for an address that is not in the list; never stored on its own,
# it ends up in CONF_BASE_URL.
CONF_CUSTOM_URL = "custom_url"

# No default on purpose: every user has to pick or type their own portal,
# otherwise credentials could end up at somebody else's instance. A plain
# dropdown (no custom_value) plus a separate text field below, so typing an
# own address is visible at a glance.
BASE_URL_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(
                value=url,
                label=f"{'✅' if tested else '⚠️'} {name} – {url}",
            )
            for name, url, tested in KNOWN_INSTANCES
        ],
        sort=False,
        mode=selector.SelectSelectorMode.DROPDOWN,
    )
)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
        # Both optional on purpose: the frontend preselects the first option
        # of a *required* select field (Paderborn). The flow itself requires
        # exactly one of the two and shows an error otherwise.
        vol.Optional(CONF_BASE_URL): BASE_URL_SELECTOR,
        vol.Optional(CONF_CUSTOM_URL): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
        ),
        vol.Required(CONF_KARTENNUMMER): str,
        vol.Required(CONF_PASSWORT): PASSWORD_SELECTOR,
        vol.Optional(CONF_MANDANT): str,
    }
)


def _normalize_base_url(value: str) -> str | None:
    """Return a clean https base URL, or None if the input is not usable.

    Plain http is refused: the card number and password are sent to this
    address. A pasted login page URL (".../login") is reduced to its base.
    """
    parts = urlsplit(value.strip())
    if parts.scheme.lower() != "https" or not parts.hostname:
        return None
    path = parts.path.rstrip("/")
    if path.lower().endswith("/login"):
        path = path[: -len("/login")]
    netloc = parts.netloc.lower()
    return urlunsplit(("https", netloc, path, "", ""))


STEP_REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORT): PASSWORD_SELECTOR})


class SchulessenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def _async_check_login(
        self,
        base_url: str,
        kartennummer: str,
        passwort: str,
        mandant: str | None,
    ) -> str | None:
        """Try a login and return an error key, or None on success."""
        # Throwaway session just for the credential check: the login
        # cookies must not end up in Home Assistant's shared cookie jar.
        session = async_create_clientsession(self.hass, auto_cleanup=False)
        client = SchulessenClient(
            session=session,
            base_url=base_url,
            kartennummer=kartennummer,
            passwort=passwort,
            mandant=mandant or None,
        )
        try:
            await client.login()
        except SchulessenAuthError:
            return "invalid_auth"
        except SchulessenConnectionError:
            return "cannot_connect"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unerwarteter Fehler beim Login")
            return "unknown"
        finally:
            # Home Assistant-created sessions must be detached, not closed.
            session.detach()
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            selected = (user_input.get(CONF_BASE_URL) or "").strip()
            custom = (user_input.get(CONF_CUSTOM_URL) or "").strip()
            base_url: str | None = None
            if selected and custom:
                errors["base"] = "url_both"
            elif not selected and not custom:
                errors["base"] = "url_required"
            else:
                base_url = _normalize_base_url(custom or selected)
                if base_url is None:
                    errors[CONF_CUSTOM_URL if custom else CONF_BASE_URL] = "invalid_url"

            if base_url is not None:
                error = await self._async_check_login(
                    base_url,
                    user_input[CONF_KARTENNUMMER],
                    user_input[CONF_PASSWORT],
                    user_input.get(CONF_MANDANT),
                )
                if error:
                    errors["base"] = error
                else:
                    await self.async_set_unique_id(f"{base_url}_{user_input[CONF_KARTENNUMMER]}")
                    self._abort_if_unique_id_configured()
                    # The name only lives in the entry title (renamable in the UI).
                    data = {
                        k: v for k, v in user_input.items() if k not in (CONF_NAME, CONF_CUSTOM_URL)
                    }
                    data[CONF_BASE_URL] = base_url
                    title = user_input.get(CONF_NAME, "").strip() or DEFAULT_NAME
                    return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            # Keep what was entered when the form is shown again after an error.
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA,
                {k: v for k, v in (user_input or {}).items() if k != CONF_PASSWORT},
            ),
            errors=errors,
            description_placeholders={"example_url": "https://schule.ddns.opc-asp.de"},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start reauth after the portal rejected the stored password."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new password and check it before saving."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            error = await self._async_check_login(
                entry.data[CONF_BASE_URL],
                entry.data[CONF_KARTENNUMMER],
                user_input[CONF_PASSWORT],
                entry.data.get(CONF_MANDANT),
            )
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORT: user_input[CONF_PASSWORT]}
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"kartennummer": entry.data[CONF_KARTENNUMMER]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "SchulessenOptionsFlow":
        return SchulessenOptionsFlow(config_entry)


class SchulessenOptionsFlow(OptionsFlow):
    def __init__(self, config_entry: ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = max(
            self._config_entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL_MINUTES),
            MIN_SCAN_INTERVAL_MINUTES,
        )
        current_switch_hour = self._config_entry.options.get(CONF_SWITCH_HOUR, DEFAULT_SWITCH_HOUR)
        schema = vol.Schema(
            {
                vol.Optional("scan_interval", default=current_interval): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL_MINUTES)
                ),
                vol.Optional(CONF_SWITCH_HOUR, default=current_switch_hour): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=23)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
