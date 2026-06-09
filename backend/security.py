"""Small password hashing helpers for the CinemaTick demo app.

Uses PBKDF2-HMAC from Python's standard library so the project does not need
extra native dependencies. Format: pbkdf2_sha256$iterations$salt$hash
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("password cannot be empty")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"{ALGORITHM}${ITERATIONS}${salt_b64}${digest_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password.

    The fallback comparison supports old demo seed data that used plain text.
    New registrations and the updated seed script use hashed passwords.
    """
    if not stored_hash:
        return False
    if not stored_hash.startswith(f"{ALGORITHM}$"):
        return hmac.compare_digest(password, stored_hash)
    try:
        _, iterations, salt_b64, digest_b64 = stored_hash.split("$", 3)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(digest_b64.encode("ascii"))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except Exception:
        return False
    return hmac.compare_digest(actual, expected)
