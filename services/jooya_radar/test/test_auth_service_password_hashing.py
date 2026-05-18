from radar.domain.services.auth_service import (
    PBKDF2_SHA256_PREFIX,
    SHA256_PREFIX,
    hash_password,
    verify_password,
    verify_password_with_rehash,
)


def test_hash_password_uses_bcrypt_format():
    hashed = hash_password("secret-123")
    assert hashed.startswith(PBKDF2_SHA256_PREFIX)
    assert verify_password("secret-123", hashed)
    assert not verify_password("wrong", hashed)


def test_verify_password_supports_legacy_prefixed_sha256_and_rehashes():
    legacy_hash = f"{SHA256_PREFIX}9246aa9be8de7b40d64eb664986430793b6cc13a19d2a456981e44f28303f9cf"
    verified, new_hash = verify_password_with_rehash("correct-password", legacy_hash)

    assert verified is True
    assert new_hash is not None
    assert new_hash.startswith(PBKDF2_SHA256_PREFIX)
    assert verify_password("correct-password", new_hash)


def test_verify_password_supports_legacy_raw_sha256_and_rehashes():
    legacy_hash = "9246aa9be8de7b40d64eb664986430793b6cc13a19d2a456981e44f28303f9cf"
    verified, new_hash = verify_password_with_rehash("correct-password", legacy_hash)

    assert verified is True
    assert new_hash is not None
    assert new_hash.startswith(PBKDF2_SHA256_PREFIX)


def test_verify_password_with_rehash_rejects_invalid_password():
    legacy_hash = f"{SHA256_PREFIX}9246aa9be8de7b40d64eb664986430793b6cc13a19d2a456981e44f28303f9cf"
    verified, new_hash = verify_password_with_rehash("wrong-password", legacy_hash)

    assert verified is False
    assert new_hash is None
