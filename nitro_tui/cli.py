"""CLI argument parsing, root privilege checks, and entry routing."""

from __future__ import annotations

import argparse
import os
import sys

from . import __app_name__, __version__
from .config import ConfigManager
from .constants import ICONS
from .osd import send_power_osd
from .service import install_service, uninstall_service
from .sysfs import LinuwuDriver
from .tui import NitroTUI


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for nitro-tui."""
    parser = argparse.ArgumentParser(
        prog=__app_name__,
        description="Lightweight TUI utility for Acer Nitro hardware via linuwu-sense.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{__app_name__} {__version__}",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Headless mode: apply persisted /etc/nitro-tui/config.json settings to sysfs.",
    )
    mode.add_argument(
        "--apply-power",
        action="store_true",
        help="Headless mode: re-apply persisted platform_profile and CPU EPP on power change.",
    )
    mode.add_argument(
        "--status",
        action="store_true",
        help="Print current hardware telemetry to stdout and exit (no root required).",
    )
    mode.add_argument(
        "--install-service",
        action="store_true",
        help="Install and enable /etc/systemd/system/nitro-tui.service.",
    )
    mode.add_argument(
        "--uninstall-service",
        action="store_true",
        help="Disable and remove /etc/systemd/system/nitro-tui.service.",
    )
    return parser


def _require_root_error(action: str) -> int:
    print(
        f"Error: root privileges required for {action}. Please run with sudo.",
        file=sys.stderr,
    )
    return 1


def _ensure_driver_loaded(driver: LinuwuDriver) -> bool:
    if driver.is_driver_loaded():
        return True
    print(
        "\n:: ERROR : linuwu_sense driver is inactive.\n"
        "   RUN   : sudo modprobe linuwu_sense\n",
        file=sys.stderr,
    )
    return False


def _print_status(driver: LinuwuDriver) -> int:
    t = driver.collect_telemetry()
    lines = [
        "╭─────────────────────────────────────────────╮",
        "│             ACER NITRO UTILITY              │",
        "╰─────────────────────────────────────────────╯",
        f"  {ICONS['fan_speed']}  Fan Speed           :  {t['fan_speed']}",
        f"  {ICONS['platform_profile']}  Power Profile       :  {t['platform_profile']}",
        f"  {ICONS['cpu_epp']}  CPU EPP Mode        :  {t['cpu_epp']}",
        "",
        f"  {ICONS['power_source']}  Power Source        :  {t['power_source']}",
        f"  {ICONS['battery_level']}  Battery Level       :  {t['battery_level']}",
        "",
        f"  {ICONS['battery_limiter']}  Battery Limiter     :  {t['battery_limiter']}",
        f"  {ICONS['usb_charging']}  USB Charging        :  {t['usb_charging']}",
        f"  {ICONS['backlight_timeout']}  Backlight Timeout   :  {t['backlight_timeout']}",
        f"  {ICONS['battery_calibration']}  Battery Calibration :  {t['battery_calibration']}",
    ]
    print("\n".join(lines))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Main CLI dispatcher."""
    parser = build_parser()
    args = parser.parse_args(argv)
    driver = LinuwuDriver()

    if args.status:
        return _print_status(driver)

    if args.install_service:
        if os.geteuid() != 0:
            return _require_root_error("--install-service")
        ok, msg = install_service()
        stream = sys.stdout if ok else sys.stderr
        print(msg, file=stream)
        return 0 if ok else 1

    if args.uninstall_service:
        if os.geteuid() != 0:
            return _require_root_error("--uninstall-service")
        ok, msg = uninstall_service()
        stream = sys.stdout if ok else sys.stderr
        print(msg, file=stream)
        return 0 if ok else 1

    if args.apply or args.apply_power:
        action = "--apply-power" if args.apply_power else "--apply"
        if os.geteuid() != 0:
            return _require_root_error(action)
        if not _ensure_driver_loaded(driver):
            return 1
        config = ConfigManager()
        keys = ("platform_profile",) if args.apply_power else None
        ok, messages = config.apply_persisted(driver, keys=keys)
        for line in messages:
            target = sys.stderr if line.startswith(("ERROR:", "WARN:")) else sys.stdout
            print(line, file=target)
        if args.apply_power:
            send_power_osd(driver)
        return 0 if ok else 1

    # Interactive TUI mode
    if os.geteuid() != 0:
        if sys.stdin.isatty():
            print(":: WARNING: nitro-tui needs root privileges. Asking for sudo...")
            try:
                os.execvp("sudo", ["sudo", sys.executable, *sys.argv])
            except OSError as exc:
                print(f"Error: failed to invoke sudo: {exc}", file=sys.stderr)
                return 1
        return _require_root_error("interactive TUI mode")

    if not _ensure_driver_loaded(driver):
        return 1

    app = NitroTUI(driver=driver, config=ConfigManager())
    app.run()
    return 0
