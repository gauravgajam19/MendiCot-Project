#!/usr/bin/env python3
"""
MendiCot Database Stress Testing Script
Simulates 500 active matches running concurrently to stress-test PostgreSQL and Redis.
Measures latency, concurrency, failed writes, corrupted states, and performance bottlenecks.
"""
import argparse
import asyncio
import sys
import time
import random
from collections import defaultdict
from typing import List, Dict, Any, Optional

# Enable SelectorEventLoop policy on Windows for psycopg compatibility
if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except AttributeError:
        pass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

# Database imports
from mendicot.db.postgres import init_db, close_db, AsyncSessionLocal, engine as pg_engine
from mendicot.db.redis import init_redis, close_redis, get_redis
from mendicot.db.models import Base, User, GameRoom, MatchHistory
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
    acquire_session_lock,
    release_session_lock,
    update_heartbeat,
    is_session_active,
    is_action_id_used,
)

# =====================================================================
# Sync-to-Async SQLAlchemy Session Wrapper for SQLite Mock Mode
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
    def __init__(self, sync_session, latency_ms=1.5):
        self.sync_session = sync_session
        self.latency_ms = latency_ms

    async def _delay(self):
        if self.latency_ms > 0:
            # Add small random jitter around latency to simulate real network/DB load
            jitter = random.uniform(0.5, 1.5)
            await asyncio.sleep((self.latency_ms * jitter) / 1000.0)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                await self.rollback()
            else:
                await self.commit()
        finally:
            self.sync_session.close()

    def add(self, instance, *args, **kwargs):
        self.sync_session.add(instance, *args, **kwargs)

    async def commit(self):
        await self._delay()
        self.sync_session.commit()

    async def rollback(self):
        await self._delay()
        self.sync_session.rollback()

    async def refresh(self, instance, *args, **kwargs):
        await self._delay()
        self.sync_session.refresh(instance, *args, **kwargs)

    async def execute(self, statement, *args, **kwargs):
        await self._delay()
        res = self.sync_session.execute(statement, *args, **kwargs)
        return AsyncResultWrapper(res)

# =====================================================================
# Mock Redis Client with Simulated Network Latency
# =====================================================================
class MockRedisClient:
    def __init__(self, latency_ms=1.0):
        self.store = {}
        self.sets = {}
        self.latency_ms = latency_ms

    async def _delay(self):
        if self.latency_ms > 0:
            jitter = random.uniform(0.5, 1.5)
            await asyncio.sleep((self.latency_ms * jitter) / 1000.0)

    def _is_expired(self, key):
        if key not in self.store:
            return True
        value, expiry = self.store[key]
        if expiry is not None and time.time() > expiry:
            del self.store[key]
            return True
        return False

    async def set(self, key, value, ex=None, px=None, nx=False, xx=False):
        await self._delay()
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
        await self._delay()
        if self._is_expired(key):
            return None
        return self.store[key][0]

    async def sadd(self, key, member):
        await self._delay()
        member_str = str(member)
        if key not in self.sets:
            self.sets[key] = set()
        if member_str in self.sets[key]:
            return 0
        self.sets[key].add(member_str)
        return 1

    async def exists(self, key):
        await self._delay()
        if key in self.store and not self._is_expired(key):
            return 1
        if key in self.sets and self.sets[key]:
            return 1
        return 0

    async def delete(self, key):
        await self._delay()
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
# Telemetry and Global Statistics Tracker
# =====================================================================
class StressTestMetrics:
    def __init__(self, slow_threshold_ms=50.0):
        self.slow_threshold_ms = slow_threshold_ms
        self.latencies = defaultdict(list)
        self.failed_writes = defaultdict(int)
        self.corrupted_states = defaultdict(int)
        self.slow_queries = []
        self.lock = asyncio.Lock()

    async def record_latency(self, op_group: str, op_name: str, elapsed_ms: float):
        async with self.lock:
            self.latencies[op_group].append(elapsed_ms)
            if elapsed_ms > self.slow_threshold_ms:
                self.slow_queries.append({
                    "group": op_group,
                    "operation": op_name,
                    "latency_ms": elapsed_ms
                })

    async def record_failure(self, error_msg: str):
        async with self.lock:
            self.failed_writes[error_msg] += 1

    async def record_corruption(self, corruption_type: str):
        async with self.lock:
            self.corrupted_states[corruption_type] += 1

metrics = StressTestMetrics()

# Context manager for measuring DB call performance
class MeasureDBTime:
    def __init__(self, op_group: str, op_name: str, threshold_ms=50.0):
        self.op_group = op_group
        self.op_name = op_name
        self.threshold_ms = threshold_ms

    async def __aenter__(self):
        self.start = time.perf_counter()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        elapsed = (time.perf_counter() - self.start) * 1000
        if exc_type is not None:
            err_msg = f"{self.op_group} Write Error ({exc_type.__name__}): {str(exc_val)}"
            await metrics.record_failure(err_msg)
            # We return False to let exception propagate if needed, but we handle it in match sim
            return False
        
        await metrics.record_latency(self.op_group, self.op_name, elapsed)

# =====================================================================
# Mock Database Setup Helpers
# =====================================================================
mock_session_factory = None

def init_mock_db():
    global mock_session_factory
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    # SQLite memory DB with shared cache for concurrent threads/connections in process
    engine = create_engine("sqlite:///file:stress_test_mem?mode=memory&cache=shared", pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)
    mock_session_factory = sessionmaker(bind=engine)

def get_mock_db_session():
    if mock_session_factory is None:
        raise RuntimeError("Mock DB session factory is not initialized.")
    return AsyncSessionWrapper(mock_session_factory())

# =====================================================================
# Match Simulation Logic
# =====================================================================
async def simulate_single_match(match_idx: int, mock_mode: bool, db_session_func, run_id: int):
    """
    Simulates database interactions for a single MendiCot match.
    Runs 4 concurrent players, setup, gameplay loop, persistence, and cleanup.
    """
    room_code = f"ROOM_{run_id}_{match_idx:05d}_{random.randint(1000, 9999)}"
    player_ids = [f"u_{run_id}_{match_idx}_{p}" for p in range(1, 5)]

    # We use a session per sequence or share it. For Postgres, we fetch a session
    # from the session generator, or use AsyncSessionLocal directly.
    # To avoid long-running transaction blocks, we create sessions when needed.
    
    async def get_session():
        if mock_mode:
            return get_mock_db_session()
        else:
            return AsyncSessionLocal()

    # 1. User Creation (Concurrent writes test)
    user_ids = []
    async def create_and_track_user(username):
        try:
            async with await get_session() as session:
                async with MeasureDBTime("Postgres Writes", f"create_user({username})"):
                    u = await create_user(session, username, "stress_pwd_hash")
                    if u:
                        user_ids.append(u.id)
                    else:
                        # User already exists? (should be unique in test)
                        await metrics.record_failure("Postgres User Creation Mismatch (None returned)")
        except Exception as e:
            await metrics.record_failure(f"Postgres Write Exception in User Creation: {e}")

    await asyncio.gather(*(create_and_track_user(pid) for pid in player_ids))

    # Check for User Persistence Integrity (Concurrent reads test)
    async def verify_user_persisted(username):
        try:
            async with await get_session() as session:
                async with MeasureDBTime("Postgres Reads", f"get_user_by_username({username})"):
                    u = await get_user_by_username(session, username)
                    if not u or u.username != username:
                        await metrics.record_corruption("Postgres User Read-after-write mismatch")
        except Exception as e:
            await metrics.record_failure(f"Postgres Read Exception: {e}")

    await asyncio.gather(*(verify_user_persisted(pid) for pid in player_ids))

    # 2. Game Room Creation (Postgres Write)
    room_id = None
    try:
        async with await get_session() as session:
            async with MeasureDBTime("Postgres Writes", "create_game_room"):
                host_id = user_ids[0] if user_ids else None
                room = await create_game_room(session, room_code, host_id)
                room_id = room.id
    except Exception as e:
        await metrics.record_failure(f"Postgres Game Room Creation Exception: {e}")
        return

    # 3. Session Locks & Heartbeats (Redis updates and Session Performance)
    # Exclusivity verification test (Corruption check)
    lock_successes = []
    async def attempt_conflict_lock(pid):
        try:
            async with MeasureDBTime("Session Ops", "acquire_session_lock(conflict)"):
                # Two tasks try to lock player 1's session simultaneously
                acquired = await acquire_session_lock(f"sess_{player_ids[0]}")
                lock_successes.append(acquired)
        except Exception as e:
            await metrics.record_failure(f"Redis Session Lock Exception: {e}")

    # Launch two concurrent attempts for the same lock
    await asyncio.gather(attempt_conflict_lock(player_ids[0]), attempt_conflict_lock(player_ids[0]))
    
    # Exactly one should succeed, one should fail
    if lock_successes.count(True) != 1:
        await metrics.record_corruption("Redis Session Lock Exclusivity Violation")

    # Release conflict lock
    try:
        async with MeasureDBTime("Session Ops", "release_session_lock(conflict)"):
            await release_session_lock(f"sess_{player_ids[0]}")
    except Exception as e:
        await metrics.record_failure(f"Redis Release Lock Exception: {e}")

    # Lock sessions normally for all players
    async def lock_and_heartbeat(pid):
        try:
            async with MeasureDBTime("Session Ops", f"acquire_session_lock({pid})"):
                locked = await acquire_session_lock(f"sess_{pid}")
                if not locked:
                    await metrics.record_corruption("Redis Lock Failure for unique player")
            
            async with MeasureDBTime("Session Ops", f"update_heartbeat({pid})"):
                await update_heartbeat(f"sess_{pid}")

            async with MeasureDBTime("Session Ops", f"is_session_active({pid})"):
                active = await is_session_active(f"sess_{pid}")
                if not active:
                    await metrics.record_corruption("Redis Session Heartbeat read mismatch")
        except Exception as e:
            await metrics.record_failure(f"Redis Lock/Heartbeat Exception: {e}")

    await asyncio.gather(*(lock_and_heartbeat(pid) for pid in player_ids))

    # Anti-cheat Action ID uniqueness check (Session storage performance)
    action_successes = []
    async def attempt_action_id(pid, action_id):
        try:
            async with MeasureDBTime("Session Ops", "is_action_id_used"):
                used = await is_action_id_used(f"sess_{pid}", action_id)
                action_successes.append(used)
        except Exception as e:
            await metrics.record_failure(f"Redis Action ID Check Exception: {e}")

    # Send action_1 twice
    await attempt_action_id(player_ids[0], "action_1")
    await attempt_action_id(player_ids[0], "action_1")

    # The first should return False (not used), the second should return True (used/duplicate)
    if action_successes != [False, True]:
        await metrics.record_corruption("Redis Action ID Anti-Cheat Bypass")

    # 4. Gameplay Loop (Redis Updates & turn progression)
    # Simulate 5 turns of gameplay
    game_state_dict = {
        "room_code": room_code,
        "phase": "playing",
        "scores": {"team_1": 0, "team_2": 0},
        "hands": {pid: ["CARD1", "CARD2"] for pid in player_ids},
        "turn": player_ids[0]
    }

    for turn_idx in range(5):
        current_player = player_ids[turn_idx % 4]
        next_player = player_ids[(turn_idx + 1) % 4]
        
        # Update current turn and save game state
        try:
            async with MeasureDBTime("Redis Writes", "set_current_turn"):
                await set_current_turn(room_code, current_player)

            game_state_dict["turn"] = current_player
            # Modifying scores to show state changing
            game_state_dict["scores"]["team_1"] += random.randint(0, 2)
            
            async with MeasureDBTime("Redis Writes", "save_game_state"):
                await save_game_state(room_code, game_state_dict)

            # Read back and verify (Redis Reads)
            async with MeasureDBTime("Redis Reads", "get_current_turn"):
                read_turn = await get_current_turn(room_code)
                if read_turn != current_player:
                    await metrics.record_corruption("Redis current turn mismatch")

            async with MeasureDBTime("Redis Reads", "load_game_state"):
                read_state = await load_game_state(room_code)
                if not read_state or read_state.get("scores") != game_state_dict["scores"]:
                    await metrics.record_corruption("Redis game state serialization mismatch")

        except Exception as e:
            await metrics.record_failure(f"Redis Gameplay Loop Exception: {e}")

    # 5. PostgreSQL Persistence (Match completion & persistence check)
    try:
        async with await get_session() as session:
            async with MeasureDBTime("Postgres Writes", "update_game_room_status(playing)"):
                await update_game_room_status(session, room_code, "playing")

            async with MeasureDBTime("Postgres Writes", "record_match_history"):
                history = await record_match_history(
                    session,
                    room_id=room_id,
                    winner_team=random.choice([1, 2]),
                    team_1_score=random.randint(5, 13),
                    team_2_score=random.randint(5, 13)
                )

            async with MeasureDBTime("Postgres Writes", "update_game_room_status(finished)"):
                await update_game_room_status(session, room_code, "finished")

        # Verify Room Persistence via read
        async with await get_session() as session:
            async with MeasureDBTime("Postgres Reads", "verify_room_status"):
                # Direct check
                result = await session.execute(select(GameRoom).where(GameRoom.id == room_id))
                persisted_room = result.scalars().first()
                if not persisted_room or persisted_room.status != "finished":
                    await metrics.record_corruption("Postgres Room status persistence failure")
    except Exception as e:
        await metrics.record_failure(f"Postgres Match Completion Persistence Exception: {e}")

    # 6. Cleanup Locks
    async def cleanup_player_lock(pid):
        try:
            async with MeasureDBTime("Session Ops", f"release_session_lock({pid})"):
                await release_session_lock(f"sess_{pid}")
        except Exception as e:
            await metrics.record_failure(f"Redis Release Lock Cleanup Exception: {e}")

    await asyncio.gather(*(cleanup_player_lock(pid) for pid in player_ids))

# =====================================================================
# Main Simulation Orchestration
# =====================================================================
async def run_stress_test(num_matches: int, concurrency: int, mock_mode: bool):
    print(f"\nInitializing MendiCot DB Stress Test...")
    print(f"Matches to simulate: {num_matches}")
    print(f"Max Concurrency: {concurrency}")
    print(f"Execution Mode: {'MOCK (SQLite / In-Memory Redis)' if mock_mode else 'REAL (Postgres / Redis)'}\n")

    # Initialize Databases
    if mock_mode:
        init_mock_db()
        # Initialize mock redis client globally
        import mendicot.db.redis
        mock_redis = MockRedisClient(latency_ms=1.5)
        mendicot.db.redis.redis_client = mock_redis
    else:
        try:
            await init_db()
            print("PostgreSQL connection initialized.")
        except Exception as e:
            print(f"FATAL: PostgreSQL failed to initialize: {e}")
            sys.exit(1)
        
        try:
            await init_redis()
            print("Redis connection initialized.")
        except Exception as e:
            print(f"FATAL: Redis failed to initialize: {e}")
            await close_db()
            sys.exit(1)

    print("\nStarting Stress Simulation...")
    start_time = time.perf_counter()

    # Semaphore to bound concurrent database requests
    sem = asyncio.Semaphore(concurrency)
    run_id = random.randint(1000, 9999)

    async def worker(match_idx):
        async with sem:
            await simulate_single_match(match_idx, mock_mode, get_mock_db_session if mock_mode else AsyncSessionLocal, run_id)

    # Schedule all 500 match simulations
    tasks = [worker(i) for i in range(1, num_matches + 1)]
    await asyncio.gather(*tasks)

    end_time = time.perf_counter()
    total_duration = end_time - start_time
    throughput = num_matches / total_duration

    # Cleanup Databases
    if mock_mode:
        import mendicot.db.redis
        mendicot.db.redis.redis_client = None
    else:
        await close_db()
        await close_redis()

    # =====================================================================
    # Print Stress Test Report
    # =====================================================================
    print("\n" + "=" * 60)
    print("                MENDICOT DATABASE STRESS TEST REPORT")
    print("=" * 60)
    print(f"Execution Mode:    {'MOCK (SQLite / In-Memory Redis)' if mock_mode else 'REAL (Postgres / Redis)'}")
    print(f"Total Matches Run: {num_matches}")
    print(f"Max Concurrency:   {concurrency}")
    print(f"Total Duration:    {total_duration:.2f} seconds")
    print(f"Throughput:        {throughput:.2f} matches/second")
    print("-" * 60)
    
    print("PERFORMANCE BOTTLENECKS (LATENCY STATISTICS IN MS)")
    print("-" * 60)
    print(f"{'Operation Group':<20} | {'Count':<6} | {'Min':<6} | {'Avg':<6} | {'P95':<6} | {'Max':<6}")
    print("-" * 60)

    for op_group, lat_list in sorted(metrics.latencies.items()):
        if lat_list:
            count = len(lat_list)
            min_val = min(lat_list)
            avg_val = sum(lat_list) / count
            max_val = max(lat_list)
            
            # Compute P95
            sorted_lats = sorted(lat_list)
            p95_idx = int(count * 0.95)
            p95_val = sorted_lats[min(p95_idx, count - 1)]
            
            print(f"{op_group:<20} | {count:<6} | {min_val:<6.1f} | {avg_val:<6.1f} | {p95_val:<6.1f} | {max_val:<6.1f}")
        else:
            print(f"{op_group:<20} | 0      | -      | -      | -      | -")

    print("-" * 60)
    print("FAILED WRITES")
    print("-" * 60)
    if metrics.failed_writes:
        for err, count in metrics.failed_writes.items():
            print(f"- [Count: {count}] {err}")
    else:
        print(" None detected")

    print("-" * 60)
    print("CORRUPTED STATES")
    print("-" * 60)
    if metrics.corrupted_states:
        for corruption, count in metrics.corrupted_states.items():
            print(f"- {corruption}: {count}")
    else:
        print(" None detected")

    print("-" * 60)
    print(f"SLOW QUERY ISSUES (THRESHOLD: {metrics.slow_threshold_ms}ms)")
    print("-" * 60)
    print(f"Total Slow Queries: {len(metrics.slow_queries)}")
    if metrics.slow_queries:
        # Sort by slowest and show top 5
        sorted_slows = sorted(metrics.slow_queries, key=lambda x: x["latency_ms"], reverse=True)
        print("Top 5 Slowest Operations:")
        for idx, sq in enumerate(sorted_slows[:5], 1):
            print(f" {idx}. [{sq['group']}] {sq['operation']} ({sq['latency_ms']:.1f} ms)")
    else:
        print(" None detected")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MendiCot Database Stress Testing CLI")
    parser.add_argument("--matches", type=int, default=500, help="Number of simulated matches (default: 500)")
    parser.add_argument("--concurrency", type=int, default=50, help="Max active matches concurrently (default: 50)")
    parser.add_argument("--mock", action="store_true", help="Force mock mode using SQLite and in-memory Redis")
    args = parser.parse_args()

    # Auto-detect if real Postgres/Redis is down and fall back to mock unless running against real is explicitly possible
    use_mock = args.mock
    if not use_mock:
        # Check connection
        async def check_real_dbs():
            try:
                # Try postgres connection
                async with pg_engine.connect() as conn:
                    pass
                # Try redis connection
                await init_redis()
                await get_redis().ping()
                await close_redis()
                return False
            except Exception:
                return True

        print("Checking connection to PostgreSQL and Redis services...")
        use_mock = asyncio.run(check_real_dbs())
        if use_mock:
            print("PostgreSQL or Redis is unavailable. Auto-falling back to Mock Database Mode.")
        else:
            print("PostgreSQL and Redis are available. Using Real Database Mode.")

    asyncio.run(run_stress_test(args.matches, args.concurrency, use_mock))
