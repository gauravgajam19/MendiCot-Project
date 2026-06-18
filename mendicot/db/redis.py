import os
import redis.asyncio as redis
from typing import Optional

# Default to a local redis instance if not provided
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# Global Redis client instance
redis_client: Optional[redis.Redis] = None

async def init_redis():
    """Initialize the Redis connection pool."""
    global redis_client
    redis_client = redis.from_url(
        REDIS_URL, 
        decode_responses=True,
        max_connections=100,
        health_check_interval=30,
        retry_on_timeout=True
    )

async def close_redis():
    """Close the Redis connection pool."""
    global redis_client
    if redis_client:
        await redis_client.aclose()

def get_redis() -> redis.Redis:
    """Get the initialized Redis client instance."""
    if redis_client is None:
        raise RuntimeError("Redis client is not initialized. Call init_redis() first.")
    return redis_client
