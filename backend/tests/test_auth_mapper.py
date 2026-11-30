from sqlalchemy.orm import configure_mappers

from app.models.user import User
from app.models.auth_session import AuthSession


def test_auth_session_relationships_are_configured():
    # Regression test for the login-time InvalidRequestError:
    # Mapper[User(users)] has no property 'auth_sessions'.
    configure_mappers()
    assert "auth_sessions" in User.__mapper__.relationships
    assert "user" in AuthSession.__mapper__.relationships
