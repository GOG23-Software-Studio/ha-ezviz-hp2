"""Shared live session per channel, plus a local HTTP relay that serves remuxed MPEG-TS.

Home Assistant's stream component (PyAV) reads http://127.0.0.1:<port>/<secret>/<channel>.ts. FFmpeg remuxes
EZVIZ's raw MPEG-PS packets into MPEG-TS before they reach HA's HLS muxer. The EZVIZ session
opens with the first reader and closes `grace` seconds after the last one leaves, so battery devices sleep again.
"""

from __future__ import annotations

import asyncio
import logging
import math
import secrets
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from dataclasses import dataclass

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric import ec

from .ecdh import EcdhError, MediaDecryptor
from .ysproto import KEEPALIVE_REQ, STOP_REQ, T_MEDIA, T_MEDIA_ENC, OpenStream, keepalive_body

_LOGGER = logging.getLogger(__name__)

PSM = b"\x00\x00\x01\xbc"  # MPEG-PS program map, used by the pass-through test fixture
CACHE_LIMIT = 2 * 1024 * 1024
QUEUE_LIMIT = 128
RECV_TIMEOUT = 20
TS_PACKET_SIZE = 188
TS_READ_SIZE = TS_PACKET_SIZE * 64
FAILURE_COOLDOWN = 60


@dataclass
class Opened:
    stream: OpenStream
    transform: Callable[[bytes], bytes] | None = None  # e.g. image-encryption decryptor


@dataclass
class HubStatus:
    state: str = "idle"  # idle | opening | streaming
    last_error: str | None = None
    last_open_seconds: float | None = None
    session_started: float | None = None
    session_bytes: int = 0
    mux_bytes: int = 0
    vtdu: str | None = None
    encrypted_transport: bool | None = None


class LiveHub:
    def __init__(self, key: str, opener: Callable[[], Awaitable[Opened]],
                 client_key: ec.EllipticCurvePrivateKey, *, ffmpeg_path: str | None = None,
                 grace: float = 5, keepalive: float = 15,
                 max_seconds: float | None = None, on_change: Callable[[], None] | None = None) -> None:
        self.key = key
        self._opener = opener
        self._client_key = client_key
        self._ffmpeg_path = ffmpeg_path
        self._grace, self._keepalive, self._max = grace, keepalive, max_seconds
        self._on_change = on_change
        self._subs: set[asyncio.Queue[bytes | None]] = set()
        self._cache: list[bytes] = []
        self._cache_size = 0
        self._task: asyncio.Task | None = None
        self._stopper: asyncio.TimerHandle | None = None
        self._retry_not_before = 0.0
        self._mux_bytes = 0
        self.status = HubStatus()

    @property
    def viewers(self) -> int:
        return len(self._subs)

    @property
    def retry_after(self) -> int:
        """Seconds until another cloud attempt is allowed after a failed/no-video session."""
        return max(0, math.ceil(self._retry_not_before - time.monotonic()))

    def _changed(self, **changes) -> None:
        for k, v in changes.items():
            setattr(self.status, k, v)
        if self._on_change:
            self._on_change()

    async def subscribe(self) -> AsyncIterator[bytes]:
        # Leave room for both the initial keyframe cache and new packets.
        queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=QUEUE_LIMIT + len(self._cache))
        for chunk in self._cache:  # late joiners start at the last keyframe
            queue.put_nowait(chunk)
        self._subs.add(queue)
        if self._stopper:
            self._stopper.cancel()
            self._stopper = None
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._run(), name=f"ezviz_hp2 {self.key}")
        try:
            while (chunk := await queue.get()) is not None:
                yield chunk
        finally:
            self._subs.discard(queue)
            if not self._subs and self._task and not self._task.done():
                self._stopper = asyncio.get_running_loop().call_later(self._grace, self._stop_if_idle)

    def _stop_if_idle(self) -> None:
        self._stopper = None
        if not self._subs and self._task:
            self._task.cancel()

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def _publish(self, chunk: bytes) -> None:
        if not self._ffmpeg_path and PSM in chunk:
            self._cache, self._cache_size = [], 0
        self._cache.append(chunk)
        self._cache_size += len(chunk)
        while self._ffmpeg_path and self._cache_size > CACHE_LIMIT and self._cache:
            self._cache_size -= len(self._cache.pop(0))
        for queue in list(self._subs):
            try:
                queue.put_nowait(chunk)
            except asyncio.QueueFull:  # stalled reader: drop only that one
                _LOGGER.warning("%s: dropping a stalled reader", self.key)
                self._subs.discard(queue)
                queue.get_nowait()
                queue.put_nowait(None)

    async def _run(self) -> None:
        opened: Opened | None = None
        ffmpeg: asyncio.subprocess.Process | None = None
        output_task: asyncio.Task | None = None
        failed = False
        t0 = time.monotonic()
        self._mux_bytes = 0
        self._changed(state="opening", last_error=None, session_bytes=0, mux_bytes=0)
        try:
            opened = await self._opener()
            stream, conn = opened.stream, opened.stream.conn
            if self._ffmpeg_path:
                ffmpeg = await asyncio.create_subprocess_exec(
                    self._ffmpeg_path,
                    "-hide_banner", "-loglevel", "error",
                    "-fflags", "+genpts+discardcorrupt",
                    "-f", "mpeg", "-i", "pipe:0",
                    "-map", "0:v:0", "-an", "-c:v", "libx264", "-preset", "ultrafast",
                    "-tune", "zerolatency", "-pix_fmt", "yuv420p",
                    "-mpegts_flags", "+resend_headers", "-flush_packets", "1",
                    "-muxdelay", "0", "-muxpreload", "0", "-f", "mpegts", "pipe:1",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                output_task = asyncio.create_task(self._read_mpegts(ffmpeg), name=f"ezviz_hp2 mux {self.key}")
            elapsed = round(time.monotonic() - t0, 1)
            self._changed(state="streaming", last_open_seconds=elapsed, session_started=time.time(),
                          vtdu=stream.vtdu, encrypted_transport=stream.encrypted)
            _LOGGER.info("%s: live view open in %.1f s via %s", self.key, elapsed, stream.vtdu)
            media = MediaDecryptor(self._client_key)
            ka_body = keepalive_body(stream.streamssn)
            last_ka = time.monotonic()
            total = 0
            while self._max is None or time.monotonic() - t0 < self._max:
                if time.monotonic() - last_ka >= self._keepalive:
                    conn.send(KEEPALIVE_REQ, ka_body)
                    await conn.writer.drain()
                    last_ka = time.monotonic()
                frame = await asyncio.wait_for(conn.recv(), RECV_TIMEOUT)
                if frame.kind == T_MEDIA:
                    payload = frame.body
                elif frame.kind == T_MEDIA_ENC:
                    try:
                        payload = media.feed(frame.body)
                    except EcdhError as err:
                        _LOGGER.debug("%s: media packet dropped: %s", self.key, err)
                        continue
                else:
                    continue
                if payload and opened.transform:
                    payload = opened.transform(payload)
                if payload:
                    total += len(payload)
                    if ffmpeg and ffmpeg.stdin:
                        ffmpeg.stdin.write(payload)
                        await ffmpeg.stdin.drain()
                    elif not self._ffmpeg_path:
                        # Pass-through is retained for isolated protocol tests; HA setup supplies FFmpeg.
                        self._publish(payload)
                    self.status.session_bytes = total
            if self._max is not None:
                _LOGGER.info("%s: session limit of %d s reached", self.key, self._max)
        except asyncio.CancelledError:
            _LOGGER.debug("%s: session closed (no readers)", self.key)
        except Exception as err:  # noqa: BLE001 - any failure becomes status and ends the readers
            # Do not place cloud errors, URLs, tokens, or request details in entity attributes/diagnostics.
            if hasattr(err, "stage") and hasattr(err, "result"):
                # The ysproto refusal result is a numeric server status, not a credential or URL.
                safe_error = f"{type(err).__name__} ({err.stage}: {err.result})"
            else:
                code = getattr(err, "code", None)
                safe_error = f"{type(err).__name__} ({code})" if code is not None else type(err).__name__
            _LOGGER.warning("%s: live view failed (%s)", self.key, safe_error)
            self.status.last_error = safe_error
            failed = True
        finally:
            if ffmpeg:
                if ffmpeg.stdin and not ffmpeg.stdin.is_closing():
                    ffmpeg.stdin.close()
                    try:
                        await ffmpeg.stdin.wait_closed()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                try:
                    await asyncio.wait_for(ffmpeg.wait(), timeout=3)
                except TimeoutError:
                    ffmpeg.kill()
                    await ffmpeg.wait()
                if output_task:
                    try:
                        await output_task
                    except (BrokenPipeError, ConnectionResetError):
                        _LOGGER.debug("%s: local FFmpeg output pipe closed", self.key)
            # A cloud failure or connection without remuxed video is not a usable session.
            # Avoid waking a battery camera repeatedly when HA's player reconnects on failure.
            if self._ffmpeg_path and (failed or (opened and self._mux_bytes == 0)):
                self._retry_not_before = time.monotonic() + FAILURE_COOLDOWN
                self.status.last_error = self.status.last_error or "NoVideoOutput"
            if opened:
                try:
                    opened.stream.conn.send(STOP_REQ, keepalive_body(opened.stream.streamssn))
                except Exception:  # noqa: BLE001
                    pass
                opened.stream.conn.close()
            self._cache, self._cache_size = [], 0
            for queue in list(self._subs):
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait(None)
            self._changed(state="idle", session_started=None)

    async def _read_mpegts(self, process: asyncio.subprocess.Process) -> None:
        """Publish aligned 188-byte transport-stream packets as FFmpeg produces them."""
        if process.stdout is None:
            return
        pending = bytearray()
        while True:
            chunk = await process.stdout.read(TS_READ_SIZE)
            if not chunk:
                break
            pending.extend(chunk)
            complete_size = len(pending) - (len(pending) % TS_PACKET_SIZE)
            if complete_size:
                self._mux_bytes += complete_size
                self.status.mux_bytes = self._mux_bytes
                self._publish(bytes(pending[:complete_size]))
                del pending[:complete_size]


class RelayServer:
    """HTTP on 127.0.0.1 only, random port, secret path."""

    def __init__(self, ffmpeg_path: str | None = None) -> None:
        self._hubs: dict[str, LiveHub] = {}
        self._secret = secrets.token_urlsafe(16)
        self.ffmpeg_path = ffmpeg_path
        self._runner: web.AppRunner | None = None
        self.port = 0

    def add(self, hub: LiveHub) -> None:
        self._hubs[hub.key] = hub

    def url(self, key: str) -> str:
        return f"http://127.0.0.1:{self.port}/{self._secret}/{key}.ts"

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/{secret}/{key}.ts", self._handle)
        self._runner = web.AppRunner(app, access_log=None, handle_signals=False)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        self.port = self._runner.addresses[0][1]

    async def stop(self) -> None:
        for hub in self._hubs.values():
            await hub.stop()
        if self._runner:
            await self._runner.cleanup()

    async def _handle(self, request: web.Request) -> web.StreamResponse:
        if not secrets.compare_digest(request.match_info["secret"], self._secret):
            raise web.HTTPNotFound
        hub = self._hubs.get(request.match_info["key"])
        if hub is None:
            raise web.HTTPNotFound
        if hub.retry_after:
            raise web.HTTPServiceUnavailable(
                headers={"Retry-After": str(hub.retry_after)},
                text="EZVIZ live view is temporarily paused after an unsuccessful stream attempt",
            )
        resp = web.StreamResponse(headers={"Content-Type": "video/mp2t", "Cache-Control": "no-store"})
        await resp.prepare(request)
        _LOGGER.debug("%s: reader connected", hub.key)
        try:
            async with aclosing(hub.subscribe()) as chunks:
                async for chunk in chunks:
                    await resp.write(chunk)
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            _LOGGER.debug("%s: reader left", hub.key)
        return resp
