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
from homeassistant.data_entry_flow import section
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

# Collapsed section below the list with a text field for a portal that is
# not in the list. Neither is ever stored as is; the result ends up in
# CONF_BASE_URL.
SECTION_CUSTOM = "custom"
CONF_CUSTOM_URL = "custom_url"


def _portal_label(name: str, url: str, tested: bool) -> str:
    """List entry: name (with a thin check mark if tested) and host."""
    host = url.removeprefix("https://")
    return f"{name} ✓ · {host}" if tested else f"{name} · {host}"


# No default on purpose: every user has to pick or type their own portal,
# otherwise credentials could end up at somebody else's instance.
BASE_URL_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(value=url, label=_portal_label(name, url, tested))
            for name, url, tested in sorted(KNOWN_INSTANCES, key=lambda i: i[0].casefold())
        ],
        sort=False,
        mode=selector.SelectSelectorMode.DROPDOWN,
    )
)

STEP_USER_SCHEMA = vol.Schema(
    {
        # Optional on purpose: the frontend preselects the first option of a
        # *required* select field. The flow itself requires a portal.
        vol.Optional(CONF_BASE_URL): BASE_URL_SELECTOR,
        vol.Optional(SECTION_CUSTOM): section(
            vol.Schema(
                {
                    vol.Optional(CONF_CUSTOM_URL): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
                    ),
                }
            ),
            {"collapsed": True},
        ),
    }
)

STEP_CREDENTIALS_SCHEMA = vol.Schema(
    {
        # Optional and empty: "Für wen?" reads oddly with a prefilled
        # "Schulessen". Left empty, the entry falls back to DEFAULT_NAME.
        vol.Optional(CONF_NAME): str,
        vol.Required(CONF_KARTENNUMMER): str,
        vol.Required(CONF_PASSWORT): PASSWORD_SELECTOR,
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

    _base_url: str

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 1: which ordering portal."""
        errors: dict[str, str] = {}

        if user_input is not None:
            selected = (user_input.get(CONF_BASE_URL) or "").strip()
            custom = ((user_input.get(SECTION_CUSTOM) or {}).get(CONF_CUSTOM_URL) or "").strip()
            if selected and custom:
                errors["base"] = "url_both"
            elif not selected and not custom:
                errors["base"] = "url_required"
            elif (base_url := _normalize_base_url(custom or selected)) is None:
                errors["base"] = "invalid_url"
            else:
                self._base_url = base_url
                return await self.async_step_credentials()

        return self.async_show_form(
            step_id="user",
            # Keep what was entered when the form is shown again after an error.
            data_schema=self.add_suggested_values_to_schema(STEP_USER_SCHEMA, user_input or {}),
            errors=errors,
        )

    def _portal_name(self) -> str:
        """Name of the chosen portal for the step title, else its host."""
        for name, url, _ in KNOWN_INSTANCES:
            if url == self._base_url:
                return name
        return urlsplit(self._base_url).netloc

    async def async_step_credentials(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 2: for whom, card number and password."""
        errors: dict[str, str] = {}

        if user_input is not None:
            kartennummer = user_input[CONF_KARTENNUMMER].strip()
            await self.async_set_unique_id(f"{self._base_url}_{kartennummer}")
            self._abort_if_unique_id_configured()
            error = await self._async_check_login(
                self._base_url, kartennummer, user_input[CONF_PASSWORT], None
            )
            if error:
                errors["base"] = error
            else:
                # The name only lives in the entry title (renamable in the UI).
                title = (user_input.get(CONF_NAME) or "").strip() or DEFAULT_NAME
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_BASE_URL: self._base_url,
                        CONF_KARTENNUMMER: kartennummer,
                        CONF_PASSWORT: user_input[CONF_PASSWORT],
                    },
                )

        return self.async_show_form(
            step_id="credentials",
            data_schema=self.add_suggested_values_to_schema(
                STEP_CREDENTIALS_SCHEMA,
                {k: v for k, v in (user_input or {}).items() if k != CONF_PASSWORT},
            ),
            errors=errors,
            description_placeholders={"portal": self._portal_name()},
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
