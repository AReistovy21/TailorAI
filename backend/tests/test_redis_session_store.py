"""RedisSessionStore against a real Redis (set TEST_REDIS_URL to run)."""

import os
import uuid
from collections.abc import Iterator

import pytest
from redis import Redis

from app.core.sessions import (
    RedisSessionStore,
    create_session,
    load_session,
    revoke_user_sessions,
)

REDIS_URL = os.environ.get("TEST_REDIS_URL")
pytestmark = pytest.mark.skipif(not REDIS_URL, reason="TEST_REDIS_URL is not set")


@pytest.fixture
def store() -> Iterator[RedisSessionStore]:
    assert REDIS_URL is not None
    client = Redis.from_url(REDIS_URL, decode_responses=True)
    client.flushdb()
    yield RedisSessionStore(client)
    client.flushdb()


def test_incr_given_new_key_starts_window_and_keeps_it(
    store: RedisSessionStore,
) -> None:
    assert store.incr("k", 900) == 1
    assert store.incr("k", 900) == 2
    assert store.get("k") == "2"
    assert 899 <= store.ttl("k") <= 900


def test_ttl_given_missing_key_returns_negative(store: RedisSessionStore) -> None:
    assert store.ttl("missing") < 0


def test_revoke_user_sessions_given_two_sessions_deletes_both(
    store: RedisSessionStore,
) -> None:
    user_id, other_id = uuid.uuid4(), uuid.uuid4()
    first, second = create_session(store, user_id), create_session(store, user_id)
    other = create_session(store, other_id)

    revoke_user_sessions(store, user_id)

    assert load_session(store, first) is None
    assert load_session(store, second) is None
    assert load_session(store, other) is not None


def test_revoke_user_sessions_given_no_sessions_is_noop(
    store: RedisSessionStore,
) -> None:
    revoke_user_sessions(store, uuid.uuid4())
