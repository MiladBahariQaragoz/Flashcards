"""
Foreground-window check for the study time tracker.

The browser control inside the desktop window reports document.hasFocus() as
false in situations where the window is plainly in front of the user, so the
tracker cannot rely on it alone. On Windows the operating system can answer the
question directly: whichever window is in the foreground belongs to some
process, and if that process is this one, the user is looking at the app.

Returns None wherever the platform cannot answer, which tells the frontend to
fall back to its own in-page signals.
"""

from __future__ import annotations

import os
import sys
from typing import Callable


def is_app_foreground(
    query: Callable[[], int | None] | None = None,
    self_pid: int | None = None,
) -> bool | None:
    """
    Report whether the foreground window belongs to this application.

    Args:
        query: Returns the process id owning the foreground window, 0 if no
            window is active, or None if unsupported. Defaults to the platform
            implementation.
        self_pid: This process's id. Defaults to the running process.

    Returns:
        True if the app is in front, False if another application is, or None
        when the answer is unknown.
    """
    getter = query or _foreground_pid
    try:
        pid = getter()
    except OSError:
        return None

    if not pid:  # None (unsupported) or 0 (no active window, e.g. lock screen)
        return None

    return pid == (self_pid if self_pid is not None else os.getpid())


def _foreground_pid() -> int | None:
    """Return the process id owning the foreground window, or None if unknown."""
    if not sys.platform.startswith("win"):
        return None

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return 0

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)
