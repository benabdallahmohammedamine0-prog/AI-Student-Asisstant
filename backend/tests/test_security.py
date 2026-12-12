from app.core.security import hash_password, hash_token, new_reset_token, verify_password


def test_password_hash_roundtrip():
    hashed = hash_password("correct horse battery staple")
    assert hashed.startswith("$argon2")
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong", hashed)


def test_reset_token_only_hash_is_stored():
    raw, stored = new_reset_token()
    assert raw != stored
    assert hash_token(raw) == stored
