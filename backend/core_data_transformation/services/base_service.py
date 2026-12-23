from sqlalchemy.orm import Session
from typing import Dict, Any, Optional
import threading
from utils.logger import logger

class BaseService:
    """Base service class providing common functionality"""
    
    def __init__(self, db: Session):
        self.db = db
        self._cache = {}
        self._cache_lock = threading.Lock()
    
    def safe_commit(self):
        """Safely commit database changes with error handling"""
        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            logger.error(f"Database commit failed: {e}")
            raise e
    
    def clear_cache(self):
        """Clear service cache"""
        with self._cache_lock:
            self._cache.clear()
    
    def get_from_cache(self, key: str) -> Any:
        """Get value from cache"""
        with self._cache_lock:
            return self._cache.get(key)
    
    def set_in_cache(self, key: str, value: Any):
        """Set value in cache"""
        with self._cache_lock:
            self._cache[key] = value
    
    @property
    def _inserted_entities_cache(self) -> Dict[str, Any]:
        """Get or create inserted entities cache"""
        cache_key = "inserted_entities"
        cache = self.get_from_cache(cache_key)
        if cache is None:
            cache = {}
            self.set_in_cache(cache_key, cache)
        return cache