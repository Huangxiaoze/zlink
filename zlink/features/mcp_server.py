from __future__ import annotations

import json
import logging
import threading
import time
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP, Image
from mcp.types import ImageContent, TextContent
from pydantic import Field

from .. import PROTOCOL_VERSION
from ..core.config import NetConfig
from ..core.net import connect_to, read_json_frame
from ..core.protocol import MsgType, ProtocolError, decode_json, pack_json, unpack_frame_message

log = logging.getLogger(__name__)

Coordinate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Button = Literal["left", "middle", "right"]
KeyName = Annotated[str, Field(min_length=1, max_length=16)]
Monitor = Annotated[int, Field(ge=0)]


def connect_host(net: NetConfig, role: str):
    conn = connect_to(net.host, net.port, net.connect_timeout_s, net.recv_buffer)
    handshake_expired = threading.Event()

    def expire_handshake() -> None:
        handshake_expired.set()
        conn.close()

    timer = threading.Timer(net.connect_timeout_s, expire_handshake)
    timer.daemon = True
    timer.start()
    try:
        hello = {"role": role, "version": PROTOCOL_VERSION, "password": net.password}
        if role == "client":
            hello["quality"] = {"max_fps": 5, "jpeg_quality": 80, "scale": 1.0}
        if role == "status":
            hello.update(role="probe", desktop_status=True)
        conn.send_json(MsgType.HELLO, hello)
        _, ack = read_json_frame(conn, MsgType.HELLO_ACK)
        return conn, ack
    except BaseException as exc:
        conn.close()
        if isinstance(exc, OSError) and handshake_expired.is_set():
            raise TimeoutError("Timed out waiting for the ZLink handshake") from exc
        raise
    finally:
        timer.cancel()


class DesktopSession:
    def __init__(self, net: NetConfig) -> None:
        self.net = net
        self.conn, ack = connect_host(net, "client")
        if not ack.get("ok"):
            self.conn.close()
            raise ConnectionError(f"ZLink rejected the desktop connection: {ack.get('reason', 'unknown')}")
        self.input_allowed = bool(ack.get("input_allowed", True))
        self.features = set(ack.get("features") or [])
        self.monitors = ack.get("monitors") or [{
            "width": ack.get("screen_w"), "height": ack.get("screen_h"),
        }]
        self.latest_frame: tuple[dict, bytes] | None = None
        self.last_frame_at: float | None = None
        self.selected_monitor = 0
        self.changed = threading.Condition()
        self.capture_lock = threading.Lock()
        self.request_lock = threading.Lock()
        self.request_id = 0
        self.reply: dict | None = None
        self.stopped = threading.Event()
        self.end_reason = "ZLink desktop session closed"

        threading.Thread(target=self._receive, name="mcp-desktop-recv", daemon=True).start()
        threading.Thread(target=self._heartbeat, name="mcp-desktop-heartbeat", daemon=True).start()

    def close(self) -> None:
        self.stopped.set()
        self.conn.close()
        with self.changed:
            self.changed.notify_all()

    def _receive(self) -> None:
        try:
            while not self.stopped.is_set():
                frame = self.conn.recv_frame(self.stopped)
                if frame.type == MsgType.FRAME:
                    meta, jpeg = unpack_frame_message(frame.payload)
                    with self.changed:
                        self.latest_frame = (meta, jpeg)
                        self.last_frame_at = time.time()
                        self.changed.notify_all()
                elif frame.type == MsgType.SESSION:
                    reply = decode_json(frame.payload)
                    with self.changed:
                        if reply.get("op") == "desktop_result" and reply.get("id") == self.request_id:
                            self.reply = reply
                            self.changed.notify_all()
                elif frame.type == MsgType.BYE:
                    self.end_reason = f"ZLink ended the desktop session: {decode_json(frame.payload).get('reason', 'unknown')}"
                    break
        except (OSError, ProtocolError) as exc:
            if not self.stopped.is_set():
                log.debug("ZLink desktop receive ended: %s", exc)
        finally:
            self.close()

    def _heartbeat(self) -> None:
        try:
            while not self.stopped.wait(self.net.heartbeat_interval_s):
                if time.monotonic() - self.conn.last_rx > self.net.heartbeat_timeout_s:
                    self.end_reason = "ZLink stopped sending desktop data"
                    break
                self.conn.send_heartbeat()
        except OSError as exc:
            if not self.stopped.is_set():
                log.debug("ZLink desktop heartbeat ended: %s", exc)
        finally:
            self.close()

    def check_monitor(self, monitor: int) -> None:
        if not 0 <= monitor < len(self.monitors):
            raise ValueError("Unknown monitor index. Call list_monitors to find valid indices")
        if monitor != 0 and "session_tools" not in self.features:
            raise RuntimeError("The ZLink host does not support monitor selection")

    def screenshot(self, monitor: int) -> list[TextContent | ImageContent]:
        self.check_monitor(monitor)
        with self.capture_lock, self.changed:
            if monitor != self.selected_monitor:
                self.conn.send_json(MsgType.SESSION, {"op": "monitor", "index": monitor})
                self.selected_monitor = monitor
                self.latest_frame = None
            if not self.changed.wait_for(
                lambda: self.stopped.is_set() or (
                    self.latest_frame is not None and self.latest_frame[0].get("monitor", 0) == monitor
                ), self.net.connect_timeout_s,
            ):
                raise TimeoutError(f"No screenshot received for monitor {monitor}")
            if self.stopped.is_set():
                raise ConnectionError(self.end_reason)
            assert self.latest_frame is not None
            meta, jpeg = self.latest_frame
        return [
            Image(data=jpeg, format="jpeg").to_image_content(),
            TextContent(type="text", text=json.dumps({
                "monitor": monitor, "width": meta.get("w"), "height": meta.get("h"),
            })),
        ]

    def request(self, feature: str, op: str, **data) -> dict:
        if not self.input_allowed:
            raise PermissionError("The ZLink host disabled keyboard and mouse input")
        if feature not in self.features:
            raise RuntimeError(f"{op} is unavailable on this ZLink host or disabled in its settings")
        with self.request_lock, self.changed:
            self.request_id += 1
            self.reply = None
            self.conn.send_json(MsgType.SESSION, {"op": op, "id": self.request_id, **data})
            if not self.changed.wait_for(
                lambda: self.reply is not None or self.stopped.is_set(), self.net.connect_timeout_s,
            ):
                raise TimeoutError(f"No reply to {op}. The action may have been applied")
            if self.reply is None:
                raise ConnectionError(self.end_reason)
            if not self.reply.get("ok"):
                raise RuntimeError(self.reply.get("error", "The host rejected the request"))
            return self.reply["result"]

    def send_input(self, kind: MsgType, events: list[dict], monitor: int = 0) -> str:
        if not self.input_allowed:
            raise PermissionError("The ZLink host disabled keyboard and mouse input")
        if kind == MsgType.MOUSE:
            self.check_monitor(monitor)
            events = [{**event, "monitor": monitor} for event in events]
        try:
            self.conn.send_raw(b"".join(pack_json(kind, event) for event in events))
        except OSError:
            self.close()
            raise
        return "Sent to ZLink"


def run_mcp(net: NetConfig) -> None:
    server = FastMCP(
        "ZLink Desktop",
        instructions="Control the configured ZLink desktop. Mouse coordinates are normalized to the screenshot.",
    )
    desktop: DesktopSession | None = None
    desktop_lock = threading.Lock()

    def session() -> DesktopSession:
        nonlocal desktop
        with desktop_lock:
            if desktop is None or desktop.stopped.is_set():
                desktop = DesktopSession(net)
            return desktop

    @server.tool()
    def desktop_status() -> dict:
        """Check host availability, desktop occupancy, input permissions, and the latest frame time."""
        with desktop_lock:
            current = desktop
            if current is not None and not current.stopped.is_set():
                return {
                    "connected": True, "ready": current.last_frame_at is not None, "busy": False,
                    "input_allowed": current.input_allowed, "last_frame_at": current.last_frame_at,
                    "paste_allowed": "paste_text" in current.features,
                }
        try:
            conn, ack = connect_host(net, "status")
        except (OSError, ProtocolError) as exc:
            return {"connected": False, "error": str(exc)}
        try:
            if ack.get("mode") == "status":
                return {"connected": False, **{
                    key: ack.get(key)
                    for key in ("ready", "busy", "input_allowed", "paste_allowed", "last_frame_at")
                }}
            reason = ack.get("reason", "unknown")
            if reason == "probe":
                reason = "status_unsupported"
            return {"connected": False, "reason": reason}
        finally:
            conn.close()

    @server.tool()
    def list_monitors() -> dict:
        """List remote monitor indices, dimensions, and desktop positions."""
        current = session()
        return {"selected_monitor": current.selected_monitor, "monitors": [
            {**item, "monitor": index} for index, item in enumerate(current.monitors)
        ]}

    @server.tool(structured_output=False)
    def screenshot(monitor: Monitor = 0) -> list[TextContent | ImageContent]:
        """Capture a JPEG and its monitor index and dimensions. Monitor 0 is the default."""
        return session().screenshot(monitor)

    @server.tool()
    def mouse_move(x: Coordinate, y: Coordinate, monitor: Monitor = 0) -> str:
        """Move the pointer on the screenshot. (0, 0) is top-left and (1, 1) is bottom-right."""
        return session().send_input(MsgType.MOUSE, [{"action": "move", "x": x, "y": y}], monitor)

    @server.tool()
    def mouse_click(
        x: Coordinate, y: Coordinate, button: Button = "left", clicks: Literal[1, 2] = 1,
        monitor: Monitor = 0,
    ) -> str:
        """Click a normalized screenshot position once or twice."""
        return session().send_input(MsgType.MOUSE, [
            {"action": "click", "x": x, "y": y, "button": button, "clicks": clicks},
        ], monitor)

    @server.tool()
    def mouse_drag(
        from_x: Coordinate, from_y: Coordinate, to_x: Coordinate, to_y: Coordinate,
        button: Button = "left", monitor: Monitor = 0,
    ) -> str:
        """Drag between two normalized positions on the screenshot."""
        return session().send_input(MsgType.MOUSE, [
            {"action": "down", "x": from_x, "y": from_y, "button": button},
            {"action": "move", "x": to_x, "y": to_y},
            {"action": "up", "x": to_x, "y": to_y, "button": button},
        ], monitor)

    @server.tool()
    def mouse_scroll(
        x: Coordinate, y: Coordinate, dy: Annotated[int, Field(ge=-30, le=30)],
        dx: Annotated[int, Field(ge=-30, le=30)] = 0, monitor: Monitor = 0,
    ) -> str:
        """Move to a normalized screenshot position and scroll. Positive dy scrolls up."""
        return session().send_input(MsgType.MOUSE, [
            {"action": "move", "x": x, "y": y},
            {"action": "scroll", "dx": dx, "dy": dy},
        ], monitor)

    @server.tool()
    def key_press(key: KeyName, modifiers: list[Literal["ctrl", "alt", "shift", "cmd"]] | None = None) -> str:
        """Press and release a key with optional modifiers, e.g. key='a', modifiers=['ctrl']."""
        key = key.lower()
        if len(key) != 1 and key not in {
            "enter", "tab", "space", "backspace", "esc", "up", "down", "left", "right",
            "home", "end", "pageup", "pagedown", "delete", "insert",
            "ctrl", "alt", "shift", "cmd", *(f"f{i}" for i in range(1, 13)),
        }:
            raise ValueError("Unsupported key name")
        keys = list(dict.fromkeys([*(modifiers or []), key]))
        return session().send_input(MsgType.KEY, [
            *({"action": "down", "key": name} for name in keys),
            *({"action": "up", "key": name} for name in reversed(keys)),
        ])

    @server.tool()
    def type_text(text: Annotated[str, Field(min_length=1, max_length=2000)]) -> str:
        """Type text into the focused control. Character support depends on the remote OS."""
        return session().send_input(MsgType.KEY, [{"action": "type", "key": text}])

    @server.tool()
    def paste_text(text: Annotated[str, Field(min_length=1, max_length=65536)]) -> dict:
        """Replace the host clipboard with text and paste it into the focused control."""
        return session().request("paste_text", "paste_text", text=text)

    @server.tool()
    def list_windows() -> dict:
        """List visible Windows host windows with title, app, ID, and focus state."""
        return session().request("window_control", "list_windows")

    @server.tool()
    def focus_window(
        window_id: Annotated[str, Field(min_length=1, max_length=32)] | None = None,
        query: Annotated[str, Field(min_length=1, max_length=1024)] | None = None,
    ) -> dict:
        """Focus an existing Windows host window by ID or a unique title or app name match."""
        if (window_id is None) == (query is None):
            raise ValueError("Provide either window_id or query")
        return session().request("window_control", "focus_window", window_id=window_id, query=query)

    @server.tool()
    def disconnect() -> str:
        """Release the ZLink desktop session so another viewer can connect."""
        nonlocal desktop
        with desktop_lock:
            if desktop is not None:
                desktop.close()
                desktop = None
        return "Desktop session closed"

    try:
        server.run(transport="stdio")
    finally:
        disconnect()
