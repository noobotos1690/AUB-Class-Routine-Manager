"""Password hashing and policy — standard library only.

Hashes are stored as ``pbkdf2_sha256$600000$<b64-salt>$<b64-hash>``. Plaintext
passwords are never persisted, logged or returned; callers must treat the hash
string as the only representation of a credential.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
SALT_BYTES = 16
HASH_BYTES = 32
MIN_LENGTH = 10


def hash_password(password: str) -> str:
    """Return the storage form of *password*. Never log or echo the result's input."""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=HASH_BYTES
    )
    return "$".join(
        (
            ALGORITHM,
            str(ITERATIONS),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )
    )


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check of *password* against a stored hash string."""
    try:
        algorithm, iterations, salt_b64, hash_b64 = (stored or "").split("$")
        if algorithm != ALGORITHM:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
    except (ValueError, TypeError):
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, int(iterations), dklen=len(expected)
    )
    return hmac.compare_digest(digest, expected)


def generate_password(length: int = 16) -> str:
    """Random temporary password that satisfies the policy."""
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        # guarantee one digit and one letter
        candidate = "7" + candidate[1:] if not any(c.isdigit() for c in candidate) else candidate
        if any(c.isalpha() for c in candidate) and any(c.isdigit() for c in candidate):
            return candidate


def validate_password(password: str, username: str = "") -> str | None:
    """Return an error message, or ``None`` when the password is acceptable."""
    text = password or ""
    if len(text) < MIN_LENGTH:
        return f"Password must be at least {MIN_LENGTH} characters."
    if not any(char.isalpha() for char in text):
        return "Password must contain at least one letter."
    if not any(char.isdigit() for char in text):
        return "Password must contain at least one digit."
    if username and username.strip() and username.strip().casefold() in text.casefold():
        return "Password must not contain the username."
    return None
