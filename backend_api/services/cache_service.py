"""
Cache Service
In-memory caching for API responses
Can be upgraded to Azure Redis Cache for production
"""
import json
from datetime import datetime, timedelta
from typing import Any, Optional, Dict
from loguru import logger
import threading


class CacheService:
    """
    Simple in-memory cache with TTL support
    For production, replace with Azure Redis Cache
    """
    
    def __init__(self):
        """Initialize cache"""
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        logger.info("✅ Cache service initialized (in-memory)")
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found/expired
        """
        with self._lock:
            if key not in self._cache:
                return None
            
            entry = self._cache[key]
            
            # Check if expired
            if datetime.utcnow() > entry["expires_at"]:
                del self._cache[key]
                logger.debug(f"Cache expired: {key}")
                return None
            
            logger.debug(f"Cache hit: {key}")
            return entry["value"]
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """
        Set value in cache with TTL
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (default: 1 hour)
        """
        with self._lock:
            expires_at = datetime.utcnow() + timedelta(seconds=ttl)
            self._cache[key] = {
                "value": value,
                "expires_at": expires_at,
                "created_at": datetime.utcnow()
            }
            logger.debug(f"Cache set: {key} (TTL: {ttl}s)")
    
    def delete(self, key: str) -> bool:
        """
        Delete key from cache
        
        Args:
            key: Cache key
            
        Returns:
            True if deleted, False if not found
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                logger.debug(f"Cache deleted: {key}")
                return True
            return False
    
    def clear_all(self) -> int:
        """
        Clear all cache entries
        
        Returns:
            Number of entries cleared
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            logger.info(f"Cache cleared: {count} entries removed")
            return count
    
    def clear_pattern(self, pattern: str) -> int:
        """
        Clear cache entries matching pattern
        
        Args:
            pattern: String pattern to match
            
        Returns:
            Number of entries cleared
        """
        with self._lock:
            keys_to_delete = [k for k in self._cache.keys() if pattern in k]
            for key in keys_to_delete:
                del self._cache[key]
            
            logger.info(f"Cache pattern cleared: {pattern} ({len(keys_to_delete)} entries)")
            return len(keys_to_delete)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics
        
        Returns:
            Dictionary with cache stats
        """
        with self._lock:
            total_entries = len(self._cache)
            expired_entries = sum(
                1 for entry in self._cache.values()
                if datetime.utcnow() > entry["expires_at"]
            )
            
            return {
                "total_entries": total_entries,
                "active_entries": total_entries - expired_entries,
                "expired_entries": expired_entries
            }
    
    def is_healthy(self) -> bool:
        """Check if cache service is healthy"""
        return True  # In-memory cache is always healthy


# ============================================================================
# AZURE REDIS CACHE IMPLEMENTATION (FOR PRODUCTION)
# ============================================================================

class RedisCacheService:
    """
    Azure Redis Cache implementation
    Use this for production to share cache across multiple instances
    """
    
    def __init__(self, redis_host: str, redis_port: int = 6380, redis_password: str = None):
        """
        Initialize Redis cache
        
        Args:
            redis_host: Redis host (e.g., your-cache.redis.cache.windows.net)
            redis_port: Redis port (default: 6380 for SSL)
            redis_password: Redis access key
        """
        try:
            import redis
            
            self.redis_client = redis.Redis(
                host=redis_host,
                port=redis_port,
                password=redis_password,
                ssl=True,
                decode_responses=True
            )
            
            # Test connection
            self.redis_client.ping()
            logger.info(f"✅ Redis cache connected to {redis_host}")
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to Redis: {e}")
            raise
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from Redis cache"""
        try:
            value = self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """Set value in Redis cache with TTL"""
        try:
            self.redis_client.setex(
                key,
                ttl,
                json.dumps(value, default=str)
            )
        except Exception as e:
            logger.error(f"Redis set error: {e}")
    
    def delete(self, key: str) -> bool:
        """Delete key from Redis"""
        try:
            return bool(self.redis_client.delete(key))
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False
    
    def clear_all(self) -> int:
        """Clear all keys (use with caution!)"""
        try:
            return self.redis_client.flushdb()
        except Exception as e:
            logger.error(f"Redis flush error: {e}")
            return 0
    
    def is_healthy(self) -> bool:
        """Check Redis connection health"""
        try:
            return self.redis_client.ping()
        except:
            return False
