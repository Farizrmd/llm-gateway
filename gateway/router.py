"""Provider router with fallback chains."""

import json
import time
import urllib.request
import urllib.error
import logging
from typing import Optional
from .config import ProviderConfig, GatewayConfig

logger = logging.getLogger("llm-gateway")

class CostTracker:
    """Track API costs per provider."""
    
    PRICING = {
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "gpt-4-turbo": {"input": 10.00, "output": 30.00},
        "claude-3-5-sonnet-20241022": {"input": 3.00, "output": 15.00},
        "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
    }
    
    def __init__(self):
        self.usage: dict[str, dict] = {}
    
    def track(self, provider: str, model: str, input_tokens: int, output_tokens: int):
        """Track usage."""
        if provider not in self.usage:
            self.usage[provider] = {"requests": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0}
        
        self.usage[provider]["requests"] += 1
        self.usage[provider]["input_tokens"] += input_tokens
        self.usage[provider]["output_tokens"] += output_tokens
        
        # Calculate cost
        pricing = self.PRICING.get(model, {"input": 0, "output": 0})
        cost = (input_tokens * pricing["input"] + output_tokens * pricing["output"]) / 1_000_000
        self.usage[provider]["cost"] += cost
    
    def get_stats(self) -> dict:
        return self.usage.copy()

class ProviderRouter:
    """Route requests to providers with fallback."""
    
    def __init__(self, config: GatewayConfig):
        self.config = config
        self.cost_tracker = CostTracker()
        self._providers = {name: prov for name, prov in config.providers.items() if prov.enabled}
    
    def _resolve_model(self, requested_model: str) -> tuple[str, ProviderConfig, str]:
        """Resolve model to provider and actual model name."""
        if "/" in requested_model:
            # Explicit provider: "openai/gpt-4o"
            provider_name, model = requested_model.split("/", 1)
            if provider_name in self._providers:
                return provider_name, self._providers[provider_name], model
        
        # Find provider by model
        for name, prov in self._providers.items():
            if prov.default_model == requested_model or requested_model in prov.default_model:
                return name, prov, requested_model
        
        # Fallback to default
        if self.config.default_provider in self._providers:
            prov = self._providers[self.config.default_provider]
            model = requested_model or prov.default_model
            return self.config.default_provider, prov, model
        
        # Use first available
        name, prov = next(iter(self._providers.items()))
        return name, prov, requested_model or prov.default_model
    
    def _get_providers_by_priority(self, exclude: str = "") -> list[tuple[str, ProviderConfig]]:
        """Get providers sorted by priority."""
        providers = [(n, p) for n, p in self._providers.items() if n != exclude and p.enabled]
        return sorted(providers, key=lambda x: x[1].priority)
    
    async def chat(self, messages: list, model: str = "", stream: bool = False, **kwargs) -> dict:
        """Route chat request with fallback."""
        requested_model = model or self.config.default_model
        primary_name, primary_provider, resolved_model = self._resolve_model(requested_model)
        
        # Try primary provider
        providers_to_try = [(primary_name, primary_provider)]
        providers_to_try.extend(self._get_providers_by_priority(exclude=primary_name))
        
        last_error = None
        for provider_name, provider in providers_to_try:
            try:
                result = self._call_provider(provider, resolved_model, messages, **kwargs)
                
                # Track cost
                usage = result.get("usage", {})
                self.cost_tracker.track(
                    provider_name, resolved_model,
                    usage.get("prompt_tokens", 0),
                    usage.get("completion_tokens", 0)
                )
                
                # Add metadata
                result["_gateway"] = {
                    "provider": provider_name,
                    "model": resolved_model,
                    "cached": False
                }
                
                return result
                
            except Exception as e:
                last_error = e
                logger.warning(f"Provider {provider_name} failed: {e}")
                continue
        
        raise Exception(f"All providers failed. Last error: {last_error}")
    
    def _call_provider(self, provider: ProviderConfig, model: str, messages: list, **kwargs) -> dict:
        """Call a specific provider."""
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {provider.api_key}",
            **provider.headers
        }
        
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": kwargs.get("max_tokens", 2000),
            "temperature": kwargs.get("temperature", 0.7),
        }
        
        # Anthropic uses different format
        if provider.name == "anthropic":
            payload["anthropic-version"] = "2023-06-01"
            headers["x-api-key"] = provider.api_key
            headers["anthropic-version"] = "2023-06-01"
            # Convert to Anthropic format
            system = ""
            anthropic_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system = msg["content"]
                else:
                    anthropic_messages.append(msg)
            payload = {
                "model": model,
                "messages": anthropic_messages,
                "max_tokens": kwargs.get("max_tokens", 2000),
                "system": system
            }
        
        data = json.dumps(payload).encode()
        url = f"{provider.api_base}/chat/completions"
        
        req = urllib.request.Request(url, data=data, headers=headers)
        
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())
