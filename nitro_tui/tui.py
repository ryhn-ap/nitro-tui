"""Curses Terminal User Interface for nitro-tui."""

from __future__ import annotations

import curses
import time
from dataclasses import dataclass
from typing import Callable

from .config import ConfigManager
from .constants import (
    BOX_INNER_WIDTH,
    FAN_PRESETS,
    ICONS,
    MIN_TERM_COLS,
    MIN_TERM_ROWS,
)
from .sysfs import LinuwuDriver

PAIR_CYAN = 1
PAIR_GREEN = 2
PAIR_YELLOW = 3
PAIR_RED = 4
IDLE_REFRESH_MS = 2000


@dataclass(slots=True)
class MenuItem:
    """Represents a single selectable row in a menu or submenu."""

    label: str
    action: Callable[[], None] | None = None
    active: bool = False
    disabled: bool = False


class NitroTUI:
    """Interactive curses TUI controller for Acer Nitro hardware controls."""

    def __init__(self, driver: LinuwuDriver, config: ConfigManager) -> None:
        self._driver = driver
        self._config = config
        self._running = True
        self._menu_stack: list[tuple[str, int]] = [("main", 0)]
        self._telemetry: dict[str, str] = self._driver.collect_telemetry()
        self._status_message: str = ""
        self._status_pair: int = PAIR_CYAN

    @property
    def _current_menu(self) -> str:
        return self._menu_stack[-1][0]

    @property
    def _selected_index(self) -> int:
        return self._menu_stack[-1][1]

    @_selected_index.setter
    def _selected_index(self, value: int) -> None:
        name, _ = self._menu_stack[-1]
        self._menu_stack[-1] = (name, value)

    def run(self) -> None:
        """Launch the curses event loop safely wrapped."""
        curses.wrapper(self._main_loop)

    def _main_loop(self, stdscr: curses.window) -> None:
        set_escdelay = getattr(curses, "set_escdelay", None)
        if callable(set_escdelay):
            set_escdelay(25)

        curses.curs_set(0)
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(PAIR_CYAN, curses.COLOR_CYAN, -1)
        curses.init_pair(PAIR_GREEN, curses.COLOR_GREEN, -1)
        curses.init_pair(PAIR_YELLOW, curses.COLOR_YELLOW, -1)
        curses.init_pair(PAIR_RED, curses.COLOR_RED, -1)

        stdscr.keypad(True)
        stdscr.timeout(IDLE_REFRESH_MS)

        while self._running:
            rows, cols = stdscr.getmaxyx()
            if rows < MIN_TERM_ROWS or cols < MIN_TERM_COLS:
                self._render_too_small(stdscr, rows, cols)
                key = stdscr.getch()
                if key in (ord("q"), 27):
                    self._running = False
                continue

            items = self._build_menu_items()
            if items:
                self._selected_index = max(0, min(self._selected_index, len(items) - 1))

            self._render(stdscr, items)

            key = stdscr.getch()
            self._handle_key(stdscr, key, items)

    def _safe_addstr(
        self,
        stdscr: curses.window,
        y: int,
        x: int,
        text: str,
        attr: int = 0,
    ) -> None:
        rows, cols = stdscr.getmaxyx()
        if y < 0 or y >= rows or x < 0 or x >= cols:
            return
        max_len = cols - x - 1
        if max_len <= 0:
            return
        try:
            stdscr.addnstr(y, x, text, max_len, attr)
        except curses.error:
            pass

    def _render_too_small(self, stdscr: curses.window, rows: int, cols: int) -> None:
        stdscr.erase()
        msg = f"Terminal too small (min {MIN_TERM_COLS}x{MIN_TERM_ROWS})"
        current = f"Current: {cols}x{rows}"
        y = max(0, rows // 2 - 1)
        self._safe_addstr(
            stdscr,
            y,
            max(0, (cols - len(msg)) // 2),
            msg,
            curses.color_pair(PAIR_YELLOW) | curses.A_BOLD,
        )
        self._safe_addstr(
            stdscr,
            y + 1,
            max(0, (cols - len(current)) // 2),
            current,
            curses.color_pair(PAIR_CYAN),
        )
        stdscr.noutrefresh()
        curses.doupdate()

    def _box_top(self) -> str:
        return f"╭{'─' * BOX_INNER_WIDTH}╮"

    def _box_mid(self) -> str:
        return f"├{'─' * BOX_INNER_WIDTH}┤"

    def _box_bot(self) -> str:
        return f"╰{'─' * BOX_INNER_WIDTH}╯"

    def _box_row(self, content: str, center: bool = False) -> str:
        if center:
            text = content.center(BOX_INNER_WIDTH)
        else:
            text = content.ljust(BOX_INNER_WIDTH)
        if len(text) > BOX_INNER_WIDTH:
            text = text[: BOX_INNER_WIDTH - 1] + "…"
        return f"│{text}│"

    def _render(self, stdscr: curses.window, items: list[MenuItem]) -> None:
        stdscr.erase()
        y = 0
        cyan = curses.color_pair(PAIR_CYAN)
        bold_cyan = cyan | curses.A_BOLD

        # Header panel matching nitro.sh rounded frame
        self._safe_addstr(stdscr, y, 0, self._box_top(), cyan)
        y += 1
        self._safe_addstr(stdscr, y, 0, self._box_row("ACER NITRO UTILITY", center=True), bold_cyan)
        y += 1
        self._safe_addstr(stdscr, y, 0, self._box_bot(), cyan)
        y += 1

        # Telemetry status lines
        t = self._telemetry
        status_lines: list[tuple[str, str, str]] = [
            (ICONS["fan_speed"], "Fan Speed", t["fan_speed"]),
            (ICONS["platform_profile"], "Power Profile", t["platform_profile"]),
            (ICONS["cpu_epp"], "CPU EPP Mode", t["cpu_epp"]),
            ("", "", ""),
            (ICONS["power_source"], "Power Source", t["power_source"]),
            (ICONS["battery_level"], "Battery Level", t["battery_level"]),
            ("", "", ""),
            (ICONS["battery_limiter"], "Battery Limiter", t["battery_limiter"]),
            (ICONS["usb_charging"], "USB Charging", t["usb_charging"]),
            (ICONS["backlight_timeout"], "Backlight Timeout", t["backlight_timeout"]),
            (ICONS["battery_calibration"], "Battery Calibration", t["battery_calibration"]),
        ]

        for icon, label, val in status_lines:
            if not label:
                y += 1
                continue
            prefix = f"  {icon}  {label:<18}:  "
            self._safe_addstr(stdscr, y, 0, prefix, curses.A_DIM)
            val_attr = self._value_attr(val)
            self._safe_addstr(stdscr, y, len(prefix), val, val_attr)
            y += 1

        y += 1

        # Menu Box
        title = self._menu_title()
        self._safe_addstr(stdscr, y, 0, self._box_top(), cyan)
        y += 1
        self._safe_addstr(stdscr, y, 0, self._box_row(title, center=True), bold_cyan)
        y += 1
        self._safe_addstr(stdscr, y, 0, self._box_mid(), cyan)
        y += 1

        if self._current_menu == "battery_calibration":
            note_attr = curses.color_pair(PAIR_YELLOW)
            self._safe_addstr(
                stdscr,
                y,
                0,
                self._box_row("  Note: Experimental EC feature; keep AC"),
                note_attr,
            )
            y += 1
            self._safe_addstr(
                stdscr,
                y,
                0,
                self._box_row("  plugged in. Session-only (not saved)."),
                note_attr,
            )
            y += 1
            self._safe_addstr(stdscr, y, 0, self._box_mid(), cyan)
            y += 1

        # Split trailing Back/Exit item with a separator like nitro.sh
        split_idx = len(items) - 1 if len(items) > 1 else -1

        for idx, item in enumerate(items):
            if idx == split_idx:
                self._safe_addstr(stdscr, y, 0, self._box_mid(), cyan)
                y += 1

            is_selected = idx == self._selected_index
            cursor = ">" if is_selected else " "
            suffix = " [ACTIVE]" if item.active else ""
            row_text = f" {cursor} {item.label}{suffix}"
            row = self._box_row(row_text)

            if item.disabled:
                attr = curses.A_DIM | (curses.A_REVERSE if is_selected else 0)
            elif is_selected:
                attr = curses.color_pair(PAIR_YELLOW) | curses.A_BOLD | curses.A_REVERSE
            elif item.active:
                attr = curses.color_pair(PAIR_GREEN) | curses.A_BOLD
            else:
                attr = 0

            self._safe_addstr(stdscr, y, 0, row, attr)
            y += 1

        self._safe_addstr(stdscr, y, 0, self._box_bot(), cyan)
        y += 2

        if self._status_message:
            self._safe_addstr(
                stdscr,
                y,
                0,
                self._status_message,
                curses.color_pair(self._status_pair) | curses.A_BOLD,
            )
            y += 1

        help_line = "↑/↓/j/k: Move  Enter/l: Select  Esc/q: Back  r: Refresh"
        rows, _ = stdscr.getmaxyx()
        self._safe_addstr(stdscr, min(y + 1, rows - 1), 0, help_line, curses.A_DIM)

        stdscr.noutrefresh()
        curses.doupdate()

    def _value_attr(self, val: str) -> int:
        if val == "N/A":
            return curses.color_pair(PAIR_RED)
        if val.startswith("Active") or val.startswith("Enabled") or val == "Plugged In":
            return curses.color_pair(PAIR_GREEN)
        if val.startswith("Unknown"):
            return curses.color_pair(PAIR_YELLOW)
        return 0

    def _menu_title(self) -> str:
        titles = {
            "main": "Main Menu",
            "fan_speed": "Fan Speed",
            "platform_profile": "Power Profile",
            "battery_limiter": "Battery Limiter",
            "usb_charging": "USB Charging",
            "backlight_timeout": "Keyboard Backlight Timeout",
            "battery_calibration": "Battery Calibration",
        }
        return titles.get(self._current_menu, "Menu")

    def _build_menu_items(self) -> list[MenuItem]:
        menu = self._current_menu

        if menu == "main":
            def node_item(label: str, key: str, target_menu: str) -> MenuItem:
                avail = self._driver.is_node_available(key)
                display = label if avail else f"{label} (Unsupported)"
                return MenuItem(
                    label=display,
                    action=(lambda m=target_menu: self._push_menu(m)) if avail else None,
                    disabled=not avail,
                )

            return [
                node_item("1. Fan Speed", "fan_speed", "fan_speed"),
                node_item("2. Power Profile", "platform_profile", "platform_profile"),
                node_item("3. Battery Limiter", "battery_limiter", "battery_limiter"),
                node_item("4. USB Charging", "usb_charging", "usb_charging"),
                node_item("5. Keyboard Backlight Timeout", "backlight_timeout", "backlight_timeout"),
                node_item("6. Battery Calibration", "battery_calibration", "battery_calibration"),
                MenuItem("7. Refresh Status", action=self._manual_refresh),
                MenuItem("0. EXIT", action=self._quit),
            ]

        if menu == "fan_speed":
            current = self._driver.read_node("fan_speed")
            items = [
                MenuItem(
                    label=label,
                    active=(current == val),
                    action=(lambda v=val, lbl=label: self._apply_setting("fan_speed", v, f"FAN {ICONS['arrow']} {lbl}")),
                )
                for label, val in FAN_PRESETS
            ]
            preset_vals = {val for _, val in FAN_PRESETS}
            is_custom_active = current is not None and current not in preset_vals
            items.append(MenuItem("Custom (CPU, GPU)", active=is_custom_active))
            items.append(MenuItem("0. BACK", action=self._pop_menu))
            return items

        if menu == "platform_profile":
            current = self._driver.read_node("platform_profile")
            choices = self._driver.get_available_profiles()
            if not choices:
                return [
                    MenuItem("No profiles available", disabled=True),
                    MenuItem("0. BACK", action=self._pop_menu),
                ]
            items = [
                MenuItem(
                    label=prof,
                    active=(current == prof),
                    action=(lambda p=prof: self._apply_setting("platform_profile", p, f"Profile {ICONS['arrow']} {p}")),
                )
                for prof in choices
            ]
            items.append(MenuItem("0. BACK", action=self._pop_menu))
            return items

        if menu == "battery_limiter":
            current = self._driver.read_node("battery_limiter")
            return [
                MenuItem(
                    "Activate (Hold 80%)",
                    active=(current == "1"),
                    action=lambda: self._apply_setting("battery_limiter", "1", f"Battery Limiter {ICONS['arrow']} Active"),
                ),
                MenuItem(
                    "Disable",
                    active=(current == "0"),
                    action=lambda: self._apply_setting("battery_limiter", "0", f"Battery Limiter {ICONS['arrow']} Disabled"),
                ),
                MenuItem("0. BACK", action=self._pop_menu),
            ]

        if menu == "usb_charging":
            current = self._driver.read_node("usb_charging")
            options = [
                ("Disable", "0", "Disabled"),
                ("Charge until battery 10%", "10", "Active (Until 10%)"),
                ("Charge until battery 20%", "20", "Active (Until 20%)"),
                ("Charge until battery 30%", "30", "Active (Until 30%)"),
            ]
            items = [
                MenuItem(
                    label=label,
                    active=(current == val),
                    action=(lambda v=val, desc=desc: self._apply_setting("usb_charging", v, f"USB Charging {ICONS['arrow']} {desc}")),
                )
                for label, val, desc in options
            ]
            items.append(MenuItem("0. BACK", action=self._pop_menu))
            return items

        if menu == "backlight_timeout":
            current = self._driver.read_node("backlight_timeout")
            return [
                MenuItem(
                    "Enabled (30s)",
                    active=(current == "1"),
                    action=lambda: self._apply_setting("backlight_timeout", "1", f"Backlight Timeout {ICONS['arrow']} Enabled"),
                ),
                MenuItem(
                    "Disable",
                    active=(current == "0"),
                    action=lambda: self._apply_setting("backlight_timeout", "0", f"Backlight Timeout {ICONS['arrow']} Disabled"),
                ),
                MenuItem("0. BACK", action=self._pop_menu),
            ]

        if menu == "battery_calibration":
            current = self._driver.read_node("battery_calibration")
            return [
                MenuItem("Activate Calibration", active=(current == "1")),
                MenuItem(
                    "Disable Calibration",
                    active=(current == "0"),
                    action=lambda: self._apply_setting(
                        "battery_calibration",
                        "0",
                        f"Battery Calibration {ICONS['arrow']} Inactive",
                        persist=False,
                    ),
                ),
                MenuItem("0. BACK", action=self._pop_menu),
            ]

        return [MenuItem("0. BACK", action=self._pop_menu)]

    def _handle_key(self, stdscr: curses.window, key: int, items: list[MenuItem]) -> None:
        if key == -1:
            self._telemetry = self._driver.collect_telemetry()
            return

        if key in (curses.KEY_UP, ord("k")):
            if items:
                self._selected_index = (self._selected_index - 1) % len(items)
            return

        if key in (curses.KEY_DOWN, ord("j")):
            if items:
                self._selected_index = (self._selected_index + 1) % len(items)
            return

        if key == ord("r"):
            self._manual_refresh()
            return

        if key in (27, curses.KEY_LEFT, ord("h"), ord("q")):
            if len(self._menu_stack) > 1:
                self._pop_menu()
            else:
                self._quit()
            return

        if key in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT, ord("l")):
            if not items:
                return
            item = items[self._selected_index]
            if item.disabled:
                self._set_status("Feature unsupported on this hardware.", PAIR_YELLOW)
                return
            if self._current_menu == "fan_speed" and item.label.startswith("Custom"):
                self._handle_custom_fan(stdscr)
                return
            if self._current_menu == "battery_calibration" and item.label.startswith("Activate"):
                self._handle_battery_calibration_confirm(stdscr)
                return
            if item.action is not None:
                item.action()

    def _push_menu(self, menu_name: str) -> None:
        self._status_message = ""
        self._menu_stack.append((menu_name, 0))

    def _pop_menu(self) -> None:
        self._status_message = ""
        if len(self._menu_stack) > 1:
            self._menu_stack.pop()

    def _quit(self) -> None:
        self._running = False

    def _manual_refresh(self) -> None:
        self._telemetry = self._driver.collect_telemetry()
        self._set_status("Status refreshed.", PAIR_CYAN)

    def _set_status(self, message: str, pair: int) -> None:
        self._status_message = f":: {message}"
        self._status_pair = pair

    def _apply_setting(
        self,
        key: str,
        value: str,
        success_label: str,
        persist: bool = True,
    ) -> None:
        ok, detail = self._driver.write_node(key, value)
        if not ok:
            self._set_status(f"ERROR: {detail}", PAIR_RED)
            self._telemetry = self._driver.collect_telemetry()
            return

        if persist:
            saved, save_msg = self._config.update_setting(key, detail)
            if not saved:
                self._set_status(f"Applied, but config error: {save_msg}", PAIR_YELLOW)
                self._telemetry = self._driver.collect_telemetry()
                return

            if key == "platform_profile":
                time.sleep(0.1)
                actual_fan = self._driver.read_node("fan_speed")
                if detail == "quiet" or actual_fan == "0,0":
                    fan_saved, fan_msg = self._config.update_setting("fan_speed", "0,0")
                    if not fan_saved:
                        self._set_status(f"Applied, but fan config error: {fan_msg}", PAIR_YELLOW)
                        self._telemetry = self._driver.collect_telemetry()
                        return

        self._telemetry = self._driver.collect_telemetry()
        self._set_status(success_label, PAIR_GREEN)

    def _prompt_line(self, stdscr: curses.window, prompt: str) -> str | None:
        """Blocking single-line input prompt; returns None on Esc cancellation."""
        curses.curs_set(1)
        stdscr.timeout(-1)
        buf: list[str] = []

        try:
            while True:
                rows, _ = stdscr.getmaxyx()
                prompt_y = max(0, rows - 3)
                stdscr.move(prompt_y, 0)
                stdscr.clrtoeol()
                self._safe_addstr(stdscr, prompt_y, 0, prompt + "".join(buf), curses.color_pair(PAIR_CYAN))
                stdscr.noutrefresh()
                curses.doupdate()

                ch = stdscr.getch()
                if ch == 27:  # Esc
                    return None
                if ch in (10, 13, curses.KEY_ENTER):
                    return "".join(buf).strip()
                if ch in (curses.KEY_BACKSPACE, 127, 8):
                    if buf:
                        buf.pop()
                elif 32 <= ch <= 126 and len(buf) < 16:
                    buf.append(chr(ch))
        finally:
            stdscr.timeout(IDLE_REFRESH_MS)
            curses.curs_set(0)

    def _prompt_confirm(self, stdscr: curses.window, question: str) -> bool:
        """Blocking [y/N] confirmation prompt."""
        rows, _ = stdscr.getmaxyx()
        prompt_y = max(0, rows - 3)
        stdscr.move(prompt_y, 0)
        stdscr.clrtoeol()
        self._safe_addstr(
            stdscr,
            prompt_y,
            0,
            f"{question} [y/N]: ",
            curses.color_pair(PAIR_YELLOW) | curses.A_BOLD,
        )
        stdscr.noutrefresh()
        curses.doupdate()
        stdscr.timeout(-1)
        try:
            ch = stdscr.getch()
        finally:
            stdscr.timeout(IDLE_REFRESH_MS)
        return ch in (ord("y"), ord("Y"))

    def _handle_custom_fan(self, stdscr: curses.window) -> None:
        cpu_raw = self._prompt_line(stdscr, "CPU FAN SPEED (0-100, Esc to cancel): ")
        if cpu_raw is None:
            self._set_status("Custom fan speed cancelled.", PAIR_CYAN)
            return

        gpu_raw = self._prompt_line(stdscr, "GPU FAN SPEED (0-100, Esc to cancel): ")
        if gpu_raw is None:
            self._set_status("Custom fan speed cancelled.", PAIR_CYAN)
            return

        try:
            cpu = int(cpu_raw)
            gpu = int(gpu_raw)
        except ValueError:
            self._set_status("WARNING: Invalid input. Use integers between 0 and 100.", PAIR_RED)
            return

        if not (0 <= cpu <= 100 and 0 <= gpu <= 100):
            self._set_status("WARNING: Values must be between 0 and 100.", PAIR_RED)
            return

        if (1 <= cpu <= 9) or (1 <= gpu <= 9):
            confirmed = self._prompt_confirm(
                stdscr,
                "Warning: Fan speed < 10% is not recommended by driver. Apply anyway?",
            )
            if not confirmed:
                self._set_status("Custom fan speed cancelled.", PAIR_YELLOW)
                return

        self._apply_setting(
            "fan_speed",
            f"{cpu},{gpu}",
            f"FAN {ICONS['arrow']} CPU = {cpu}%, GPU = {gpu}%",
        )

    def _handle_battery_calibration_confirm(self, stdscr: curses.window) -> None:
        confirmed = self._prompt_confirm(
            stdscr,
            "Start battery calibration? Keep AC adapter plugged in.",
        )
        if not confirmed:
            self._set_status("Battery calibration cancelled.", PAIR_CYAN)
            return

        self._apply_setting(
            "battery_calibration",
            "1",
            f"Battery Calibration {ICONS['arrow']} Active",
            persist=False,
        )
