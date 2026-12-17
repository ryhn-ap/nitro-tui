"""Best-effort desktop OSD notification via notify-send on AC power changes."""

from __future__ import annotations

import os
import pwd
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sysfs import LinuwuDriver

RUNTIME_BASE = Path("/run/user")
OSD_TIMEOUT_MS = 5000
OSD_SYNC_HINT = "string:x-canonical-private-synchronous:nitro-tui-power"


def find_active_dbus_session(
    runtime_base: Path = RUNTIME_BASE,
) -> tuple[int, int, dict[str, str]] | None:
    """Locate an active non-root user D-Bus session for desktop notifications."""
    if not runtime_base.is_dir():
        return None

    try:
        entries = sorted(runtime_base.iterdir())
    except OSError:
        return None

    for entry in entries:
        if not entry.is_dir() or not entry.name.isdigit():
            continue
        uid = int(entry.name)
        if uid < 1000:
            continue

        bus_socket = entry / "bus"
        if not bus_socket.exists():
            continue

        try:
            pw = pwd.getpwuid(uid)
        except KeyError:
            continue

        env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": pw.pw_dir,
            "USER": pw.pw_name,
            "XDG_RUNTIME_DIR": str(entry),
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={bus_socket}",
        }
        return uid, pw.pw_gid, env

    return None


def format_power_osd(driver: LinuwuDriver) -> tuple[str, str]:
    """Build concise OSD title and body strings from current hardware state."""
    ac_online = driver.read_node("ac_online")
    title = "⚡ AC Plugged In" if ac_online == "1" else "🔋 On Battery"
    profile = driver.read_or_na("platform_profile")
    body = f"Profile: {profile}"
    return title, body


def send_power_osd(
    driver: LinuwuDriver,
    runtime_base: Path = RUNTIME_BASE,
) -> bool:
    """Send a non-blocking desktop OSD notification; return True if dispatched."""
    notify_bin = shutil.which("notify-send")
    if not notify_bin:
        return False

    session = find_active_dbus_session(runtime_base=runtime_base)
    if session is None:
        return False

    uid, gid, env = session
    title, body = format_power_osd(driver)
    cmd = [
        notify_bin,
        "-a",
        "nitro-tui",
        "-t",
        str(OSD_TIMEOUT_MS),
        "-h",
        OSD_SYNC_HINT,
        title,
        body,
    ]

    run_kwargs: dict[str, object] = {
        "env": env,
        "capture_output": True,
        "timeout": 2,
        "check": False,
    }
    if os.geteuid() == 0:
        run_kwargs["user"] = uid
        run_kwargs["group"] = gid

    try:
        proc = subprocess.run(cmd, **run_kwargs)
    except (OSError, subprocess.SubprocessError):
        return False

    return proc.returncode == 0
