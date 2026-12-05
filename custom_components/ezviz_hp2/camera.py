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

    # --- Camewën­¢G§²ÚîÆ­yÒ6VÆbåö÷VæW"Ò÷VæW ¢6VÆbåö6Æ–VçEö¶W’Ò6Æ–VçEö¶W¢6VÆbåöff×Vu÷F‚Òff×Vu÷F€¢6VÆbåöw&6RÂ6VÆbåö¶VWÆ—fRÂ6VÆbåöÖ‚Òw&6RÂ¶VWÆ—fRÂÖ…÷6V6öæG0¢6VÆbåööåö6†ævRÒöåö6†ævP¢6VÆbå÷7V'3¢6WE¶7–æ6–òåVWVU¶'—FW2ÂæöæUÕÒÒ6WB‚¢6VÆbåö66†S¢Æ—7E¶'—FW5ÒÒµÐ¢6VÆbåö66†U÷6—¦RÒ ¢6VÆbå÷F6³¢7–æ6–òåF6²ÂæöæRÒæöæP¢6VÆbå÷7F÷W#¢7–æ6–òåF–ÖW$†æFÆRÂæöæRÒæöæP¢6VÆbå÷&WG'•öæ÷Eö&Vf÷&RÒã ¢6VÆbåö×W…ö'—FW2Ò ¢6VÆbç7FGW2Ò‡V%7FGW2‚ ¢&÷W'G¢FVbf–WvW'2‡6VÆb’Óâ–çC ¢&WGW&âÆVâ‡6VÆbå÷7V'2 ¢&÷W'G¢FVb&WG'•ögFW"‡6VÆb’Óâ–çC ¢""%6V6öæG2VçF–Âæ÷F†W"6Æ÷VBGFV×B—2ÆÆ÷vVBgFW"f–ÆVBöæò×f–FVò6W76–öââ"" ¢&WGW&âÖ‚ƒÂÖF‚æ6V–Â‡6VÆbå÷&WG'•öæ÷Eö&Vf÷&RÒF–ÖRæÖöæ÷Föæ–2‚’’ ¢FVbö6†ævVB‡6VÆbÂ¢¦6†ævW2’ÓâæöæS ¢f÷"²Âb–â6†ævW2æ—FV×2‚“ ¢6WFGG"‡6VÆbç7FGW2Â²Âb¢–b6VÆbåööåö6†ævS ¢6VÆbåööåö6†ævR‚ ¢7–æ2FVb7V'67&–&R‡6VÆb’Óâ7–æ4—FW&F÷%¶'—FW5Ó ¢VWVS¢7–æ6–òåVWVU¶'—FW2ÂæöæUÒÒ7–æ6–òåVWVR†Ö‡6—¦SÕTUTUôÄ”Ô•B¢f÷"6‡Væ²–â6VÆbåö66†S¢2ÆFR¦ö–æW'27F'BBF†RÆ7B¶W–g&ÖP¢VWVRçWEöæ÷v—B†6‡Væ²¢6VÆbå÷7V'2æFB‡VWVR¢–b6VÆbå÷7F÷W# ¢6VÆbå÷7F÷W"æ6æ6VÂ‚¢6VÆbå÷7F÷W"ÒæöæP¢–b6VÆbå÷F6²—2æöæR÷"6VÆbå÷F6²æFöæR‚“ ¢6VÆbå÷F6²Ò7–æ6–òævWE÷'Vææ–æuöÆö÷‚’æ7&VFU÷F6²‡6VÆbå÷'Vâ‚’ÂæÖSÖb&W§f—¥ö‡"·6VÆbæ¶W—Ò"¢G'“ ¢v†–ÆR†6‡Væ²£Òv—BVWVRævWB‚’’—2æ÷BæöæS ¢––VÆB6‡Væ°¢f–æÆÇ“ ¢6VÆbå÷7V'2æF—66&B‡VWVR¢–bæ÷B6VÆbå÷7V'2æB6VÆbå÷F6²æBæ÷B6VÆbå÷F6²æFöæR‚“ ¢6VÆbå÷7F÷W"Ò7–æ6–òævWE÷'Vææ–æuöÆö÷‚’æ6ÆÅöÆFW"‡6VÆbåöw&6RÂ6VÆbå÷7F÷ö–eö–FÆR ¢FVb÷7F÷ö–eö–FÆR‡6VÆb’ÓâæöæS ¢6VÆbå÷7F÷W"ÒæöæP¢–bæ÷B6VÆbå÷7V'2æB6VÆbå÷F6³ ¢6VÆbå÷F6²æ6æ6VÂ‚ ¢7–æ2FVb7F÷‡6VÆb’ÓâæöæS ¢–b6VÆbå÷F6³ ¢6VÆbå÷F6²æ6æ6VÂ‚¢G'“ ¢v—B6VÆbå÷F6°¢W†6WB7–æ6–òä6æ6VÆÆVDW'&÷# ¢70 ¢FVb÷V&Æ—6‚‡6VÆbÂ6‡Væ³¢'—FW2’ÓâæöæS ¢–bæ÷B6VÆbåöff×Vu÷F‚æB4Ò–â6‡Væ³ ¢6VÆbåö66†RÂ6VÆbåö66†U÷6—¦RÒµÒÂ ¢6VÆbåö66†RæVæB†6‡Væ²¢6VÆbåö66†U÷6—¦R³ÒÆVâ†6‡Væ²¢v†–ÆR6VÆbåöff×Vu÷F‚æB6VÆbåö66†U÷6—¦Râ44„UôÄ”Ô•BæB6VÆbåö66†S ¢6VÆbåö66†U÷6—¦RÓÒÆVâ‡6VÆbåö66†Rç÷ƒ’¢f÷"VWVR–âÆ—7B‡6VÆbå÷7V'2“ ¢G'“ ¢VWVRçWEöæ÷v—B†6‡Væ²¢W†6WB7–æ6–òåVWVTgVÆÃ¢27FÆÆVB&VFW#¢G&÷öæÇ’F†BöæP¢ôÄôttU"çv&æ–ær‚"W3¢G&÷–ær7FÆÆVB&VFW""Â6VÆbæ¶W’¢6VÆbå÷7V'2æF—66&B‡VWVR¢VWVRævWEöæ÷v—B‚¢VWVRçWEöæ÷v—B„æöæR ¢7–æ2FVb÷'Vâ‡6VÆb’ÓâæöæS ¢÷VæVC¢÷VæVBÂæöæRÒæöæP¢ff×Vs¢7–æ6–òç7V'&ö6W72å&ö6W72ÂæöæRÒæöæP¢÷WGWE÷F6³¢7–æ6–òåF6²ÂæöæRÒæöæP¢f–ÆVBÒfÇ6P¢CÒF–ÖRæÖöæ÷Föæ–2‚¢6VÆbåö×W…ö'—FW2Ò ¢6VÆbåö6†ævVB‡7FFSÒ&÷Væ–ær"ÂÆ7EöW'&÷#ÔæöæRÂ6W76–öåö'—FW3ÓÂ×W…ö'—FW3Ó¢G'“ ¢÷VæVBÒv—B6VÆbåö÷VæW"‚¢7G&VÒÂ6öæâÒ÷VæVBç7G&VÒÂ÷VæVBç7G&VÒæ6öæà¢–b6VÆbåöff×Vu÷Fƒ ¢ff×VrÒv—B7–æ6–òæ7&VFU÷7V'&ö6W75öW†V2€¢6VÆbåöff×Vu÷F‚À¢"Ö†–FUö&ææW""Â"ÖÆövÆWfVÂ"Â&W'&÷""À¢"ÖffÆw2"Â"¶vVçG2¶F—66&F6÷''WB"À¢"Öb"Â&×Vr"Â"Ö’"Â'—S£"À¢"ÖÖ"Â#§c£"Â"Öâ"Â"Ö3§b"Â&Æ–'ƒ#cB"Â"×&W6WB"Â'VÇG&f7B"À¢"×GVæR"Â'¦W&öÆFVæ7’"Â"×—…öf×B"Â'—WcC#"À¢"Ö×VwG5öfÆw2"Â"·&W6VæEö†VFW'2"Â"ÖfÇW6…÷6¶WG2"Â#"À¢"Ö×W†FVÆ’"Â#"Â"Ö×W‡&VÆöB"Â#"Â"Öb"Â&×VwG2"Â'—S£"À¢7FF–ãÖ7–æ6–òç7V'&ö6W72å•RÀ¢7FF÷WCÖ7–æ6–òç7V'&ö6W72å•RÀ¢7FFW'#Ö7–æ6–òç7V'&ö6W72äDUdåTÄÂÀ¢¢÷WGWE÷F6²Ò7–æ6–òæ7&VFU÷F6²‡6VÆbå÷&VEö×VwG2†ff×Vr’ÂæÖSÖb&W§f—¥ö‡"×W‚·6VÆbæ¶W—Ò"¢VÆ6VBÒ&÷VæB‡F–ÖRæÖöæ÷Föæ–2‚’ÒCÂ¢6VÆbåö6†ævVB‡7FFSÒ'7G&VÖ–ær"ÂÆ7Eö÷Vå÷6V6öæG3ÖVÆ6VBÂ6W76–öå÷7F'FVC×F–ÖRçF–ÖR‚’À¢gFGS×7G&VÒçgFGRÂVæ7'—FVE÷G&ç7÷'C×7G&VÒæVæ7'—FVB¢ôÄôttU"æ–æfò‚"W3¢Æ—fRf–Wr÷Vâ–âRãb2f–W2"Â6VÆbæ¶W’ÂVÆ6VBÂ7G&VÒçgFGR¢ÖVF–ÒÖVF–FV7'—F÷"‡6VÆbåö6Æ–VçEö¶W’¢¶ö&öG’Ò¶VWÆ—fUö&öG’‡7G&VÒç7G&V×76â¢Æ7Eö¶ÒF–ÖRæÖöæ÷Föæ–2‚¢F÷FÂÒ ¢v†–ÆR6VÆbåöÖ‚—2æöæR÷"F–ÖRæÖöæ÷Föæ–2‚’ÒCÂ6VÆbåöÖƒ ¢–bF–ÖRæÖöæ÷Föæ–2‚’ÒÆ7Eö¶ãÒ6VÆbåö¶VWÆ—fS ¢6öæâç6VæB„´TUÄ•dUõ$UÂ¶ö&öG’¢v—B6öæâçw&—FW"æG&–â‚¢Æ7Eö¶ÒF–ÖRæÖöæ÷Föæ–2‚¢g&ÖRÒv—B7–æ6–òçv—Eöf÷"†6öæâç&V7b‚’Â$T5eõD”ÔTõUB¢–bg&ÖRæ¶–æBÓÒEôÔTD” ¢–ÆöBÒg&ÖRæ&öG¢VÆ–bg&ÖRæ¶–æBÓÒEôÔTD”ôTä3 ¢G'“ ¢–ÆöBÒÖVF–æfVVB†g&ÖRæ&öG’¢W†6WBV6F„W'&÷"2W'# ¢ôÄôttU"æFV'Vr‚"W3¢ÖVF–6¶WBG&÷VC¢W2"Â6VÆbæ¶W’ÂW'"¢6öçF–çVP¢VÇ6S ¢6öçF–çVP¢–b–ÆöBæB÷VæVBçG&ç6f÷&Ó ¢–ÆöBÒ÷VæVBçG&ç6f÷&Ò‡–ÆöB¢–b–ÆöC ¢F÷FÂ³ÒÆVâ‡–ÆöB¢–bff×VræBff×Vrç7FF–ã ¢ff×Vrç7FF–âçw&—FR‡–ÆöB¢v—Bff×Vrç7FF–âæG&–â‚¢VÆ–bæ÷B6VÆbåöff×Vu÷Fƒ ¢272×F‡&÷Vv‚—2&WF–æVBf÷"—6öÆFVB&÷Fö6öÂFW7G3²„6WGW7WÆ–W2df×Vrà¢6VÆbå÷V&Æ—6‚‡–ÆöB¢6VÆbç7FGW2ç6W76–öåö'—FW2ÒF÷FÀ¢–b6VÆbåöÖ‚—2æ÷BæöæS ¢ôÄôttU"æ–æfò‚"W3¢6W76–öâÆ–Ö—BöbVB2&V6†VB"Â6VÆbæ¶W’Â6VÆbåöÖ‚¢W†6WB7–æ6–òä6æ6VÆÆVDW'&÷# ¢ôÄôttU"æFV'Vr‚"W3¢6W76–öâ6Æ÷6VB†æò&VFW'2’"Â6VÆbæ¶W’¢W†6WBW†6WF–öâ2W'#¢2æ÷¢$ÄSÒç’f–ÇW&R&V6öÖW27FGW2æBVæG2F†R&VFW'0¢2Fòæ÷BÆ6R6Æ÷VBW'&÷'2ÂU$Ç2ÂFö¶Vç2Â÷"&WVW7BFWF–Ç2–âVçF—G’GG&–'WFW2öF–væ÷7F–72à¢–b†6GG"†W'"Â'7FvR"’æB†6GG"†W'"Â'&W7VÇB"“ ¢2F†R—7&÷Fò&VgW6Â&W7VÇB—2çVÖW&–26W'fW"7FGW2Âæ÷B7&VFVçF–Â÷"U$Âà¢6fUöW'&÷"Òb'·G—R†W'"’åõöæÖUõ÷Ò‡¶W'"ç7FvWÓ¢¶W'"ç&W7VÇGÒ’ ¢VÇ6S ¢6öFRÒvWFGG"†W'"Â&6öFR"ÂæöæR¢6fUöW'&÷"Òb'·G—R†W'"’åõöæÖUõ÷Ò‡¶6öFWÒ’"–b6öFR—2æ÷BæöæRVÇ6RG—R†W'"’åõöæÖUõð¢ôÄôttU"çv&æ–ær‚"W3¢Æ—fRf–Wrf–ÆVB‚W2’"Â6VÆbæ¶W’Â6fUöW'&÷"¢6VÆbç7FGW2æÆ7EöW'&÷"Ò6fUöW'&÷ ¢f–ÆVBÒG'VP¢f–æÆÇ“ ¢–bff×Vs ¢–bff×Vrç7FF–âæBæ÷Bff×Vrç7FF–âæ—5ö6Æ÷6–ær‚“ ¢ff×Vrç7FF–âæ6Æ÷6R‚¢G'“ ¢v—Bff×Vrç7FF–âçv—Eö6Æ÷6VB‚¢W†6WB„'&ö¶Vå—TW'&÷"Â6öææV7F–öå&W6WDW'&÷"“ ¢70¢G'“ ¢v—B7–æ6–òçv—Eöf÷"†ff×Vrçv—B‚’ÂF–ÖV÷WCÓ2¢W†6WBF–ÖV÷WDW'&÷# ¢ff×Vræ¶–ÆÂ‚¢v—Bff×Vrçv—B‚¢–b÷WGWE÷F6³ ¢G'“ ¢v—B÷WGWE÷F6°¢W†6WB„'&ö¶Vå—TW'&÷"Â6öææV7F–öå&W6WDW'&÷"“ ¢ôÄôttU"æFV'Vr‚"W3¢Æö6Âdf×Vr÷WGWB—R6Æ÷6VB"Â6VÆbæ¶W’¢26Æ÷VBf–ÇW&R÷"6öææV7F–öâv—F†÷WB&V×W†VBf–FVò—2æ÷BW6&ÆR6W76–öâà¢2fö–Bv¶–ær&GFW'’6ÖW&&WVFVFÇ’v†Vâ„w2Æ–W"&V6öææV7G2öâf–ÇW&Rà¢–b6VÆbåöff×Vu÷F‚æB†f–ÆVB÷"†÷VæVBæB6VÆbåö×W…ö'—FW2ÓÒ’“ ¢6VÆbå÷&WG'•öæ÷Eö&Vf÷&RÒF–ÖRæÖöæ÷Föæ–2‚’²d”ÅU$Uô4ôôÄDõtà¢6VÆbç7FGW2æÆ7EöW'&÷"Ò6VÆbç7FGW2æÆ7EöW'&÷"÷"$æõf–FVô÷WGWB ¢–b÷VæVC ¢G'“ ¢÷VæVBç7G&VÒæ6öæâç6VæB…5Dõõ$UÂ¶VWÆ—fUö&öG’†÷VæVBç7G&VÒç7G&V×76â’¢W†6WBW†6WF–öã¢2æ÷¢$ÄS¢70¢÷VæVBç7G&VÒæ6öæâæ6Æ÷6R‚¢6VÆbåö66†RÂ6VÆbåö66†U÷6—¦RÒµÒÂ ¢f÷"VWVR–âÆ—7B‡6VÆbå÷7V'2“ ¢v†–ÆRæ÷BVWVRæV×G’‚“ ¢VWVRævWEöæ÷v—B‚¢VWVRçWEöæ÷v—B„æöæR¢6VÆbåö6†ævVB‡7FFSÒ&–FÆR"Â6W76–öå÷7F'FVCÔæöæR ¢7–æ2FVb÷&VEö×VwG2‡6VÆbÂ&ö6W73¢7–æ6–òç7V'&ö6W72å&ö6W72’ÓâæöæS ¢""%V&Æ—6‚Æ–væVBƒ‚Ö'—FRG&ç7÷'B×7G&VÒ6¶WG22df×Vr&öGV6W2F†VÒâ"" ¢–b&ö6W72ç7FF÷WB—2æöæS ¢&WGW&à¢VæF–ærÒ'—FV'&’‚¢v†–ÆRG'VS ¢6‡Væ²Òv—B&ö6W72ç7FF÷WBç&VB…E5õ$TEõ4•¤R¢–bæ÷B6‡Væ³ ¢'&V°¢VæF–æræW‡FVæB†6‡Væ²¢6ö×ÆWFU÷6—¦RÒÆVâ‡VæF–ær’Ò†ÆVâ‡VæF–ær’RE5õ4´UEõ4•¤R¢–b6ö×ÆWFU÷6—¦S ¢6VÆbåö×W…ö'—FW2³Ò6ö×ÆWFU÷6—¦P¢6VÆbç7FGW2æ×W…ö'—FW2Ò6VÆbåö×W…ö'—FW0¢6VÆbå÷V&Æ—6‚†'—FW2‡VæF–æu³¦6ö×ÆWFU÷6—¦UÒ’¢FVÂVæF–æu³¦6ö×ÆWFU÷6—¦UÐ  ¦6Æ72&VÆ•6W'fW# ¢""$…EEöâ#rãããöæÇ’Â&æFöÒ÷'BÂ6V7&WBF‚â""  ¢FVbõö–æ—Eõò‡6VÆbÂff×Vu÷Fƒ¢7G"ÂæöæRÒæöæR’ÓâæöæS ¢6VÆbåö‡V'3¢F–7E·7G"ÂÆ—fT‡V%ÒÒ·Ð¢6VÆbå÷6V7&WBÒ6V7&WG2çFö¶Vå÷W&Ç6fRƒb¢6VÆbæff×Vu÷F‚Òff×Vu÷F€¢6VÆbå÷'VææW#¢vV"ä'VææW"ÂæöæRÒæöæP¢6VÆbç÷'BÒ  ¢FVbFB‡6VÆbÂ‡V#¢Æ—fT‡V"’ÓâæöæS ¢6VÆbåö‡V'5¶‡V"æ¶W•ÒÒ‡V  ¢FVbW&Â‡6VÆbÂ¶W“¢7G"’Óâ7G# ¢&WGW&âb&‡GG¢òó#rããã§·6VÆbç÷'GÒ÷·6VÆbå÷6V7&WGÒ÷¶¶W—ÒçG2  ¢7–æ2FVb7F'B‡6VÆb’ÓâæöæS ¢ÒvV"äÆ–6F–öâ‚¢ç&÷WFW"æFEövWB‚"÷·6V7&WGÒ÷¶¶W—ÒçG2"Â6VÆbåö†æFÆR¢6VÆbå÷'VææW"ÒvV"ä'VææW"†Â66W75öÆösÔæöæRÂ†æFÆU÷6–væÇ3ÔfÇ6R¢v—B6VÆbå÷'VææW"ç6WGW‚¢6—FRÒvV"åD56—FR‡6VÆbå÷'VææW"Â##rããã"Â¢v—B6—FRç7F'B‚¢6VÆbç÷'BÒ6VÆbå÷'VææW"æFG&W76W5³Õ³Ð ¢7–æ2FVb7F÷‡6VÆb’ÓâæöæS ¢f÷"‡V"–â6VÆbåö‡V'2çfÇVW2‚“ ¢v—B‡V"ç7F÷‚¢–b6VÆbå÷'VææW# ¢v—B6VÆbå÷'VææW"æ6ÆVçW‚ ¢7–æ2FVbö†æFÆR‡6VÆbÂ&WVW7C¢vV"å&WVW7B’ÓâvV"å7G&VÕ&W7öç6S ¢–bæ÷B6V7&WG2æ6ö×&UöF–vW7B‡&WVW7BæÖF6…ö–æfõ²'6V7&WB%ÒÂ6VÆbå÷6V7&WB“ ¢&—6RvV"ä…EEæ÷Df÷Væ@¢‡V"Ò6VÆbåö‡V'2ævWB‡&WVW7BæÖF6…ö–æfõ²&¶W’%Ò¢–b‡V"—2æöæS ¢&—6RvV"ä…EEæ÷Df÷Væ@¢–b‡V"ç&WG'•ögFW# ¢&—6RvV"ä…EE6W'f–6UVæf–Æ&ÆR€¢†VFW'3×²%&WG'’ÔgFW"#¢7G"†‡V"ç&WG'•ögFW"—ÒÀ¢FW‡CÒ$U¥d•¢Æ—fRf–Wr—2FV×÷&&–Ç’W6VBgFW"âVç7V66W76gVÂ7G&VÒGFV×B"À¢¢&W7ÒvV"å7G&VÕ&W7öç6R††VFW'3×²$6öçFVçBÕG—R#¢'f–FVòö×'B"Â$66†RÔ6öçG&öÂ#¢&æò×7F÷&R'Ò¢v—B&W7ç&W&R‡&WVW7B¢ôÄôttU"æFV'Vr‚"W3¢&VFW"6öææV7FVB"Â‡V"æ¶W’¢G'“ ¢7–æ2v—F‚6Æ÷6–ær†‡V"ç7V'67&–&R‚’’26‡Væ·3 ¢7–æ2f÷"6‡Væ²–â6‡Væ·3 ¢v—B&W7çw&—FR†6‡Væ²¢W†6WB„6öææV7F–öäW'&÷"Â7–æ6–òä6æ6VÆÆVDW'&÷"“ ¢70¢f–æÆÇ“ ¢ôÄôttU"æFV'Vr‚"W3¢&VFW"ÆVgB"Â‡V"æ¶W’¢&WGW&â&W7 