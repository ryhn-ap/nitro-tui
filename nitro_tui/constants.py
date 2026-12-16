"""Constants, sysfs paths, icons, and validation rules for nitro-tui."""

from pathlib import Path

NITRO_BASE = Path("/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense")
POWER_SUPPLY_DIR = Path("/sys/class/power_supply")

SYSFS_PATHS: dict[str, Path] = {
    "fan_speed": NITRO_BASE / "fan_speed",
    "battery_limiter": NITRO_BASE / "battery_limiter",
    "usb_charging": NITRO_BASE / "usb_charging",
    "backlight_timeout": NITRO_BASE / "backlight_timeout",
    "battery_calibration": NITRO_BASE / "battery_calibration",
    "platform_profile": Path("/sys/firmware/acpi/platform_profile"),
    "platform_profile_choices": Path("/sys/firmware/acpi/platform_profile_choices"),
    "cpu_epp": Path("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"),
    "ac_online": POWER_SUPPLY_DIR / "ACAD" / "online",
    "bat_capacity": POWER_SUPPLY_DIR / "BAT1" / "capacity",
    "bat_status": POWER_SUPPLY_DIR / "BAT1" / "status",
}

CONFIG_DIR = Path("/etc/nitro-tui")
CONFIG_PATH = CONFIG_DIR / "config.json"
CONFIG_VERSION = 1

SYSTEMD_SERVICE_NAME = "nitro-tui.service"
SYSTEMD_SERVICE_PATH = Path("/etc/systemd/system") / SYSTEMD_SERVICE_NAME
UDEV_RULE_NAME = "99-nitro-tui-power.rules"
UDEV_RULE_PATH = Path("/etc/udev/rules.d") / UDEV_RULE_NAME
INSTALLED_BIN_PATH = Path("/usr/local/bin/nitro-tui")
INSTALLED_LIB_DIR = Path("/usr/local/lib/nitro-tui")

# Persisted keys ordered for safe --apply execution (fan_speed last).
PERSISTED_KEYS: tuple[str, ...] = (
    "battery_limiter",
    "usb_charging",
    "backlight_timeout",
    "platform_profile",
    "fan_speed",
)

READ_ONLY_KEYS: frozenset[str] = frozenset({"cpu_epp", "platform_profile_choices", "ac_online", "bat_capacity", "bat_status"})
VALID_BINARY_VALUES: frozenset[str] = frozenset({"0", "1"})
USB_CHARGING_VALUES: tuple[str, ...] = ("0", "10", "20", "30")

PP_EPP_AC_MAP: dict[str, str] = {
    "quiet": "balance_power",
    "balanced": "balance_performance",
    "balanced-performance": "performance",
}

PP_EPP_BAT_MAP: dict[str, str] = {
    "quiet": "power",
    "balanced": "balance_power",
    "balanced-performance": "balance_performance",
}

FAN_PRESETS: tuple[tuple[str, str], ...] = (
    ("Auto", "0,0"),
    ("10 %", "10,10"),
    ("20 %", "20,20"),
    ("30 %", "30,30"),
    ("40 %", "40,40"),
    ("50 %", "50,50"),
    ("60 %", "60,60"),
    ("70 %", "70,70"),
    ("80 %", "80,80"),
    ("90 %", "90,90"),
    ("100 %", "100,100"),
)

MIN_TERM_COLS = 52
MIN_TERM_ROWS = 24
BOX_INNER_WIDTH = 45  # Matches 45 '─' chars in nitro.sh (47 total columns)

ICONS: dict[str, str] = {
    "fan_speed": "󰈐",
    "platform_profile": "󱐋",
    "cpu_epp": "󰻠",
    "power_source": "󱐥",
    "battery_level": "󱊢",
    "battery_limiter": "󱈏",
    "usb_charging": "",
    "backlight_timeout": "",
    "battery_calibration": "󰂑",
    "arrow": "",
}
