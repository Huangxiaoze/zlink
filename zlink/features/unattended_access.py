"""LAN wake-up and handing authenticated login to the platform RDP client."""

from __future__ import annotations

import ipaddress
import os
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path


RDP_DEFAULT_PORT = 3389
WAKE_TIMEOUT_S = 60.0


def normalize_mac(value: str) -> str:
    compact = value.strip().replace(":", "").replace("-", "")
    if not re.fullmatch(r"[0-9a-fA-F]{12}", compact):
        raise ValueError("invalid MAC address")
    mac = bytes.fromhex(compact)
    if mac[0] & 1 or not any(mac):
        raise ValueError("MAC address must identify a single network card")
    return ":".join(f"{part:02X}" for part in mac)


def send_wake_packet(mac_address: str) -> None:
    mac = bytes.fromhex(normalize_mac(mac_address).replace(":", ""))
    packet = b"\xff" * 6 + mac * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, ("255.255.255.255", 9))


def wait_for_service(host: str, port: int, stop: threading.Event) -> bool:
    """Wait for TCP reachability without depending on the desktop app."""
    deadline = time.monotonic() + WAKE_TIMEOUT_S
    while not stop.is_set():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            with socket.create_connection((host, port), timeout=min(0.8, remaining)):
                return True
        except OSError:
            stop.wait(min(1.5, max(0.0, deadline - time.monotonic())))
    return False


def rdp_command(host: str, port: int) -> tuple[str, list[str]] | None:
    host = host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if ":" in host:
        host = f"[{ipaddress.IPv6Address(host)}]"
    elif not re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9._-]*[A-Za-z0-9_.])?", host):
        raise ValueError("invalid RDP hostname")
    if not 1 <= port <= 65535:
        raise ValueError("invalid RDP port")
    destination = f"{host}:{port}"
    if sys.platform == "win32":
        client = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "mstsc.exe"
        if client.is_file():
            return str(client), ["/v:" + destination, "/prompt"]
    elif sys.platform.startswith("linux"):
        client = shutil.which("xfreerdp3") or shutil.which("xfreerdp")
        if client:
            return client, ["/v:" + destination]
    return None
