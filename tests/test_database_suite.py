import pytest
import asyncio
import time
import json
import functools
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from mendicot.db.postgres import Base
from mendicot.db.models import User, GameRoom, MatchHistory
from mendicot.db.crud import (
    create_user,
    get_user_by_username,
    create_game_room,
    update_game_room_status,
    record_match_history,
)
from mendicot.db.cache import (
    save_game_state,
    load_game_state,
    set_current_turn,
    get_current_turn,
    is_action_id_used,
    acquire_session_lock,
    release_session_lock,
    update_heartbeat,
    is_session_active,
)

# =====================================================================
# Sync-to-Async SQLAlchemy Session Wrapper
# =====================================================================
class AsyncScalarsWrapper:
    def __init__(self, sync_scalars):
        self.sync_scalars = sync_scalars

    def first(self):
        return self.sync_scalars.first()

    def all(self):
        return self.sync_scalars.all()

class AsyncResultWrapper:
    def __init__(self, sync_result):
        self.sync_result = sync_result

    def scalars(self):
        return AsyncScalarsWrapper(self.sync_result.scalars())

class AsyncSessionWrapper:
    def __init__(self, sync_session):
        self.sync_session = sync_session

    def add(self, instance, *args, **kwargs):
        self.sync_session.add(instance, *args, **kwargs)

    async def commit(self):
        self.sync_session.commit()

    async def rollback(self):
        self.sync_session.rollback()

    async def refresh(self, instance, *args, **kwargs):
        self.sync_session.refresh(instance, *args, **kwargs)

    async def execute(self, statement, *args, **kwargs):
        res = self.sync_session.execute(statement, *args, **kwargs)
        return AsyncResultWrapper(res)

# =====================================================================
# Mock Redis Client
# =====================================================================
class MockRedisClient:
    def __init__(self):
        self.store = {}
        self.sets = {}

    def _is_expired(self, key):
        if key not in self.store:
            return True
        value, expiry = self.store[key]
        if expiry is not None and time.time() > expiry:
            del self.store[key]
            return True
        return False

    async def set(self, key, value, ex=None, px=None, nx=False, xx=False):
        if nx:
            if key in self.store and not self._is_expired(key):
                return None
        if xx:
            if key not in self.store or self._is_expired(key):
                return None

        expiry = None
        if ex is not None:
            expiry = time.time() + ex
        elif px is not None:
            expiry = time.time() + (px / 1000.0)

        self.store[key] = (str(value), expiry)
        return True

    async def get(self, key):
        if self._is_expired(key):
            return None
        return self.store[key][0]

    async def sadd(self, key, member):
        member_str = str(member)
        if key not in self.sets:
            self.sets[key] = set()
        if member_str in self.sets[key]:
            return 0
        self.sets[key].add(member_str)
        return 1

    async def exists(self, key):
        if key in self.store and not self._is_expired(key):
            return 1
        if key in self.sets and self.sets[key]:
            return 1
        return 0

    async def delete(self, key):
        deleted = 0
        if key in self.store:
            del self.store[key]
            deleted = 1
        if key in self.sets:
            del self.sets[key]
            deleted = 1
        return deleted

    async def aclose(self):
        pass

# =====================================================================
# Pytest Decorator & Fixtures
# =====================================================================
def async_test(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        return asyncio.run(f(*args, **kwargs))
    return wrapper

@pytest.fixture
def db_session():
    """Provides a transactional wrapped session to an in-memory SQLite DB."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield AsyncSessionWrapper(session)
    finally:
        session.close()

@pytest.fixture(autouse=True)
def setup_redis():
    """Mocks Redis client global instance for cache module tests."""
    mock_redis = MockRedisClient()
    import mendicot.db.redis
    mendicot.db.redis.redis_client = mock_redis
    yield mock_redis
    mendicot.db.redis.redis_client = None

# =====================================================================
# Database Testing Suite
# =====================================================================

@async_test
async def test_user_creation(db_session):
    """Test 1: User creation & lookup"""
    # 1. Test successful user creation
    username = "jane_doe"
    password = "hashed_password_xyz"
    user = await create_user(db_session, username, password)
    assert user is not None
    assert user.id is not None
    assert user.username == username
    assert user.password_hash == password
    assert user.created_at is not None

    # 2. Test duplicate user creation (integrity constraint check)
    dup_user = await create_user(db_session, username, "some_other_password")
    assert dup_user is None

    # 3. Test retrieving user by username
    retrieved = await get_user_by_username(db_session, username)
    assert retrieved is not None
    assert retrieved.id == user.id
    assert retrieved.username == username

@async_test
async def test_room_creation_persistence(db_session):
    """Test 3: Room creation persistence & status updates"""
    # 1. Create a host user
    host = await create_user(db_session, "room_host")
    assert host is not None

    # 2. Create game room with host reference
    room_code = "ROOM123"
    room = await create_game_room(db_session, room_code, host.id)
    assert room is not None
    assert room.id is not None
    assert room.room_code == room_code
    assert room.host_user_id == host.id
    assert room.status == "waiting"
    assert room.created_at is not None

    # 3. Update room status to playing
    updated_room = await update_game_room_status(db_session, room_code, "playing")
    assert updated_room is not None
    assert updated_room.status == "playing"

    # 4. Update status on non-existent room
    invalid_room = await update_game_room_status(db_session, "INVALID", "playing")
    assert invalid_room is None

@async_test
async def test_match_history_saving(db_session):
    """Test 2: Match history saving"""
    # 1. Set up room dependency
    room = await create_game_room(db_session, "MATCH_ROOM")
    assert room is not None

    # 2. Record match history
    winner_team = 1
    t1_score = 7
    t2_score = 6
    history = await record_match_history(
        db_session,
        room_id=room.id,
        winner_team=winner_team,
        team_1_score=t1_score,
        team_2_score=t2_score
    )

    assert history is not None
    assert history.id is not None
    assert history.room_id == room.id
    assert history.winner_team == winner_team
    assert history.team_1_score == t1_score
    assert history.team_2_score == t2_score
    assert history.completed_at is not None

@async_test
async def test_redis_active_game_state_storage(setup_redis):
    """Test 4: Redis active game state storage"""
    room_code = "GAME_STATE_ROOM"
    state = {
        "room_code": room_code,
        "phase": "playing",
        "scores": {"team_1": 0, "team_2": 0},
        "hands": {"player_1": ["SPADES_ACE", "HEARTS_TEN"]},
        "turn": "player_1"
    }

    # 1. Test saving state
    await save_game_state(room_code, state)

    # 2. Test loading state
    loaded_state = await load_game_state(room_code)
    assert loaded_state == state

    # 3. Test loading state for non-existent room
    empty_state = await load_game_state("NON_EXISTENT")
    assert empty_state is None

    # 4. Test current turn tracking
    await set_current_turn(room_code, "player_2")
    current_turn = await get_current_turn(room_code)
    assert current_turn == "player_2"

@async_test
async def test_session_storage(setup_redis):
    """Test 5: Session storage (locks, heartbeats, used action IDs)"""
    session_id = "sess_player_abc"

    # 1. Distributed lock test
    # Initial lock acquisition should succeed
    assert await acquire_session_lock(session_id) is True
    # Subsequent lock acquisition should fail
    assert await acquire_session_lock(session_id) is False
    # Release lock
    await release_session_lock(session_id)
    # Re-acquisition should succeed
    assert await acquire_session_lock(session_id) is True

    # 2. Session heartbeat test
    # Initial check should be inactive
    assert await is_session_active(session_id) is False
    # Update heartbeat
    await update_heartbeat(session_id)
    # Check active
    assert await is_session_active(session_id) is True
    # Simulate TTL expiration (manually updating mock store time)
    setup_redis.store[f"heartbeat:{session_id}"] = ("ACTIVE", time.time() - 1)
    # Should now be inactive
    assert await is_session_active(session_id) is False

    # 3. Action ID anti-cheat tracking test
    # First time using action_id should return False (not used)
    assert await is_action_id_used(session_id, "action_1") is False
    # Second time using same action_id should return True (used/duplicate)
    assert await is_action_id_used(session_id, "action_1") is True
    # Different action_id should return False
    assert await is_action_id_used(session_id, "action_2") is False

@async_test
async def test_data_retrieval_consistency(db_session, setup_redis):
    """Test 6: Data retrieval consistency between operations"""
    # Verify that database records are retrieved exactly as written and types are preserved
    username = "consistent_user"
    user = await create_user(db_session, username, "pass")
    
    room_code = "CONSISTENT_ROOM"
    room = await create_game_room(db_session, room_code, user.id)
    
    history = await record_match_history(db_session, room.id, 2, 4, 9)

    # Re-retrieve and compare fields
    retrieved_user = await get_user_by_username(db_session, username)
    assert retrieved_user.id == user.id
    assert retrieved_user.username == user.username
    assert retrieved_user.password_hash == user.password_hash

    # Query room using direct models to test relationships/attributes
    from sqlalchemy.future import select
    res = await db_session.execute(select(GameRoom).where(GameRoom.room_code == room_code))
    retrieved_room = res.scalars().first()
    assert retrieved_room.id == room.id
    assert retrieved_room.host_user_id == user.id
    assert retrieved_room.status == "waiting"

    # Query match history
    res_hist = await db_session.execute(select(MatchHistory).where(MatchHistory.room_id == room.id))
    retrieved_hist = res_hist.scalars().first()
    assert retrieved_hist.id == history.id
    assert retrieved_hist.winner_team == 2
    assert retrieved_hist.team_1_score == 4
    assert retrieved_hist.team_2_score == 9

    # Verify Redis consistent types
    room_code_redis = "CONS_REDIS"
    state = {"turn": 5, "active": True, "metadata": {"nested": "value"}}
    await save_game_state(room_code_redis, state)
    loaded = await load_game_state(room_code_redis)
    assert loaded == state
    assert isinstance(loaded["turn"], int)
    assert isinstance(loaded["active"], bool)
    assert loaded["metadata"]["nested"] == "value"
