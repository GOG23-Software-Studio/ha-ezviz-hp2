"""Dedicated EZVIZ cloud session for this integration."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from homeassistant.core import HomeAssistant
from pyezvizapi.client import EzvizClient
from pyezvizapi.exceptions import EzvizAuthTokenExpired, EzvizAuthVerificationCode

from .api import EzvizApiError, Session

AUTH_ERRORS = (EzvizAuthTokenExpired, EzvizAuthVerificationCode)


class EzvizSession:
    """Adapt an integration-owned client to the live-view API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: EzvizClient,
        token: dict,
        save_token: Callable[[dict], None],
        request_reauth: Callable[[], None],
    ) -> None:
        self._hass = hass
        self._client = client
        self._token = token
        self._save_token = save_token
        self._request_reauth = request_reauth
        self._lock = asyncio.Lock()

    def current(self) -> Session:
        return Session(self._token["api_url"], self._client.feature_code, self._token["session_id"])

    async def refresh(self) -> None:
        observed = self._token
        async with self._lock:
            if observed is not self._token:
                return
            try:
                token = await self._hass.async_add_executor_job(self._client.login)
            except AUTH_ERRORS:
                self._request_reauth()
                raise EzvizApiError("reauth_required", "Sign in again to EZVIZ HP2") from None
            self._token = dict(token)
            self._save_token(self._token)

    async def close(self) -> None:
        async with self._lock:
            await self._hass.async_add_executor_job(self._client.close_session)
