"""EZVIZ HP2: cloud live view (VTM/VTDU) for EZVIZ cameras, served to Home Assistant's stream component."""

from __future__ import annotations

import asyncio
import shutil
from dataclasses import dataclass

import aiohttp
from cryptography.hazmat.primitives.asymmetric import ec

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from pyezvizapi.client import EzvizClient
from pyezvizapi.exceptions import PyEzvizError
from requests.exceptions import RequestException
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EzvizApiError, EzvizCloud, LiveChannel
from .auth import EzvizSession
from .const import CONF_CLIENT_KEY, CONF_FEATURE_CODE, CONF_TOKEN
from .ecdh import client_key_from_pem
from .hub import RelayServer

PLATFORMS = [Platform.CAMERA]


@dataclass
class EzvizLiveData:
    session: EzvizSession
    cloud: EzvizCloud
    channels: dict[str, LiveChannel]
    relay: RelayServer
    client_key: ec.EllipticCurvePrivateKey


type EzvizLiveConfigEntry = ConfigEntry[EzvizLiveData]


async def async_setup_entry(hass: HomeAssistant, entry: EzvizLiveConfigEntry) -> bool:
    if CONF_TOKEN not in entry.data:
        raise ConfigEntryAuthFailed("Sign in to EZVIZ HP2 to upgrade the existing entry")

    ffmpeg_path = await hass.async_add_executor_job(shutil.which, "ffmpeg")
    if not ffmpeg_path:
        raise ConfigEntryNotReady("Home Assistant's FFmpeg executable was not found")

    token = entry.data[CONF_TOKEN]
    client = await hass.async_add_executor_job(
        lambda: EzvizClient(token=dict(token), feature_code=entry.data[CONF_FEATURE_CODE])
    )

    def save_token(updated: dict) -> None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_TOKEN: updated})

    session = EzvizSession(hass, client, token, save_token, lambda: entry.async_start_reauth(hass))
    cloud = EzvizCloud(async_get_clientsession(hass), session)
    try:
        channels = await cloud.channels()
    except EzvizApiError as err:
        await session.close()
        if err.code == "reauth_required":
            raise ConfigEntryAuthFailed("Sign in again to EZVIZ HP2") from None
        raise ConfigEntryNotReady("Unable to load EZVIZ HP2 channels") from None
    except (aiohttp.ClientError, RequestException, PyEzvizError, TimeoutError):
        await session.close()
        raise ConfigEntryNotReady("Unable to connect to the EZVIZ cloud") from None

    client_key = await hass.async_add_executor_job(client_key_from_pem, entry.data[CONF_CLIENT_KEY])
    relay = RelayServer(ffmpeg_path)
    await relay.start()
    entry.runtime_data = EzvizLiveData(session, cloud, channels, relay, client_key)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EzvizLiveConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await asyncio.shield(entry.runtime_data.relay.stop())
        await entry.runtime_data.session.close()
    return unloaded
