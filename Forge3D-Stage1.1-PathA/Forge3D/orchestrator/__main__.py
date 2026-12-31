"""CLI entrypoint: python3 -m orchestrator --provider mock|ollama|openrouter"""
from __future__ import annotations

import argparse
import os

from shared.config import APP_NAME, APP_VERSION, DEFAULT_HOST, DEFAULT_PORT, DEFAULT_TOKEN_BUDGET
from .planner import build_provider
from .server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} local AI orchestrator daemon")
    parser.add_argument("--host", default=os.getenv("FORGE3D_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, default=int(os.getenv("FORGE3D_PORT", str(DEFAULT_PORT))))
    parser.add_argument("--provider", choices=("mock", "ollama", "openrouter"),
                        default=os.getenv("FORGE3D_PROVIDER", "mock"))
    parser.add_argument("--token-budget", type=int,
                        default=int(os.getenv("FORGE3D_TOKEN_BUDGET", str(DEFAULT_TOKEN_BUDGET))))
    args = parser.parse_args()

    provider = build_provider(args.provider)
    server = create_server(args.host, args.port, provider=provider, token_budget=args.token_budget)
    print(f"{APP_NAME} v{APP_VERSION} daemon listening on http://{args.host}:{args.port} (provider={provider.name})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\nStopping {APP_NAME} daemon...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
