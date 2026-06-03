#!/usr/bin/env python3
"""LLM Gateway — main entry point."""

import sys
import logging
import asyncio
from aiohttp import web
from gateway.config import GatewayConfig
from gateway.server import GatewayServer

def main():
    """Start the gateway."""
    import argparse
    
    parser = argparse.ArgumentParser(description="LLM Gateway — Unified API for LLM providers")
    parser.add_argument("-c", "--config", default="config.yaml", help="Config file path")
    parser.add_argument("-p", "--port", type=int, help="Override port")
    parser.add_argument("--host", help="Override host")
    parser.add_argument("--log-level", default="info", help="Log level")
    args = parser.parse_args()
    
    # Setup logging
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
    )
    logger = logging.getLogger("llm-gateway")
    
    # Load config
    config = GatewayConfig.load(args.config)
    if args.port:
        config.port = args.port
    if args.host:
        config.host = args.host
    
    # Validate
    if not config.providers:
        logger.error("No providers configured! Set OPENAI_API_KEY or create config.yaml")
        sys.exit(1)
    
    # Start server
    server = GatewayServer(config)
    app = server.create_app()
    
    logger.info(f"🚀 LLM Gateway starting on {config.host}:{config.port}")
    logger.info(f"📡 Providers: {', '.join(config.providers.keys())}")
    logger.info(f"🤖 Default: {config.default_provider}/{config.default_model}")
    logger.info(f"💾 Cache: {'enabled' if config.cache_enabled else 'disabled'}")
    
    web.run_app(app, host=config.host, port=config.port, print=lambda x: logger.info(x))

if __name__ == "__main__":
    main()
