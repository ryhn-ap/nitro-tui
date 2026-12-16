"""Systemd service installation and removal helpers for nitro-tui."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .constants import (
    INSTALLED_BIN_PATH,
    SYSTEMD_SERVICE_NAME,
    SYSTEMD_SERVICE_PATH,
    UDEV_RULE_PATH,
)

SERVICE_TEMPLATE = f"""[Unit]
Description=Apply persisted Acer Nitro TUI hardware settings
After=systemd-modules-load.service suspend.target hibernate.target hybrid-sleep.target
Wants=systemd-modules-load.service

[Service]
Type=oneshot
ExecStart={INSTALLED_BIN_PATH} --apply
RemainAfterExit=no

[Install]
WantedBy=multi-user.target suspend.target hibernate.target hybrid-sleep.target
"""

UDEV_RULE_TEMPLATE = (
    f'ACTION=="change", SUBSYSTEM=="power_supply", ATTR{{type}}=="Mains", '
    f'RUN+="{INSTALLED_BIN_PATH} --apply"\n'
)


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


def install_service(
    service_path: Path = SYSTEMD_SERVICE_PATH,
    udev_rule_path: Path = UDEV_RULE_PATH,
) -> tuple[bool, str]:
    """Write nitro-tui.service and udev power rule, then reload systemd and udev."""
    try:
        service_path.parent.mkdir(parents=True, exist_ok=True)
        service_path.write_text(SERVICE_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        return False, f"Failed to write {service_path}: {exc}"

    try:
        udev_rule_path.parent.mkdir(parents=True, exist_ok=True)
        udev_rule_path.write_text(UDEV_RULE_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        return False, f"Failed to write {udev_rule_path}: {exc}"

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
