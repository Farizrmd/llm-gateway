# 🌐 LLM Gateway

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](https://www.docker.com/)

> Self-hosted LLM API gateway. Unified OpenAI-compatible API with multi-provider routing, fallback chains, response caching, rate limiting, and cost tracking.

## ✨ Features

- 🔌 **Unified API** — OpenAI-compatible endpoint for all providers
- 🔄 **Multi-Provider Routing** — OpenAI, Anthropic, Ollama, custom
- ⚡ **Fallback Chains** — Auto-failover to next provider on error
- 💾 **Response Caching** — Reduce costs with TTL-based cache
- 🚦 **Rate Limiting** — Per-key rate limits
- 📊 **Cost Tracking** — Track usage per provider/model
- 🎯 **Model Aliases** — Route `gpt-4o` to any provider
- 🐳 **Docker Ready** — One-command deployment
- 📈 **Monitoring** — `/stats` and `/health` endpoints

## 🚀 Quick Start

### Docker (Recommended)
```bash
git clone https://github.com/Farizrmd/llm-gateway.git
cd llm-gateway

# Set API key
export OPENAI_API_KEY="sk-..."

# Start
docker compose up -d

# Test
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Hello!"}]}'
```

### Manual
```bash
git clone https://github.com/Farizrmd/llm-gateway.git
cd llm-gateway
pip install -r requirements.txt

export OPENAI_API_KEY="sk-..."
python main.py
```

## ⚙️ Configuration

Edit `config.yaml`:

```yaml
port: 8000
default_provider: openai
default_model: gpt-4o-mini

cache_enabled: true
cache_ttl: 3600

providers:
  openai:
    api_base: "https://api.openai.com/v1"
    api_key: "${OPENAI_API_KEY}"
    default_model: "gpt-4o-mini"
    priority: 1
  
  ollama:
    api_base: "http://localhost:11434/v1"
    api_key: "ollama"
    default_model: "llama3.2"
    priority: 10
    enabled: false
```

## 📡 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/chat/completions` | POST | Chat completion (OpenAI-compatible) |
| `/v1/models` | GET | List available models |
| `/stats` | GET | Gateway statistics |
| `/health` | GET | Health check |

## 🔌 Use as Drop-in Replacement

Replace OpenAI base URL in any tool:

```python
# Before
client = OpenAI(api_key="sk-...", base_url="https://api.openai.com/v1")

# After
client = OpenAI(api_key="any", base_url="http://localhost:8000/v1")
```

Works with: Cursor, Continue, Aider, LiteLLM, and any OpenAI-compatible tool.

## 📊 Cost Tracking

```bash
curl http://localhost:8000/stats
```

```json
{
  "uptime_seconds": 3600,
  "total_requests": 42,
  "cost": {
    "openai": {"requests": 30, "input_tokens": 15000, "output_tokens": 8000, "cost": 0.007}
  }
}
```

## 🤝 Contributing

1. Fork → Branch → Commit → PR

## 📄 License

MIT License - see [LICENSE](LICENSE)
