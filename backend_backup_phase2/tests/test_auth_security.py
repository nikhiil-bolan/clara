from app.core.security import hash_password, verify_password, hash_refresh_token

def test_password_hash_verifies_and_is_not_plaintext():
    password = "A-strong-test-password-2026!"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("incorrect-password", hashed)

def test_refresh_token_hash_is_stable_and_not_plaintext():
    token = "a-long-random-refresh-token-value"
    digest = hash_refresh_token(token)
    assert digest == hash_refresh_token(token)
    assert digest != token
    assert len(digest) == 64
