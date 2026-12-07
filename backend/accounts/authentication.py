import uuid, jwt
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import User, AuthSession
from .security import decode_access_token
class CLARAJWTAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header: return None
        if len(header) != 2 or header[0].lower() != b"bearer": raise AuthenticationFailed("Invalid or expired access token")
        try:
            payload = decode_access_token(header[1].decode())
            user_id = uuid.UUID(payload["sub"])
            session_id = uuid.UUID(payload["sid"])
            session = AuthSession.objects.get(pk=session_id, user_id=user_id, revoked_at__isnull=True, expires_at__gt=timezone.now())
            user = User.objects.get(pk=user_id, status="active")
        except (jwt.PyJWTError, ValueError, KeyError, User.DoesNotExist, AuthSession.DoesNotExist):
            raise AuthenticationFailed("Invalid or expired access token")
        return (user, session)
