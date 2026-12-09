from __future__ import annotations

import argparse
import logging
import os
import sys

from zlink.core.config import DEFAULT_PORT, NetConfig


def add_mcp_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", required=True, help="ZLink host IP / hostname")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"ZLink host port (default: {DEFAULT_PORT})")


def run(args: argparse.Namespace) -> int:
    if not 1 <= args.port <= 65535:
        logging.error("MCP host port must be between 1 and 65535")
        return 2
    if sys.version_info < (3, 10):
        logging.error("MCP requires Python 3.10 or newer")
        return 2
    try:
        from zlink.features.mcp_server import run_mcp
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        logging.error("Install MCP dependencies with pip install -r requirements-mcp.txt")
        return 2
    run_mcp(NetConfig(
        host=args.host, port=args.port, password=os.environ.get("ZLINK_MCP_PASSWORD", ""),
    ))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="zlink-mcp", description="Serve ZLink desktop tools over MCP stdio")
    add_mcp_arguments(parser)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
