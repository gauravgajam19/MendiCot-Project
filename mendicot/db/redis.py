import os
import asyncio
import logging
import redis.asyncio as redis
from typing import Optional

logger = logging.getLogger(__name__)

# Default to a local redis instance if not provided
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# Global Redis client instance
redis_client: Optional[redis.Redis] = None

async def init_redis():
    """Initialize the Redis connection pool and verify connection."""
    global redis_client
    
    # Redact credentials in logs for security
    logged_url = REDIS_URL
    if "@" in REDIS_URL:
        try:
            parts = REDIS_URL.split("@")
            logged_url = f"{parts[0].split('://')[0]}://***@{parts[-1]}"
        except Exception:
            logged_url = "redis://***"
            
    logger.info(f"Initializing Redis client with URL: {logged_url}")
    
    redis_kwargs = {
        "decode_responses": True,
        "max_connections": 100,
        "health_check_interval": 30,
        "retry_on_timeout": True
    }
    
    # If using secure redis (rediss://), disable SSL certificate verification
    # to prevent connection errors due to self-signed or missing intermediate CA certs.
    if REDIS_URL.startswith("rediss://"):
        redis_kwargs["ssl_cert_reqs"] = None
        
    redis_client = redis.from_url(REDIS_URL, **redis_kwargs)
    
    # Verify connection with retries
    max_retries = 5
    retry_delay = 2
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Pinging Redis (attempt {attempt}/{max_retries})...")
            await redis_client.ping()
            logger.info("Redis connection verified successfully.")
            return
        except Exception as e:
            logger.warning(f"Redis connection attempt {attempt} failed: {e}")
            if attempt == max_retries:
                logger.error("Max Redis connection retries reached. Raising exception.")
                raise
            await asyncio.sleep(retry_delay)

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

