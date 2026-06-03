"""HTTP server — OpenAI-compatible API."""

import json
import time
import asyncio
import logging
from aiohttp import web
from .config import GatewayConfig
from .cache import ResponseCache
from .router import ProviderRouter

logger = logging.getLogger("llm-gateway")

class GatewayServer:
    def __init__(self, config: GatewayConfig):
        self.config = config
        self.router = ProviderRouter(config)
        self.cache = ResponseCache(config.cache_max_size, config.cache_ttl) if config.cache_enabled else None
        self.request_count = 0
        self.start_time = time.time()
        self._rate_limits: dict[str, list[float]] = {}
    
    def _check_rate_limit(self, api_key: str) -> bool:
        """Check rate limit for API key."""
        now = time.time()
        if api_key not in self._rate_limits:
            self._rate_limits[api_key] = []
        
        # Clean old
        self._rate_limits[api_key] = [t for t in self._rate_limits[api_key] if now - t < 60]
        
        if len(self._rate_limits[api_key]) >= self.config.rate_limit_rpm:
            return False
        
        self._rate_limits[api_key].append(now)
        return True
    
    def _get_api_key(self, request: web.Request) -> str:
        """Extract API key from request."""
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:]
        return ""
    
    async def handle_chat(self, request: web.Request) -> web.Response:
        """Handle /v1/chat/completions."""
        api_key = self._get_api_key(request)
        
        # Rate limit
        if not self._check_rate_limit(api_key):
            return web.json_response(
                {"error": {"message": "Rate limit exceeded", "type": "rate_limit_error"}},
                status=429
            )
        
        try:
            body = await request.json()
        except Exception:
            return web.json_response(
                {"error": {"message": "Invalid JSON", "type": "invalid_request_error"}},
                status=400
            )
        
        messages = body.get("messages", [])
        model = body.get("model", "")
        stream = body.get("stream", False)
        
        self.request_count += 1
        
        # Check cache
        if self.cache and not stream:
            cached = self.cache.get(messages, model)
            if cached:
                cached["_gateway"]["cached"] = True
                return web.json_response(cached)
        
        try:
            result = await self.router.chat(messages, model=model, stream=stream, 
                                           max_tokens=body.get("max_tokens"),
                                           temperature=body.get("temperature"))
            
            # Cache result
            if self.cache and not stream:
                self.cache.set(messages, model, result)
            
            return web.json_response(result)
            
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return web.json_response(
                {"error": {"message": str(e), "type": "server_error"}},
                status=500
            )
    
    async def handle_models(self, request: web.Request) -> web.Response:
        """Handle /v1/models."""
        models = []
        for name, prov in self.config.providers.items():
            if prov.enabled:
                models.append({
                    "id": prov.default_model,
                    "object": "model",
                    "owned_by": name,
                    "created": int(time.time())
                })
        
        return web.json_response({"object": "list", "data": models})
    
    async def handle_stats(self, request: web.Request) -> web.Response:
        """Handle /stats — gateway statistics."""
        return web.json_response({
            "uptime_seconds": int(time.time() - self.start_time),
            "total_requests": self.request_count,
            "cache_size": self.cache.size if self.cache else 0,
            "providers": {
                name: {"enabled": prov.enabled, "priority": prov.priority}
                for name, prov in self.config.providers.items()
            },
            "cost": self.router.cost_tracker.get_stats()
        })
    
    async def handle_health(self, request: web.Request) -> web.Response:
        """Handle /health."""
        return web.json_response({"status": "ok", "version": "1.0.0"})
    
    def create_app(self) -> web.Application:
        """Create aiohttp application."""
        app = web.Application()
        app.router.add_post("/v1/chat/completions", self.handle_chat)
        app.router.add_get("/v1/models", self.handle_models)
        app.router.add_get("/stats", self.handle_stats)
        app.router.add_get("/health", self.handle_health)
        return app
