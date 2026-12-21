from typing import Optional, Any, Dict
import bcrypt
import hmac
import hashlib
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from app.core.config import settings

_serializer = URLSafeTimedSerializer(settings.SECRET_KEY)

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

def create_session_token(data: Dict[str, Any]) -> str:
    return _serializer.dumps(data, salt="auth-session")

def password_fingerprint(password_hash: str) -> str:
    """Short keyed digest of the password hash. Stored in the session token so that
    changing the password invalidates every session issued before the change."""
    digest = hmac.new(settings.SECRET_KEY.encode("utf-8"), password_hash.encode("utf-8"), hashlib.sha256)
    return digest.hexdigest()[:16]

def create_user_session_token(user: Any) -> str:
    return create_session_token({"user_id": user.id, "pwd": password_fingerprint(user.password_hash)})

def session_matches_user(data: Dict[str, Any], user: Any) -> bool:
    expected = password_fingerprint(user.password_hash)
    return hmac.compare_digest(str(data.get("pwd", "")), expected)

def verify_session_token(token: str, max_age: Optional[int] = None) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    try:
        max_age = max_age or settings.SESSION_MAX_AGE
        return _serializer.loads(token, salt="auth-session", max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None

def generate_csrf_token(session_token: str) -> str:
    """Generate CSRF token bound to the current session token."""
    return _serializer.dumps({"sess": session_token[:16]}, salt="csrf-token")

def verify_csrf_token(csrf_token: str, session_token: str, max_age: int = 86400) -> bool:
    """Verify CSRF token against the current session token."""
    if not csrf_token or not session_token:
        return False
    try:
        data = _serializer.loads(csrf_token, salt="csrf-token", max_age=max_age)
        return data.get("sess") == session_token[:16]
    except (BadSignature, SignatureExpired):
        return False
