import pytest
from app.core.security import (
    hash_password,
    verify_password,
    create_session_token,
    verify_session_token,
    generate_csrf_token,
    verify_csrf_token,
)

def test_password_hashing():
    pw = "SuperSecretPassword123!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

def test_session_token():
    payload = {"user_id": 42}
    token = create_session_token(payload)
    decoded = verify_session_token(token)
    assert decoded is not None
    assert decoded["user_id"] == 42
    assert verify_session_token("invalid-token") is None

def test_csrf_token():
    sess_token = create_session_token({"user_id": 42})
    csrf = generate_csrf_token(sess_token)
    assert verify_csrf_token(csrf, sess_token) is True
    assert verify_csrf_token(csrf, "other-session-token") is False
    assert verify_csrf_token("invalid-csrf", sess_token) is False
