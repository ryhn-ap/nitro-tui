"""Systemd service installation and removal helpers for nitro-tui."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .constants import INSTALLED_BIN_PATH, SYSTEMD_SERVICE_NAME, SYSTEMD_SERVICE_PATH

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


def _run_systemctl(*args: str) -> tuple[bool, str]:
    """Run systemctl with the given arguments and return (success, stderr_or_stdout)."""
    try:
        proc = subprocess.run(
            ["systemctl", *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return False, f"Failed to execute systemctl: {exc}"

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        return False, f"systemctl {' '.join(args)} failed: {detail}"
    return True, proc.stdout.strip()


def install_service(service_path: Path = SYSTEMD_SERVICE_PATH) -> tuple[bool, str]:
    """Write nitro-tui.service, reload systemd, and enable the unit."""
    try:
        service_path.parent.mkdir(parents=True, exist_ok=True)
        service_path.write_text(SERVICE_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        return False, f"Failed to write {service_path}: {exc}"

    ok, detail = _run_systemctl("daemon-reload")
    if not ok:
        return False, detail

    ok, detail = _run_systemctl("enable", SYSTEMD_SERVICE_NAME)
    if not ok:
        return False, detail

    return True, f"Installed and enabled {service_path}"


def uninstall_service(service_path: Path = SYSTEMD_SERVICE_PATH) -> tuple[bool, str]:
    """Disable nitro-tui.service, remove unit file, and reload systemd."""
    if service_path.exists():
        _run_systemctl("disable", SYSTEMD_SERVICE_NAME)
        try:
            service_path.unlink()
        except OSError as exc:
            return False, f"Failed to remove {service_path}: {exc}"

    ok, detail = _run_systemctl("daemon-reload")
    if not ok:
        return False, detail

    return True, f"Uninstalled {SYSTEMD_SERVICE_NAME}"
