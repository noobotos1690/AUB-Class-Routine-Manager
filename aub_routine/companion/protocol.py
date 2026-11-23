"""Wire format for the AUB Companion channel.

`docs/NETWORK_PROTOCOL.md` is the contract; this module is its executable form and the
reference the Flutter client mirrors.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import struct
import urllib.parse
from typing import Any

PROTOCOL_VERSION = 1

FRAME_JSON = 1
FRAME_BINARY = 2
HEADER = struct.Struct(">IB")

MAX_FRAME = 1 << 20
MAX_CLIPBOARD_CHARS = 512 * 1024
MAX_URL_CHARS = 2048
MAX_TITLE_CHARS = 500
MAX_TEXT_CHARS = 2000
MAX_FILE_BYTES = 4 << 30
MAX_FILE_NAME = 200
CHUNK_BYTES = 64 * 1024
HEARTBEAT_SECONDS = 20.0
IDLE_TIMEOUT_SECONDS = 90.0
PAIRING_TTL_SECONDS = 180.0
PAIRING_MAX_ATTEMPTS = 5
MAX_CONCURRENT_TRANSFERS = 8
TRANSFER_ID_BYTES = 16

SAFE_URL_SCHEMES = ("http", "https")


class ProtocolError(Exception):
    """A frame or message broke the contract."""


def new_transfer_id() -> bytes:
    return secrets.token_bytes(TRANSFER_ID_BYTES)


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def encode_json(message: dict[str, Any]) -> bytes:
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_FRAME:
        raise ProtocolError("message exceeds the 1 MiB frame limit")
    return HEADER.pack(len(body), FRAME_JSON) + body


def encode_binary(transfer_id: bytes, seq: int, data: bytes) -> bytes:
    if len(transfer_id) != TRANSFER_ID_BYTES:
        raise ProtocolError("transfer id must be 16 bytes")
    if seq < 0 or seq > 0xFFFFFFFF:
        raise ProtocolError("chunk sequence out of range")
    body = transfer_id + struct.pack(">I", seq) + data
    if len(body) > MAX_FRAME:
        raise ProtocolError("chunk exceeds the 1 MiB frame limit")
    return HEADER.pack(len(body), FRAME_BINARY) + body


async def read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    header = await reader.readexactly(HEADER.size)
    length, kind = HEADER.unpack(header)
    if length <= 0 or length > MAX_FRAME:
        raise ProtocolError(f"invalid frame length {length}")
    if kind not in (FRAME_JSON, FRAME_BINARY):
        raise ProtocolError(f"unknown frame kind {kind}")
    return kind, await reader.readexactly(length)


def decode_json(body: bytes) -> dict[str, Any]:
    try:
        value = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError(f"malformed json frame: {exc}") from exc
    if not isinstance(value, dict):
        raise ProtocolError("json frame must be an object")
    return value


def parse_binary(body: bytes) -> tuple[bytes, int, bytes]:
    if len(body) < TRANSFER_ID_BYTES + 4:
        raise ProtocolError("binary frame too short for a chunk header")
    transfer_id = body[:TRANSFER_ID_BYTES]
    (seq,) = struct.unpack(">I", body[TRANSFER_ID_BYTES:TRANSFER_ID_BYTES + 4])
    return transfer_id, seq, body[TRANSFER_ID_BYTES + 4:]


def require_str(message: dict[str, Any], key: str, *, limit: int | None = None) -> str:
    value = message.get(key)
    if not isinstance(value, str) or value == "":
        raise ProtocolError(f"'{key}' must be a non-empty string")
    if limit is not None and len(value) > limit:
        raise ProtocolError(f"'{key}' exceeds {limit} characters")
    return value


def optional_str(
    message: dict[str, Any], key: str, *, limit: int | None = None, default: str = ""
) -> str:
    value = message.get(key, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise ProtocolError(f"'{key}' must be a string")
    if limit is not None and len(value) > limit:
        raise ProtocolError(f"'{key}' exceeds {limit} characters")
    return value


def require_int(message: dict[str, Any], key: str, *, minimum: int = 0, maximum: int) -> int:
    value = message.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ProtocolError(f"'{key}' must be an integer")
    if not minimum <= value <= maximum:
        raise ProtocolError(f"'{key}' must be between {minimum} and {maximum}")
    return value


def validate_clipboard(text: str) -> str:
    if len(text) > MAX_CLIPBOARD_CHARS:
        raise ProtocolError("clipboard text exceeds 512 KiB")
    return text


def validate_url(url: str) -> str:
    if len(url) > MAX_URL_CHARS:
        raise ProtocolError("url exceeds 2048 characters")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme.lower() not in SAFE_URL_SCHEMES:
        raise ProtocolError("only http and https urls are accepted")
    if not parsed.netloc:
        raise ProtocolError("url has no host")
    return url


def pairing_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"
