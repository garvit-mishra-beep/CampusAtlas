"""IAM AuthProvider — X-Actor-Id resolution into a Principal (backward compatible)."""

from __future__ import annotations

import uuid

import pytest
from app.core.exceptions import UnauthorizedError
from app.iam.auth_provider import (
    ActorHeaderAuthProvider,
    AuthProvider,
    get_auth_provider,
    set_auth_provider,
)
from app.iam.dependencies import get_current_principal
from app.iam.principal import Principal

pytestmark = pytest.mark.asyncio


async def test_authenticate_resolves_a_principal(session_factory, admin_user) -> None:
    async with session_factory() as session:
        principal = await ActorHeaderAuthProvider().authenticate(
            session, actor_id=str(admin_user.id)
        )
        assert principal.user_id == admin_user.id
        assert principal.is_admin
        assert principal.institution_id == admin_user.institution_id


async def test_authenticate_rejects_missing_invalid_and_unknown(session_factory) -> None:
    provider = ActorHeaderAuthProvider()
    async with session_factory() as session:
        with pytest.raises(UnauthorizedError):
            await provider.authenticate(session, actor_id=None)
        with pytest.raises(UnauthorizedError):
            await provider.authenticate(session, actor_id="not-a-uuid")
        with pytest.raises(UnauthorizedError):
            await provider.authenticate(session, actor_id=str(uuid.uuid4()))


async def test_get_current_principal_dep_resolves_via_provider(session_factory, admin_user) -> None:
    async with session_factory() as session:
        principal = await get_current_principal(session, str(admin_user.id))
        assert principal.user_id == admin_user.id and principal.is_admin


async def test_auth_provider_is_swappable(session_factory, admin_user) -> None:
    """The whole point of the abstraction: install a different provider without
    touching authorization. Here a fake provider ignores the header entirely."""

    class _FakeProvider(AuthProvider):
        async def authenticate(self, session, *, actor_id=None, bearer_token=None) -> Principal:
            from app.iam.principal import principal_from_user

            return principal_from_user(admin_user)

    original = get_auth_provider()
    try:
        set_auth_provider(_FakeProvider())
        assert isinstance(get_auth_provider(), _FakeProvider)
        async with session_factory() as session:
            p = await get_current_principal(session, None)  # no header — fake ignores it
            assert p.is_admin
    finally:
        set_auth_provider(original)
