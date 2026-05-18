from __future__ import annotations

import hashlib
import hmac
import os

PBKDF2_SHA256_PREFIX = "pbkdf2_sha256$"
SHA256_PREFIX = "sha256$"
_PBKDF2_ITERATIONS = 600_000


def _derive_pbkdf2(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = _derive_pbkdf2(password, salt, _PBKDF2_ITERATIONS)
    return f"{PBKDF2_SHA256_PREFIX}{_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_sha256(password: str, digest: str) -> bool:
    computed = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(computed, digest)


def verify_password(password: str, password_hash: str) -> bool:
    return verify_password_with_rehash(password, password_hash)[0]


def verify_password_with_rehash(password: str, password_hash: str) -> tuple[bool, str | None]:
    if password_hash.startswith(PBKDF2_SHA256_PREFIX):
        encoded = password_hash[len(PBKDF2_SHA256_PREFIX) :]
        try:
            rounds, salt_hex, digest_hex = encoded.split("$", 2)
            derived = _derive_pbkdf2(password, bytes.fromhex(salt_hex), int(rounds))
            return hmac.compare_digest(derived.hex(), digest_hex), None
        except (ValueError, TypeError):
            return False, None

    if password_hash.startswith(SHA256_PREFIX):
        digest = password_hash[len(SHA256_PREFIX) :]
        if _verify_sha256(password, digest):
            return True, hash_password(password)
        return False, None

    if _verify_sha256(password, password_hash):
        return True, hash_password(password)
    return False, None
