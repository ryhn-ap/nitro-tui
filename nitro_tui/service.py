"""Systemd service installation and removal helpers for nitro-tui."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .constants import (
    SYSTEMD_SERVICE_NAME,
    SYSTEMD_SERVICE_PATH,
    UDEV_RULE_NAME,
    UDEV_RULE_PATH,
)

ASSET_ROOT = Path(__file__).resolve().parent.parent
SERVICE_SOURCE_PATH = ASSET_ROOT / "systemd" / SYSTEMD_SERVICE_NAME
UDEV_RULE_SOURCE_PATH = ASSET_ROOT / "udev" / UDEV_RULE_NAME


def _run_command(*cmd: str) -> tuple[bool, str]:
    """Run a system command and return (success, stderr_or_stdout)."""
    try:
        proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return False, f"Failed to execute {cmd[0]}: {exc}"

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        return False, f"{' '.join(cmd)} failed: {detail}"
    return True, proc.stdout.strip()


def _copy_asset(source: Path, dest: Path) -> tuple[bool, str]:
    """Read an asset file and write it to the target system path."""
    try:
        content = source.read_text(encoding="utf-8")
    except OSError as exc:
        return False, f"Failed to read {source}: {exc}"

    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    except OSError as exc:
        return False, f"Failed to write {dest}: {exc}"

    return True, ""


def install_service(
    service_path: Path = SYSTEMD_SERVICE_PATH,
    udev_rule_path: Path = UDEV_RULE_PATH,
) -> tuple[bool, str]:
    """Write nitro-tui.service and udev power rule, then reload systemd and udev."""
    ok, detail = _copy_asset(SERVICE_SOURCE_PATH, service_path)
    if not ok:
        return False, detail

    ok, detail = _copy_asset(UDEV_RULE_SOURCE_PATH, udev_rule_path)
    if not ok:
        return False, detail

    ok, detail = _run_command("systemctl", "daemon-reload")
    if not ok:
        return False, detail

    ok, detail = _run_command("systemctl", "enable", SYSTEMD_SERVICE_NAME)
    if not ok:
        return False, detail

    ok, detail = _run_command("udevadm", "control", "--reload-rules")
    if not ok:
        return False, detail

    return True, f"Installed and enabled {service_path} and {udev_rule_path}"


def uninstall_service(
    service_path: Path = SYSTEMD_SERVICE_PATH,
    udev_rule_path: Path = UDEV_RULE_PATH,
) -> tuple[bool, str]:
    """Disable nitro-tui.service, remove unit and udev rule files, and reload."""
    if service_path.exists():
        _run_command("systemctl", "disable", SYSTEMD_SERVICE_NAME)
        try:
            service_path.unlink()
        except OSError as exc:
            return False, f"Failed to remove {service_path}: {exc}"

    udev_removed = False
    if udev_rule_path.exists():
        try:
            udev_rule_path.unlink()
            udev_removed = True
        except OSError as exc:
            return False, f"Failed to remove {udev_rule_path}: {exc}"

    ok, detail = _run_command("systemctl", "daemon-reload")
    if not ok:
        return False, detail

    if udev_removed:
        ok, detail = _run_command("udevadm", "control", "--reload-rules")
        if not ok:
            return False, detail

    return True, f"Uninstalled {SYSTEMD_SERVICE_NAME}"
