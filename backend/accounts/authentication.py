import uuid, jwt
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import User
from .security import decode_access_token
class CLARAJWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header: return None
        if len(header) != 2 or header[0].lower() != b"bearer": raise AuthenticationFailed("Invalid or expired access token")
        try:
            payload = decode_access_token(header[1].decode())
            user_id = uuid.UUID(payload["sub"])
            user = User.objects.get(pk=user_id, status="active")
        except (jwt.PyJWTError, ValueError, KeyError, User.DoesNotExist):
            raise AuthenticationFailed("Invalid or expired access token")
        return (user, None)
