"""Response cache with TTL."""

import time
import hashlib
import json
from collections import OrderedDict
from typing import Optional

class ResponseCache:
    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        self.max_size = max_size
        self.ttl = ttl
        self._cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()
    
    def _key(self, messages: list, model: str, **kwargs) -> str:
        """Generate cache key from request parameters."""
        data = json.dumps({"messages": messages, "model": model, **kwargs}, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()
    
    def get(self, messages: list, model: str, **kwargs) -> Optional[dict]:
        """Get cached response."""
        key = self._key(messages, model, **kwargs)
        if key in self._cache:
            ts, response = self._cache[key]
            if time.time() - ts < self.ttl:
                self._cache.move_to_end(key)
                return response
            else:
                del self._cache[key]
        return None
    
    def set(self, messages: list, model: str, response: dict, **kwargs):
        """Cache response."""
        key = self._key(messages, model, **kwargs)
        self._cache[key] = (time.time(), response)
        self._cache.move_to_end(key)
        
        # Evict oldest
        while len(self._cache) > self.max_size:
            self._cache.popitem(last=False)
    
    def clear(self):
        """Clear cache."""
        self._cache.clear()
    
    @property
    def size(self) -> int:
        return len(self._cache)
