"""Gateway configuration."""

import os
import yaml
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class ProviderConfig:
    name: str
    api_base: str
    api_key: str = ""
    default_model: str = ""
    priority: int = 10
    max_rpm: int = 60
    enabled: bool = True
    headers: dict = field(default_factory=dict)

@dataclass
class GatewayConfig:
    port: int = 8000
    host: str = "0.0.0.0"
    default_provider: str = ""
    default_model: str = ""
    cache_enabled: bool = True
    cache_ttl: int = 3600
    cache_max_size: int = 1000
    rate_limit_rpm: int = 100
    log_level: str = "info"
    api_keys: list = field(default_factory=list)
    providers: dict = field(default_factory=dict)
    
    @classmethod
    def load(cls, path: str = "config.yaml"):
        """Load config from YAML file or environment."""
        if os.path.exists(path):
            with open(path) as f:
                data = yaml.safe_load(f) or {}
            config = cls(**{k: v for k, v in data.items() if k != "providers"})
            for name, prov_data in data.get("providers", {}).items():
                config.providers[name] = ProviderConfig(name=name, **prov_data)
            return config
        
        # Fallback to env vars
        return cls.from_env()
    
    @classmethod
    def from_env(cls):
        """Create config from environment variables."""
        providers = {}
        
        # OpenAI
        if os.environ.get("OPENAI_API_KEY"):
            providers["openai"] = ProviderConfig(
                name="openai",
                api_base="https://api.openai.com/v1",
                api_key=os.environ["OPENAI_API_KEY"],
                default_model="gpt-4o-mini",
                priority=1
            )
        
        # Anthropic
        if os.environ.get("ANTHROPIC_API_KEY"):
            providers["anthropic"] = ProviderConfig(
                name="anthropic",
                api_base="https://api.anthropic.com/v1",
                api_key=os.environ["ANTHROPIC_API_KEY"],
                default_model="claude-3-5-sonnet-20241022",
                priority=2,
                headers={"anthropic-version": "2023-06-01"}
            )
        
        # Ollama
        ollama_base = os.environ.get("OLLAMA_BASE", "http://localhost:11434/v1")
        providers["ollama"] = ProviderConfig(
            name="ollama",
            api_base=ollama_base,
            api_key="ollama",
            default_model="llama3.2",
            priority=10
        )
        
        default = os.environ.get("DEFAULT_PROVIDER", "openai" if "openai" in providers else "ollama")
        
        return cls(
            port=int(os.environ.get("GATEWAY_PORT", "8000")),
            default_provider=default,
            default_model=os.environ.get("DEFAULT_MODEL", ""),
            providers=providers
        )
