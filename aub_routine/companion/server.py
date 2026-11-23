"""Desktop side of the AUB Companion channel.

A TLS listener on the local network that pairs phones with a one-time code and relays
clipboard text, URLs, files and Android notifications. Standard library only; the sole external
requirement is the OpenSSL binary used once to mint the desktop certificate.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import logging
import secrets
import socket
import ssl
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import protocol as p
from .bridge import read_clipboard_text, write_clipboard_text
from .security import TokenStore, ensure_certificate

log = logging.getLogger("aub.companion")

NotificationCallback = Callable[[dict[str, Any]], None]
StatusCallback = Callable[[str], None]


@dataclass
class Pairing:
    code: str
    expires_at: float
    attempts: int = 0

    @property
    def expired(self) -> bool:
        return time.monotonic() >= self.expires_at


@dataclass
class IncomingTransfer:
    transfer_id: bytes
    name: str
    size: int
    digest: str
    part: Path
    handle: Any
    received: int = 0
    last_seq: int = -1


class Session:
    """One TLS connection, authenticated by token after `hello`."""

    def __init__(self, server: "CompanionServer", reader: asyncio.StreamReader,
                 writer: asyncio.StreamWriter) -> None:
        self.server = server
        self.reader = reader
        self.writer = writer
        peer = writer.get_extra_info("peername")
        self.peer = peer[0] if peer else "unknown"
        self.authenticated = False
        self.device: dict[str, Any] | None = None
        self.incoming: dict[bytes, IncomingTransfer] = {}
        self.reply_waiters: dict[str, asyncio.Future] = {}
        self._lock = asyncio.Lock()
        self._closed = False

    # -- transport ---------------------------------------------------------

    async def send(self, message: dict[str, Any]) -> None:
        await self.write(p.encode_json(message))

    async def write(self, data: bytes) -> None:
        if self._closed:
            raise ConnectionError("session closed")
        async with self._lock:
            self.writer.write(data)
            await self.writer.drain()

    async def run(self) -> None:
        try:
            while not self._closed:
                try:
                    kind, body = await asyncio.wait_for(
                        p.read_frame(self.reader), timeout=p.IDLE_TIMEOUT_SECONDS
                    )
                except asyncio.TimeoutError:
                    break
                try:
                    if kind == p.FRAME_BINARY:
                        await self._on_chunk(*p.parse_binary(body))
                    else:
                        await self._on_message(p.decode_json(body))
                except p.ProtocolError as exc:
                    await self.send({
                        "type": "error", "code": "bad_message",
                        "message": str(exc), "fatal": False,
                    })
        except (asyncio.IncompleteReadError, ConnectionError, ssl.SSLError, OSError):
            pass
        except p.ProtocolError as exc:
            with contextlib.suppress(Exception):
                await self.send({
                    "type": "error", "code": "bad_frame",
                    "message": str(exc), "fatal": True,
                })
        finally:
            await self.close()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for state in list(self.incoming.values()):
            with contextlib.suppress(Exception):
                state.handle.close()
            with contextlib.suppress(OSError):
                state.part.unlink()
        self.incoming.clear()
        for future in self.reply_waiters.values():
            if not future.done():
                future.set_result(False)
        with contextlib.suppress(Exception):
            self.writer.close()
            await self.writer.wait_closed()

    # -- dispatch ----------------------------------------------------------

    def _handlers(self) -> dict[str, Callable[[dict[str, Any]], Any]]:
        return {
            "clip.set": self._clip_set,
            "url.set": self._url_set,
            "file.offer": self._file_offer,
            "file.accept": self._file_accept,
            "file.done": self._file_done,
            "file.abort": self._file_abort,
            "file.saved": self._file_saved,
            "file.failed": self._file_failed,
            "notif.post": self._notif_post,
            "notif.remove": self._notif_remove,
            "notif.reply.result": self._reply_result,
            "ping": self._ping,
        }

    async def _on_message(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if not isinstance(kind, str):
            raise p.ProtocolError("message has no type")

        if kind == "pair.request":
            await self._pair(message)
            return
        if kind == "hello":
            await self._hello(message)
            return
        if not self.authenticated:
            await self.send({
                "type": "error", "id": message.get("id"), "code": "unauthenticated",
                "message": "send hello before using this message", "fatal": False,
            })
            return

        handler = self._handlers().get(kind)
        if handler is None:
            await self.send({
                "type": "error", "id": message.get("id"), "code": "unknown_type",
                "message": f"unsupported message '{kind}'", "fatal": False,
            })
            return
        await handler(message)

    # -- handshake ---------------------------------------------------------

    async def _pair(self, message: dict[str, Any]) -> None:
        code = p.require_str(message, "code", limit=12)
        name = p.optional_str(message, "device_name", limit=80, default="Android device")
        platform = p.optional_str(message, "platform", limit=40, default="android")

        ok, reason = self.server.consume_pairing_code(code)
        if not ok:
            await self.send({"type": "pair.rejected", "reason": reason})
            return

        client_id, token = self.server.tokens.issue(name, platform)
        self.authenticated = True
        self.device = {"client_id": client_id, "name": name}
        log.info("paired new device %s (%s)", client_id, name)
        await self.send({
            "type": "pair.ok",
            "protocol": p.PROTOCOL_VERSION,
            "client_id": client_id,
            "token": token,
            "desktop": self.server.desktop_info(),
        })

    async def _hello(self, message: dict[str, Any]) -> None:
        token = p.require_str(message, "token", limit=200)
        device = self.server.tokens.verify(token)
        if device is None:
            await self.send({
                "type": "error", "code": "bad_token",
                "message": "unknown or revoked device", "fatal": True,
            })
            await self.close()
            return

        self.authenticated = True
        self.device = device
        self.server.tokens.touch(device["client_id"])
        await self.send({
            "type": "hello.ok",
            "protocol": p.PROTOCOL_VERSION,
            "desktop": self.server.desktop_info(),
            "capabilities": ["clipboard", "url", "file", "notification"],
        })

    # -- clipboard and urls ------------------------------------------------

    async def _clip_set(self, message: dict[str, Any]) -> None:
        text = p.validate_clipboard(p.require_str(message, "text", limit=p.MAX_CLIPBOARD_CHARS))
        digest = p.text_digest(text)
        self.server.note_clipboard(digest)
        applied = await asyncio.to_thread(write_clipboard_text, text)
        await self.send({"type": "ack", "id": message.get("id"), "ok": applied})

    async def _url_set(self, message: dict[str, Any]) -> None:
        try:
            url = p.validate_url(p.require_str(message, "url", limit=p.MAX_URL_CHARS))
        except p.ProtocolError:
            await self.send({
                "type": "error", "id": message.get("id"), "code": "invalid_url",
                "message": "only http and https urls are accepted", "fatal": False,
            })
            return
        applied = await asyncio.to_thread(write_clipboard_text, url)
        self.server.last_url = url
        await self.send({"type": "ack", "id": message.get("id"), "ok": applied})

    # -- files -------------------------------------------------------------

    async def _file_offer(self, message: dict[str, Any]) -> None:
        name = p.require_str(message, "name", limit=p.MAX_FILE_NAME)
        size = p.require_int(message, "size", maximum=p.MAX_FILE_BYTES)
        digest = p.require_str(message, "sha256", limit=64).lower()
        if len(self.incoming) >= p.MAX_CONCURRENT_TRANSFERS:
            raise p.ProtocolError("too many concurrent transfers")

        offered = p.require_str(message, "transfer_id", limit=32)
        try:
            transfer_id = bytes.fromhex(offered)
        except ValueError as exc:
            raise p.ProtocolError("transfer_id must be hex") from exc
        if len(transfer_id) != p.TRANSFER_ID_BYTES:
            raise p.ProtocolError("transfer_id must be 16 bytes")
        if transfer_id in self.incoming:
            raise p.ProtocolError("duplicate transfer id")

        safe = self.server.safe_name(name)
        part = self.server.incoming / f"{transfer_id.hex()}.part"
        self.incoming[transfer_id] = IncomingTransfer(
            transfer_id=transfer_id, name=safe, size=size, digest=digest,
            part=part, handle=part.open("wb"),
        )
        await self.send({"type": "file.accept", "transfer_id": transfer_id.hex(), "name": safe})

    async def _on_chunk(self, transfer_id: bytes, seq: int, data: bytes) -> None:
        state = self.incoming.get(transfer_id)
        if state is None:
            raise p.ProtocolError("chunk for an unknown transfer")
        if seq != state.last_seq + 1:
            raise p.ProtocolError("out-of-order chunk")
        if state.received + len(data) > state.size:
            raise p.ProtocolError("transfer exceeds its declared size")
        state.handle.write(data)
        state.received += len(data)
        state.last_seq = seq

    async def _file_done(self, message: dict[str, Any]) -> None:
        transfer_id = bytes.fromhex(p.require_str(message, "transfer_id", limit=32))
        state = self.incoming.pop(transfer_id, None)
        if state is None:
            raise p.ProtocolError("unknown transfer")

        state.handle.close()
        actual = await asyncio.to_thread(self.server.digest_of, state.part)
        if state.received != state.size or actual != state.digest:
            state.part.unlink(missing_ok=True)
            await self.send({
                "type": "file.failed", "transfer_id": transfer_id.hex(),
                "reason": "size or checksum mismatch",
            })
            return

        target = self.server.unique_path(state.name)
        state.part.replace(target)
        self.server.on_status(f"Received {target.name}")
        await self.send({
            "type": "file.saved", "transfer_id": transfer_id.hex(), "name": target.name,
        })

    async def _file_abort(self, message: dict[str, Any]) -> None:
        transfer_id = bytes.fromhex(p.require_str(message, "transfer_id", limit=32))
        state = self.incoming.pop(transfer_id, None)
        if state is None:
            return
        with contextlib.suppress(Exception):
            state.handle.close()
        state.part.unlink(missing_ok=True)
        self.server.on_status("Transfer cancelled")

    async def _file_saved(self, message: dict[str, Any]) -> None:
        self.server.on_status("The phone saved the file")

    async def _file_failed(self, message: dict[str, Any]) -> None:
        reason = p.optional_str(message, "reason", limit=200, default="unknown error")
        self.server.on_status(f"The phone could not save the file: {reason}")

    async def _file_accept(self, message: dict[str, Any]) -> None:
        transfer_id = p.require_str(message, "transfer_id", limit=32)
        future = self.server.pending_offers.get(transfer_id)
        if future is None or future.done():
            raise p.ProtocolError("no outgoing transfer with that id")
        future.set_result(True)

    # -- notifications -----------------------------------------------------

    async def _notif_post(self, message: dict[str, Any]) -> None:
        key = p.require_str(message, "key", limit=200)
        record = {
            "key": key,
            "app": p.optional_str(message, "app", limit=100),
            "package": p.optional_str(message, "package", limit=200),
            "title": p.optional_str(message, "title", limit=p.MAX_TITLE_CHARS),
            "text": p.optional_str(message, "text", limit=p.MAX_TEXT_CHARS),
            "posted_at": float(message.get("posted_at") or time.time()),
            "has_reply": bool(message.get("has_reply")),
        }
        self.server.notifications[key] = record
        self.server.on_notification(record)
        await self.send({"type": "ack", "id": message.get("id"), "ok": True})

    async def _notif_remove(self, message: dict[str, Any]) -> None:
        key = p.require_str(message, "key", limit=200)
        self.server.notifications.pop(key, None)
        await self.send({"type": "ack", "id": message.get("id"), "ok": True})

    async def _reply_result(self, message: dict[str, Any]) -> None:
        request_id = p.optional_str(message, "id", limit=64)
        ok = bool(message.get("ok"))
        future = self.reply_waiters.get(request_id)
        if future is not None and not future.done():
            future.set_result(ok)

    async def _ping(self, message: dict[str, Any]) -> None:
        await self.send({"type": "pong", "id": message.get("id")})


class CompanionServer:
    def __init__(
        self,
        root: Path,
        *,
        host: str = "0.0.0.0",
        port: int = 8765,
        watch_clipboard: bool = True,
        clipboard_interval: float = 1.0,
        on_notification: NotificationCallback | None = None,
        on_status: StatusCallback | None = None,
    ) -> None:
        self.root = Path(root)
        self.state_dir = self.root / "companion"
        self.incoming = self.state_dir / "incoming"
        self.incoming.mkdir(parents=True, exist_ok=True)

        self.tokens = TokenStore(self.state_dir / "devices.json")
        self.cert_path, self.key_path, self.fingerprint = ensure_certificate(self.state_dir)

        self.host = host
        self.port = port
        self.watch_clipboard = watch_clipboard
        self.clipboard_interval = clipboard_interval
        self.on_notification = on_notification or (lambda record: None)
        self.on_status = on_status or (lambda message: None)

        self.sessions: set[Session] = set()
        self.notifications: dict[str, dict[str, Any]] = {}
        self.pending_offers: dict[str, asyncio.Future] = {}
        self.last_url: str | None = None
        self._recent_clipboard: deque[str] = deque(maxlen=64)
        self._server: asyncio.AbstractServer | None = None
        self._clipboard_task: asyncio.Task | None = None
        self._pairing: Pairing | None = None

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(str(self.cert_path), str(self.key_path))
        self._server = await asyncio.start_server(
            self._accept, self.host, self.port, ssl=context
        )
        sockets = self._server.sockets or []
        if sockets:
            self.port = sockets[0].getsockname()[1]
        if self.watch_clipboard:
            self._clipboard_task = asyncio.create_task(
                self._watch_clipboard(), name="aub-companion-clipboard"
            )
        self.on_status(f"Listening on port {self.port}")

    async def stop(self) -> None:
        if self._clipboard_task is not None:
            self._clipboard_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._clipboard_task
            self._clipboard_task = None
        for session in list(self.sessions):
            await session.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        session = Session(self, reader, writer)
        self.sessions.add(session)
        try:
            await session.run()
        finally:
            self.sessions.discard(session)

    # -- pairing -----------------------------------------------------------

    def new_pairing(self) -> dict[str, Any]:
        self._pairing = Pairing(p.pairing_code(), time.monotonic() + p.PAIRING_TTL_SECONDS)
        return {
            "code": self._pairing.code,
            "expires_in": int(p.PAIRING_TTL_SECONDS),
            "host": local_address(),
            "port": self.port,
            "fingerprint": self.fingerprint,
            "uri": (
                f"aubcomp://pair?host={local_address()}&port={self.port}"
                f"&fp={self.fingerprint}&code={self._pairing.code}"
            ),
        }

    def consume_pairing_code(self, code: str) -> tuple[bool, str]:
        pairing = self._pairing
        if pairing is None:
            return False, "start pairing on the desktop first"
        if pairing.expired:
            self._pairing = None
            return False, "pairing code expired"
        pairing.attempts += 1
        if pairing.attempts > p.PAIRING_MAX_ATTEMPTS:
            self._pairing = None
            return False, "too many attempts"
        if not hmac.compare_digest(pairing.code, code.strip()):
            return False, "wrong code"
        self._pairing = None
        return True, ""

    def desktop_info(self) -> dict[str, Any]:
        return {
            "name": socket.gethostname() or "Windows PC",
            "platform": "windows",
            "fingerprint": self.fingerprint,
            "protocol": p.PROTOCOL_VERSION,
        }

    # -- clipboard ---------------------------------------------------------

    def should_broadcast(self, digest: str) -> bool:
        return digest not in self._recent_clipboard

    def note_clipboard(self, digest: str) -> None:
        self._recent_clipboard.append(digest)

    async def _watch_clipboard(self) -> None:
        while True:
            try:
                text = await asyncio.to_thread(read_clipboard_text)
            except Exception:
                text = None
            if text and len(text) <= p.MAX_CLIPBOARD_CHARS:
                digest = p.text_digest(text)
                if self.should_broadcast(digest):
                    self.note_clipboard(digest)
                    await self.broadcast({
                        "type": "clip.set", "text": text,
                        "hash": digest, "origin": "desktop",
                    })
            await asyncio.sleep(self.clipboard_interval)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for session in list(self.sessions):
            if not session.authenticated:
                continue
            with contextlib.suppress(Exception):
                await session.send(message)

    # -- files -------------------------------------------------------------

    @staticmethod
    def safe_name(name: str) -> str:
        base = Path(name.replace("\\", "/")).name.strip()
        base = "".join(ch for ch in base if ch >= " " and ch not in '<>:"|?*')
        base = base.lstrip(".") or "shared-file"
        return base[:p.MAX_FILE_NAME]

    def unique_path(self, name: str) -> Path:
        candidate = self.incoming / name
        stem, suffix = candidate.stem, candidate.suffix
        counter = 2
        while candidate.exists():
            candidate = self.incoming / f"{stem} ({counter}){suffix}"
            counter += 1
        return candidate

    @staticmethod
    def digest_of(path: Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            for block in iter(lambda: handle.read(p.CHUNK_BYTES), b""):
                digest.update(block)
        return digest.hexdigest()

    async def send_file(self, session: Session, path: Path) -> str:
        path = Path(path)
        size = path.stat().st_size
        if size > p.MAX_FILE_BYTES:
            raise ValueError("file exceeds the 4 GiB limit")

        transfer_id = p.new_transfer_id()
        key = transfer_id.hex()
        digest = await asyncio.to_thread(self.digest_of, path)

        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self.pending_offers[key] = future
        await session.send({
            "type": "file.offer", "transfer_id": key, "name": path.name,
            "size": size, "sha256": digest,
        })
        try:
            await asyncio.wait_for(future, timeout=60)
        finally:
            self.pending_offers.pop(key, None)

        with path.open("rb") as handle:
            seq = 0
            while True:
                chunk = handle.read(p.CHUNK_BYTES)
                if not chunk:
                    break
                await session.write(p.encode_binary(transfer_id, seq, chunk))
                seq += 1
        await session.send({"type": "file.done", "transfer_id": key})
        return key

    async def request_reply(self, session: Session, notif_key: str, text: str) -> bool:
        request_id = secrets.token_hex(4)
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        session.reply_waiters[request_id] = future
        await session.send({
            "type": "notif.reply.request", "id": request_id,
            "key": notif_key, "text": text,
        })
        try:
            return await asyncio.wait_for(future, timeout=30)
        except asyncio.TimeoutError:
            return False
        finally:
            session.reply_waiters.pop(request_id, None)


def local_address() -> str:
    """Best-effort LAN address; loopback if the machine has no route."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()
