"""Identity, certificate and token handling for the desktop agent."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import shutil
import ssl
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CERT_NAME = "companion-cert.pem"
KEY_NAME = "companion-key.pem"
DEVICES_NAME = "devices.json"


class SecurityError(Exception):
    """The desktop identity or device store cannot be used safely."""


def fingerprint_of_pem(cert_path: Path) -> str:
    """SHA-256 of the DER certificate, lowercase hex, no separators."""
    text = cert_path.read_text(encoding="ascii")
    try:
        der = ssl.PEM_cert_to_DER_cert(text)
    except ValueError as exc:
        raise SecurityError(f"certificate is not valid PEM: {exc}") from exc
    return hashlib.sha256(der).hexdigest()


def format_fingerprint(digest: str) -> str:
    upper = digest.upper()
    return ":".join(upper[i:i + 2] for i in range(0, len(upper), 2))


def ensure_certificate(directory: Path) -> tuple[Path, Path, str]:
    cert = directory / CERT_NAME
    key = directory / KEY_NAME
    if cert.exists() and key.exists():
        return cert, key, fingerprint_of_pem(cert)

    openssl = shutil.which("openssl")
    if openssl is None:
        raise SecurityError(
            "OpenSSL was not found. It is needed once to create the desktop certificate; "
            "install OpenSSL or copy an existing companion-cert.pem and companion-key.pem "
            f"into {directory}."
        )

    directory.mkdir(parents=True, exist_ok=True)
    command = [
        openssl, "req", "-x509", "-newkey", "rsa:3072", "-sha256", "-nodes",
        "-keyout", str(key), "-out", str(cert), "-days", "3650",
        "-subj", "/CN=AUB Companion",
        "-addext", "subjectAltName=DNS:aub-companion.local",
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not cert.exists():
        message = (result.stderr or result.stdout or "").strip().splitlines()
        detail = message[-1] if message else f"exit code {result.returncode}"
        raise SecurityError(f"could not create the desktop certificate: {detail}")

    try:
        os.chmod(key, 0o600)
    except OSError:
        pass
    return cert, key, fingerprint_of_pem(cert)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass
class Device:
    client_id: str
    name: str
    platform: str
    token_hash: str
    paired_at: float
    last_seen: float

    def as_public(self) -> dict[str, Any]:
        return {
            "client_id": self.client_id,
            "name": self.name,
            "platform": self.platform,
            "paired_at": self.paired_at,
            "last_seen": self.last_seen,
        }


class TokenStore:
    """Paired phones, persisted as token digests only."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._devices: dict[str, Device] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for entry in raw.get("devices", []):
            try:
                device = Device(
                    client_id=str(entry["client_id"]),
                    name=str(entry["name"]),
                    platform=str(entry.get("platform", "android")),
                    token_hash=str(entry["token_hash"]),
                    paired_at=float(entry["paired_at"]),
                    last_seen=float(entry.get("last_seen", entry["paired_at"])),
                )
            except (KeyError, TypeError, ValueError):
                continue
            self._devices[device.client_id] = device

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "devices": [d.__dict__ for d in self._devices.values()]}
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def issue(self, name: str, platform: str) -> tuple[str, str]:
        client_id = secrets.token_hex(8)
        token = secrets.token_urlsafe(32)
        now = __import__("time").time()
        self._devices[client_id] = Device(
            client_id=client_id,
            name=name[:80] or "Android device",
            platform=platform[:40] or "android",
            token_hash=hash_token(token),
            paired_at=now,
            last_seen=now,
        )
        self._save()
        return client_id, token

    def verify(self, token: str) -> dict[str, Any] | None:
        digest = hash_token(token)
        for device in self._devices.values():
            if hmac.compare_digest(device.token_hash, digest):
                return device.as_public()
        return None

    def touch(self, client_id: str) -> None:
        device = self._devices.get(client_id)
        if device is None:
            return
        device.last_seen = __import__("time").time()
        self._save()

    def revoke(self, client_id: str) -> bool:
        if self._devices.pop(client_id, None) is None:
            return False
        self._save()
        return True

    def devices(self) -> list[dict[str, Any]]:
        return [d.as_public() for d in self._devices.values()]
