import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.users.models import Role, User

PASSWORD = "Senha-forte-123"


@pytest.fixture
def make_user(db):
    def _make(role, username=None):
        return User.objects.create_user(
            username=username or f"user_{role}", password=PASSWORD, role=role
        )

    return _make


def _authenticated(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def anon():
    return APIClient()


@pytest.fixture
def as_admin(make_user):
    return _authenticated(make_user(Role.ADMIN))


@pytest.fixture
def as_receptionist(make_user):
    return _authenticated(make_user(Role.RECEPTIONIST))


@pytest.fixture
def as_professional(make_user):
    return _authenticated(make_user(Role.PROFESSIONAL))


@pytest.fixture(autouse=True)
def clear_cache():
    """O Redis é compartilhado entre execuções: sem isso, ids repetidos leem cache antigo."""
    cache.clear()
    yield
