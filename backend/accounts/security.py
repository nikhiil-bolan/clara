from datetime import datetime, timedelta, timezone
import hashlib, secrets, uuid, jwt
from pwdlib import PasswordHash
from django.conf import settings
_password_hash = PasswordHash.recommended()
def hash_password(password: str) -> str: return _password_hash.hash(password)
def verify_password(password: str, encoded: str) -> bool: return _password_hash.verify(password, encoded)
def create_access_token(user_id, session_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub":str(user_id),"sid":str(session_id),"iat":now,"exp":now+timedelta(minutes=settings.ACCESS_TOKEN_MINUTES),"jti":str(uuid.uuid4()),"type":"access"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
def create_refresh_token(): return secrets.token_urlsafe(48)
def hash_refresh_token(token): return hashlib.sha256(token.encode()).hexdigest()
def decode_access_token(token):
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != "access" or not payload.get("sub"): raise jwt.InvalidTokenError("Invalid access token")
    return payload
