from __future__ import annotations

import ctypes
from ctypes import wintypes
from ntpath import basename


def list_windows() -> list[dict]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    foreground = user32.GetForegroundWindow()
    windows = []

    @callback_type
    def collect(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = ctypes.create_unicode_buffer(1024)
        if not user32.GetWindowTextW(hwnd, title, len(title)):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        executable = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(executable))
        handle = kernel32.OpenProcess(0x1000, False, pid.value)
        if handle:
            try:
                kernel32.QueryFullProcessImageNameW(handle, 0, executable, ctypes.byref(size))
            finally:
                kernel32.CloseHandle(handle)
        windows.append({
            "id": str(hwnd), "title": title.value,
            "app": basename(executable.value), "focused": hwnd == foreground,
        })
        return True

    if not user32.EnumWindows(collect, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return windows


def focus_window(window_id: str | None, query: str | None) -> dict:
    windows = list_windows()
    if window_id is not None:
        matches = [window for window in windows if window["id"] == window_id]
    else:
        needle = (query or "").strip().casefold()
        if not needle:
            raise ValueError("Provide a window ID or a title or application name")
        matches = [
            window for window in windows
            if needle in window["title"].casefold() or needle in window["app"].casefold()
        ]
    if len(matches) != 1:
        raise ValueError("Window not found" if not matches else "Multiple windows match. Use a window ID")

    window = matches[0]
    hwnd = int(window["id"])
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    if user32.IsIconic(hwnd):
        user32.ShowWindowAsync(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("Windows did not allow this window to take focus")
    return {**window, "focused": True}
