"""Set up and reauthenticate a dedicated EZVIZ HP2 cloud account."""

from __future__ import annotations

from functools import partial
from typing import Any
from uuid import uuid4

import voluptuous as vol
from pyezvizapi.client import EzvizClient
from pyezvizapi.exceptions import EzvizAuthTokenExpired, EzvizAuthVerificationCode, PyEzvizError
from requests.exceptions import RequestException

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector, SelectSelectorConfig, SelectSelectorMode,
    TextSelector, TextSelectorConfig, TextSelectorType,
)

from .const import (
    CONF_ALLOW_WEBRTC, CONF_CLEAR_VERIFICATION_CODE, CONF_CLIENT_KEY, CONF_EZVIZ_ENTRY_ID,
    CONF_FEATURE_CODE, CONF_STREAM_TYPE, CONF_TOKEN, CONF_VERIFICATION_CODE,
    DEFAULT_ALLOW_WEBRTC, DEFAULT_STREAM_TYPE, DOMAIN,
)
from .ecdh import new_client_key_pem

DEFAULT_URL = "apiieu.ezvizlife.com"
REGIONS = {"europe": DEFAULT_URL, "russia": "apirus.ezvizru.com", "americas": "apiius.ezvizlife.com"}
CONF_MFA_CODE = "mfa_code"


class EzvizLiveConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    _client: EzvizClient | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._credentials("user", user_input)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._credentials("reauth_confirm", user_input)

    async def _credentials(self, step: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        entry = self._get_reauth_entry() if step == "reauth_confirm" else None
        existing = entry.data if entry else {}
        errors = {}
        if user_input is not None:
            self._username = user_input[CONF_USERNAME].strip()
            self._url = REGIONS[user_input[CONF_URL]]
            self._feature_code = existing.get(CONF_FEATURE_CODE) or uuid4().hex
            if existing.get(CONF_USERNAME, self._username).casefold() != self._username.casefold():
                errors["base"] = "wrong_account"
            else:
                return await self._login(step, password=user_input[CONF_PASSWORD])

        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({
                vol.Required(CONF_USERNAME, default=existing.get(CONF_USERNAME, "")): TextSelector(),
                vol.Required(CONF_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_URL, default=next(
                    (region for region, host in REGIONS.items() if host == existing.get(CONF_URL)),
                    "europe",
                )): SelectSelector(SelectSelectorConfig(options=list(REGIONS), translation_key="region")),
            }),
            errors=errors,
        )

    async def async_step_mfa(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await self._login("mfa", code=user_input[CONF_MFA_CODE].strip())
        return self._mfa_form()

    def _mfa_form(self, error: str | None = None) -> ConfigFlowResult:
        return self.async_show_form(
            step_id="mfa",
            data_schema=vol.Schema({
                vol.Required(CONF_MFA_CODE): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }),
            errors={"base": error} if error else {},
        )

    async def _login(
        self, step: str, *, password: str | None = None, code: str | None = None
    ) -> ConfigFlowResult:
        def login() -> dict:
            if password is not None:
                self._client = EzvizClient(
                    self._username, password, self._url, feature_code=self._feature_code
                )
            return dict(self._client.login(sms_code=code, request_mfa=code is None))

        try:
            token = await self.hass.async_add_executor_job(login)
        except EzvizAuthVerificationCode:
            return self._mfa_form("invalid_auth" if code is not None else None)
        except EzvizAuthTokenExpired:
            error = "invalid_auth"
        except (RequestException, OSError):
            error = "cannot_connect"
        except PyEzvizError:
            error = "invalid_auth"
        else:
            await self._close_client()
            return await self._finish(token)

        if step == "mfa":
            return self._mfa_form(error)
        await self._close_client()
        result = await self._credentials(step, None)
        result["errors"] = {"base": error}
        return result

    async def _close_client(self) -> None:
        if self._client is not None:
            client, self._client = self._client, None
            await self.hass.async_add_executor_job(client.close_session)

    async def _finish(self, token: dict) -> ConfigFlowResult:
        unique_id = f"{token['api_url']}:{self._username.casefold()}"
        await self.async_set_unique_id(unique_id)
        data = {
            CONF_USERNAME: self._username,
            CONF_URL: self._url,
            CONF_FEATURE_CODE: self._feature_code,
            CONF_TOKEN: token,
        }
        if self.source == "reauth":
            entry = self._get_reauth_entry()
            if any(other.entry_id != entry.entry_id and other.unique_id == unique_id
                   for other in self._async_current_entries()):
                return self.async_abort(reason="already_configured")
            if CONF_TOKEN in entry.data and entry.unique_id != unique_id:
                return self.async_abort(reason="wrong_account")
            updated = {**entry.data, **data}
            updated.pop(CONF_EZVIZ_ENTRY_ID, None)
            return self.async_update_reload_and_abort(entry, data=updated, unique_id=unique_id)

        self._abort_if_unique_id_configured()
        data[CONF_CLIENT_KEY] = await self.hass.async_add_executor_job(new_client_key_pem)
        return self.async_create_entry(title="EZVIZ HP2", data=data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> EzvizLiveOptionsFlow:
        return EzvizLiveOptionsFlow()


class EzvizLiveOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            options = {**self.config_entry.options,
                       CONF_STREAM_TYPE: int(user_input[CONF_STREAM_TYPE]),
                       CONF_ALLOW_WEBRTC: user_input[CONF_ALLOW_WEBRTC]}
            if user_input.get(CONF_CLEAR_VERIFICATION_CODE):
                options.pop(CONF_VERIFICATION_CODE, None)
            elif code := user_input.get(CONF_VERIFICATION_CODE, "").strip():
                options[CONF_VERIFICATION_CODE] = code
            options.pop(CONF_CLEAR_VERIFICATION_CODE, None)
            return self.async_create_entry(data=options)
        opts = self.config_entry.options
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required(CONF_STREAM_TYPE, default=str(opts.get(CONF_STREAM_TYPE, DEFAULT_STREAM_TYPE))):
                SelectSelector(SelectSelectorConfig(options=["1", "2"], translation_key=CONF_STREAM_TYPE,
                                                    mode=SelectSelectorMode.LIST)),
            vol.Required(CONF_ALLOW_WEBRTC, default=opts.get(CONF_ALLOW_WEBRTC, DEFAULT_ALLOW_WEBRTC)): bool,
            vol.Optional(CONF_VERIFICATION_CODE): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Optional(CONF_CLEAR_VERIFICATION_CODE, default=False): bool,
        }))
