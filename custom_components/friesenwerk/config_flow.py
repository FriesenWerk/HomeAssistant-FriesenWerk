"""Config and options flow for the FriesenWerk integration."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import FriesenWerkApi, FriesenWerkAuthError, FriesenWerkError, FriesenWerkNoTariffError
from .const import CONF_URL, CONF_VAT, DEFAULT_URL, DEFAULT_VAT, DOMAIN
from .coordinator import FriesenWerkConfigEntry

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class FriesenWerkConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a contract with the API key from the customer portal."""

    VERSION = 1

    async def _validate(self, url: str, api_key: str) -> tuple[dict[str, str], dict[str, Any] | None]:
        api = FriesenWerkApi(async_get_clientsession(self.hass), url, api_key)
        try:
            return {}, await api.async_get_prices()
        except FriesenWerkAuthError:
            return {"base": "invalid_auth"}, None
        except FriesenWerkNoTariffError:
            return {"base": "no_tariff"}, None
        except FriesenWerkError:
            return {"base": "cannot_connect"}, None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            url = user_input[CONF_URL].strip()
            await self.async_set_unique_id(hashlib.sha256(api_key.encode()).hexdigest()[:16])
            self._abort_if_unique_id_configured()
            errors, data = await self._validate(url, api_key)
            if not errors:
                name = (data or {}).get("tariff", {}).get("name") or "Dynamischer Tarif"
                return self.async_create_entry(
                    title=f"FriesenWerk {name}",
                    data={CONF_API_KEY: api_key, CONF_URL: url},
                    options={CONF_VAT: DEFAULT_VAT},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): KEY_SELECTOR,
                    vol.Required(CONF_URL, default=DEFAULT_URL): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            errors, _ = await self._validate(entry.data.get(CONF_URL, DEFAULT_URL), api_key)
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: api_key})

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: FriesenWerkConfigEntry) -> FriesenWerkOptionsFlow:
        return FriesenWerkOptionsFlow()


class FriesenWerkOptionsFlow(OptionsFlow):
    """VAT rate, like the `tax` field in evcc. 0 shows net prices."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_VAT,
                        default=self.config_entry.options.get(CONF_VAT, DEFAULT_VAT),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=0, max=100, step=0.1, unit_of_measurement="%", mode=NumberSelectorMode.BOX
                        )
                    ),
                }
            ),
        )
