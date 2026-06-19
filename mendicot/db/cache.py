import json
import re
import uuid
from typing import Optional, Dict
from mendicot.db.redis import get_redis

# Key prefixes
GAME_STATE_PREFIX = "game_state:"
TURN_PREFIX = "turn:"
ACTION_IDS_PREFIX = "action_ids:"
LOCK_PREFIX = "lock:session:"
HEARTBEAT_PREFIX = "heartbeat:"

# Expirations (in seconds)
HEARTBEAT_TTL = 30
LOCK_TTL = 5 # 5 seconds for a lock

# Global in-memory storage for locks held by this process/worker
_session_lock_tokens: Dict[str, str] = {}

# Lua script to release lock atomically only if token matches
RELEASE_LOCK_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""

def validate_redis_key_part(part: str, name: str = "Key part") -> None:
    if not part or not isinstance(part, str) or not part.strip():
        raise ValueError(f"{name} cannot be empty")
    if not re.match(r"^[a-zA-Z0-9_\-]+$", part):
        raise ValueError(f"{name} contains invalid characters: {part}")

async def save_game_state(room_code: str, state_dict: dict) -> None:
    """Saves the serialized game state to Redis."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    await redis.set(f"{GAME_STATE_PREFIX}{room_code}", json.dumps(state_dict))

async def load_game_state(room_code: str) -> Optional[dict]:
    """Loads the serialized game state from Redis."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    data = await redis.get(f"{GAME_STATE_PREFIX}{room_code}")
    if data:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None
    return None

async def set_current_turn(room_code: str, player_id: str) -> None:
    """Sets the current turn to a specific player ID."""
    validate_redis_key_part(room_code, "room_code")
    validate_redis_key_part(player_id, "player_id")
    redis = get_redis()
    await redis.set(f"{TURN_PREFIX}{room_code}", player_id)

async def get_current_turn(room_code: str) -> Optional[str]:
    """Gets the player ID whose turn it is."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    return await redis.get(f"{TURN_PREFIX}{room_code}")

async def is_action_id_used(session_id: str, action_id: str) -> bool:
    """Checks if an action ID has been used for this session."""
    validate_redis_key_part(session_id, "session_id")
    validate_redis_key_part(action_id, "action_id")
    redis = get_redis()
    key = f"{ACTION_IDS_PREFIX}{session_id}"
    # sadd returns 1 if added (new), 0 if already exists
    added = await redis.sadd(key, action_id)
    # Set TTL of 1 hour on the action IDs set key to prevent memory leaks/bloat
    if hasattr(redis, "expire"):
        await redis.expire(key, 3600)
    return added == 0

async def acquire_session_lock(session_id: str) -> bool:
    """Attempts to acquire a distributed lock for a session. Returns True if acquired."""
    validate_redis_key_part(session_id, "session_id")
    redis = get_redis()
    token = str(uuid.uuid4())
    # SET NX PX lock_ttl
    acquired = await redis.set(
        f"{LOCK_PREFIX}{session_id}", 
        token, 
        nx=True, 
        px=LOCK_TTL * 1000 # px is in milliseconds
    )
    if acquired:
        _session_lock_tokens[session_id] = token
    return bool(acquired)

async def release_session_lock(session_id: str) -> None:
    """Releases a session lock."""
    validate_redis_key_part(session_id, "session_id")
    redis = get_redis()
    token = _session_lock_tokens.pop(session_id, None)
    if token:
        # Atomic lock release using Lua script to prevent releasing locks held by other workers/clients
        # Supports both real Redis client (which has eval) and MockRedisClient
        if hasattr(redis, "eval"):
            await redis.eval(RELEASE_LOCK_SCRIPT, 1, f"{LOCK_PREFIX}{session_id}", token)
        else:
            # Fallback to key read and conditional delete if MockRedisClient doesn't support eval
            current_val = await redis.get(f"{LOCK_PREFIX}{session_id}")
            if current_val == token:
                await redis.delete(f"{LOCK_PREFIX}{session_id}")
    else:
        # Default fallback
        await redis.delete(f"{LOCK_PREFIX}{session_id}")

async def update_heartbeat(session_id: str) -> None:
    """Updates the heartbeat timestamp for a session."""
    validate_redis_key_part(session_id, "session_id")
    redis = get_redis()
    await redis.set(f"{HEARTBEAT_PREFIX}{session_id}", "ACTIVE", ex=HEARTBEAT_TTL)

async def is_session_active(session_id: str) -> bool:
    """Checks if a session has had a recent heartbeat."""
    validate_redis_key_part(session_id, "session_id")
    redis = get_redis()
    exists = await redis.exists(f"{HEARTBEAT_PREFIX}{session_id}")
    return bool(exists)

ROOM_STATE_BACKUP_PREFIX = "room_backup:"

async def save_room_state(room_code: str, room_data: dict) -> None:
    """Saves room metadata + player list to Redis as backup."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    await redis.set(f"{ROOM_STATE_BACKUP_PREFIX}{room_code}", json.dumps(room_data), ex=3600)

async def load_room_state(room_code: str) -> Optional[dict]:
    """Loads room metadata from Redis backup."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    data = await redis.get(f"{ROOM_STATE_BACKUP_PREFIX}{room_code}")
    if data:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None
    return None

async def delete_room_state(room_code: str) -> None:
    """Removes room backup from Redis when room is destroyed."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    await redis.delete(f"{ROOM_STATE_BACKUP_PREFIX}{room_code}")

TEAM_ASSIGN_PREFIX = "team_assign:"

async def save_team_assignments(room_code: str, assignments: dict) -> None:
    """Saves team assignments to Redis."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    await redis.set(f"{TEAM_ASSIGN_PREFIX}{room_code}", json.dumps(assignments), ex=3600)

async def load_team_assignments(room_code: str) -> Optional[dict]:
    """Loads team assignments from Redis."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    data = await redis.get(f"{TEAM_ASSIGN_PREFIX}{room_code}")
    if data:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None
    return None

async def delete_team_assignments(room_code: str) -> None:
    """Removes team assignments from Redis."""
    validate_redis_key_part(room_code, "room_code")
    redis = get_redis()
    await redis.delete(f"{TEAM_ASSIGN_PREFIX}{room_code}")

