#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys

from zlink.mcp_cli import add_mcp_arguments


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="remote-desktop",
        description="Cross-platform remote desktop (Python). Host is controlled; client controls.",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="start GUI hidden to the system tray (also used by login autostart)",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("gui", help="launch device-manager GUI (default)")

    mcp = sub.add_parser("mcp", help="serve MCP tools for one ZLink desktop over stdio")
    add_mcp_arguments(mcp)

    host = sub.add_parser("host", help="run controlled endpoint")
    host.add_argument("--bind", default="0.0.0.0", help="listen address")
    host.add_argument("--password", default="", help="connection password (required for 0.0.0.0)")
    host.add_argument("--fps", type=float, default=30.0)
    host.add_argument("--quality", type=int, default=90, help="JPEG quality 55-95")
    host.add_argument("--scale", type=float, default=1.0, help="capture scale 0.6-1.0")
    host.add_argument(
        "--allow-no-password",
        action="store_true",
        help="allow binding without password (local testing only)",
    )

    client = sub.add_parser("client", help="run controller endpoint")
    client.add_argument("--host", required=True, help="host IP / hostname")
    client.add_argument("--password", default="")
    client.add_argument("--fps", type=float, default=30.0)
    client.add_argument("--quality", type=int, default=90)
    client.add_argument("--scale", type=float, default=1.0)
    client.add_argument("--no-reconnect", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s",
    )

    command = args.command or "gui"

    if command == "mcp":
        if getattr(sys, "frozen", False):
            logging.error("Use the standalone zlink-mcp executable for packaged Windows builds.")
            return 2
        from zlink.mcp_cli import run

        return run(args)

    if command == "gui":
        from zlink.ui.app_gui import run_app

        run_app(minimized=bool(args.minimized))
        return 0

    from zlink.session.client import RemoteClient
    from zlink.core.config import (
        DEFAULT_PORT,
        ClientConfig,
        HostConfig,
        NetConfig,
        StreamConfig,
    )
    from zlink.session.host import RemoteHost

    stream = StreamConfig(max_fps=args.fps, jpeg_quality=args.quality, scale=args.scale).clamp()

    if command == "host":
        net = NetConfig(host=args.bind, port=DEFAULT_PORT, password=args.password)
        cfg = HostConfig(net=net, stream=stream, bind_require_password=not args.allow_no_password)
        try:
            RemoteHost(cfg).run()
        except KeyboardInterrupt:
            logging.info("host interrupted")
        return 0

    if command == "client":
        net = NetConfig(host=args.host, port=DEFAULT_PORT, password=args.password)
        cfg = ClientConfig(net=net, stream=stream, reconnect=not args.no_reconnect)
        try:
            RemoteClient(cfg).run()
        except KeyboardInterrupt:
            logging.info("client interrupted")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
