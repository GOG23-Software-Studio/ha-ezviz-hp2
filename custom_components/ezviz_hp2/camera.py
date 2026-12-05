"""Live camera entities: stream_source points at the local relay and Home Assistant's stream builds the HLS."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.components.image.const import DATA_COMPONENT as IMAGE_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizLiveConfigEntry, EzvizLiveData
from .api import LiveChannel
from .auth import camera_verification_code
from .const import (CONF_ALLOW_WEBRTC, CONF_AREA_SYNCED, CONF_STREAM_TYPE, CONF_VERIFICATION_CODE,
                    DEFAULT_ALLOW_WEBRTC, DEFAULT_STREAM_TYPE, DOMAIN, EZVIZ_DOMAIN)
from .hub import LiveHub, Opened
from .image_crypto import PsVideoDecryptor
from .ysproto import StreamError, open_live

_LOGGER = logging.getLogger(__name__)

SNAPSHOT_FIRST = 8  # seconds after opening: past the first keyframe
SNAPSHOT_EVERY = 20


async def async_setup_entry(hass: HomeAssistant, entry: EzvizLiveConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    data = entry.runtime_data
    stream_type = int(entry.options.get(CONF_STREAM_TYPE, DEFAULT_STREAM_TYPE))
    allow_webrtc = entry.options.get(CONF_ALLOW_WEBRTC, DEFAULT_ALLOW_WEBRTC)
    verification_code = entry.options.get(CONF_VERIFICATION_CODE, "").strip()
    async_add_entities(EzvizLiveCamera(data, ch, stream_type, allow_webrtc, verification_code)
                       for ch in data.channels.values())


def _copy_area_once(hass: HomeAssistant, entry: EzvizLiveConfigEntry, serial: str) -> None:
    """Put a new linked device in the area of the core ezviz device, once; later changes are the user's."""
    done = entry.data.get(CONF_AREA_SYNCED, [])
    if serial in done:
        return
    reg = dr.async_get(hass)
    ours = reg.async_get_device_by_identifier((EZVIZ_DOMAIN, serial), entry.entry_id)
    if ours is None:
        return
    core = reg.async_get_device_by_identifier((EZVIZ_DOMAIN, serial), entry.runtime_data.ezviz_entry_id)
    if core and core.area_id and not ours.area_id:
        reg.async_update_device(ours.id, area_id=core.area_id)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_AREA_SYNCED: sorted({*done, serial})})


class EzvizLiveCamera(Camera):
    _attr_has_entity_name = True
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, data: EzvizLiveData, ch: LiveChannel, stream_type: int, allow_webrtc: bool,
                 verification_code: str) -> None:
        super().__init__()
        self._data = data
        self._ch = ch
        self._stream_type = stream_type
        self._allow_webrtc = allow_webrtc
        self._verification_code = verification_code
        self._last_image: bytes | None = None
        self._last_decode_error: str | None = None
        self._decoded_frames = 0
        self._session_decoded_frames = 0
        self._first_frame_seconds: float | None = None
        self._last_transport_state = "idle"
        self._snapper: asyncio.Task | None = None
        self._attr_unique_id = ch.key
        if ch.channels_on_device > 1:
            self._attr_translation_key = "live_channel"
            self._attr_translation_placeholders = {"channel": ch.channel_name}
        else:
            self._attr_translation_key = "live"
        # Since HA 2026.8 every config entry owns its own device. Sharing the core ezviz identifier (and the MAC)
        # makes ours a *linked device* of the one the core integration creates.
        self._attr_device_info = DeviceInfo(
            identifiers={(EZVIZ_DOMAIN, ch.serial)},
            connections={(dr.CONNECTION_NETWORK_MAC, dr.format_mac(ch.mac))} if ch.mac else set(),
            name=ch.device_name,
            manufacturer="EZVIZ",
            model=ch.model,
            model_id=ch.model_id,
            sw_version=ch.firmware or None,
        )
        self._hub = LiveHub(ch.key, self._open, data.client_key,
                            ffmpeg_path=data.relay.ffmpeg_path, on_change=self._hub_changed)
        data.relay.add(self._hub)

    # --- opening -------------------------------------------------------------------

    async def _open(self) -> Opened:
        """Fresh VTM data from the pagelist and a fresh token; one retry with new tokens."""
        cloud = self._data.cloud
        for attempt in (1, 2):
            ch = (await cloud.channels())[self._ch.key]
            transform = self._image_decryptor(ch)
            try:
                stream = await open_live(
                    vtm_host=ch.vtm_host, vtm_port=ch.vtm_port, server_key=ch.vtm_key,
                    key_version=ch.vtm_key_version, client_key=self._data.client_key, serial=ch.serial,
                    channel=ch.channel, stream=self._stream_type, token=await cloud.stream_token(),
                    biz=ch.stream_biz)
                return Opened(stream, transform)
            except StreamError as err:
                if attempt == 2:
                    raise
                # Keep request details, URLs, and session data out of logs.
                _LOGGER.debug("%s: %s; retrying with fresh tokens", self._ch.key, type(err).__name__)
                cloud.drop_tokens()
        raise AssertionError("unreachable")

    def _image_decryptor(self, ch: LiveChannel):
        """Decrypt device-level image encryption only when a local code was provided.

        Do not block opening VTM/VTDU based solely on EZVIZ's encryption flag. The
        previously tested stream path worked without asking for this code, and the
        image-decryption helper has not been verified against a live HP2 stream.
        We should first establish whether HA can decode the direct cloud stream.
        """
        if not ch.image_encrypted:
            return None
        code = camera_verification_code(self.hass, ch.serial) or self._verification_code
        if not code:
            return None
        return PsVideoDecryptor(code).feed

    # --- state ---------------------------------------------------------------------

    def _hub_changed(self) -> None:
        if not self.hass:
            return
        state = self._hub.status.state
        if state == "opening" and self._last_transport_state != "opening":
            self._session_decoded_frames = 0
            self._first_frame_seconds = None
            self._last_decode_error = None
        self._last_transport_state = state
        if state == "streaming" and (self._snapper is None or self._snapper.done()):
            self._snapper = self.hass.async_create_background_task(
                self._snap_while_streaming(), f"ezviz_hp2 snapshot {self._ch.key}")
        self.async_write_ha_state()

    def _stream_live(self) -> bool:
        # HA's stream must be reading from the relay; otherwise async_get_image would restart it and wake the device
        return bool(self.stream) and self._hub.status.state == "streaming" and self._hub.viewers > 0

    async def _snap_while_streaming(self) -> None:
        """Keep a recent frame so the thumbnail stays useful after the device goes back to sleep."""
        await asyncio.sleep(SNAPSHOT_FIRST)
        while self._stream_live():
            await self._read_live_image()
            await asyncio.sleep(SNAPSHOT_EVERY)

    async def _read_live_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        """Record only images decoded by HA; an open cloud transport alone is not proof of usable video."""
        try:
            image = await self.stream.async_get_image(width, height)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - this is diagnostic state, not a reason to kill the live stream
            self._last_decode_error = type(err).__name__
            return None
        if not image or not image.startswith(b"\xff\xd8"):
            self._last_decode_error = "NoValidJpegFrame"
            return None
        if self._session_decoded_frames == 0 and self._hub.status.session_started is not None:
            self._first_frame_seconds = round(time.time() - self._hub.status.session_started, 1)
        self._session_decoded_frames += 1
        self._decoded_frames += 1
        self._last_image = image
        self._last_decode_error = None
        return image

    async def _motion_image(self) -> bytes | None:
        """Before the first session: the last motion picture the core ezviz integration exposes for the device."""
        device = dr.async_get(self.hass).async_get_device_by_identifier(
            (EZVIZ_DOMAIN, self._ch.serial), self._data.ezviz_entry_id)
        component = self.hass.data.get(IMAGE_COMPONENT)
        if not device or not component:
            return None
        for entry in er.async_entries_for_device(er.async_get(self.hass), device.id):
            if entry.domain == "image" and entry.platform == EZVIZ_DOMAIN and (
                    ent := component.get_entity(entry.entity_id)):
                return await ent.async_image()
        return None

    # --- Camera API ----------------------------------------------------------------

    async def stream_source(self) -> str | None:
        return self._data.relay.url(self._ch.key)

    async def _async_get_supported_webrtc_provider(self, fn):
        # the streams are often HEVC: HLS only unless the user opts in, so go2rtc does not take the camera
        if not self._allow_webrtc:
            return None
        return await super()._async_get_supported_webrtc_provider(fn)

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        # Keep the camera view blank while idle/opening; never expose a stale motion thumbnail.
        # Return only a JPEG decoded from the current live session.
        if not self._stream_live():
            return None
        return await self._read_live_image(width, height)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # the device is registered by now
        _copy_area_once(self.hass, self.platform.config_entry, self._ch.serial)

    async def async_will_remove_from_hass(self) -> None:
        await self._hub.stop()
        await super().async_will_remove_from_hass()

    @property
    def is_streaming(self) -> bool:
        return self._hub.status.state == "streaming"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self._hub.status
        if s.state in {"opening", "streaming"}:
            frame_status = "decoded" if self._session_decoded_frames else "waiting_for_decoded_frame"
        elif self._last_image:
            frame_status = "last_valid_frame_available"
        else:
            frame_status = "no_valid_frame"
        return {
            # `live_state=streaming` means the cloud transport is open. `frame_status` reports actual HA decoding.
            "live_state": s.state,
            "frame_status": frame_status,
            "decoded_frames_total": self._decoded_frames,
            "decoded_frames_this_session": self._session_decoded_frames,
            "first_frame_seconds": self._first_frame_seconds,
            "last_frame_error": self._last_decode_error,
            "viewers": self._hub.viewers,
            "retry_after_seconds": self._hub.retry_after,
            "last_open_seconds": s.last_open_seconds,
            "last_error": s.last_error,
            "input_bytes": s.session_bytes,
            "output_bytes": s.mux_bytes,
            "stream_type": "main" if self._stream_type == 1 else "sub",
            "max_session_seconds": None,
        }
