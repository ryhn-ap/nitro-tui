"""Safe sysfs abstraction for linuwu-sense and ACPI power controls."""

from __future__ import annotations

from pathlib import Path

from .constants import (
    NITRO_BASE,
    POWER_SUPPLY_DIR,
    PP_EPP_AC_MAP,
    PP_EPP_BAT_MAP,
    READ_ONLY_KEYS,
    SYSFS_PATHS,
    USB_CHARGING_VALUES,
    VALID_BINARY_VALUES,
)


class LinuwuDriver:
    """Defensive reader/writer for linuwu-sense and kernel power sysfs nodes."""

    def __init__(
        self,
        paths: dict[str, Path] | None = None,
        nitro_base: Path = NITRO_BASE,
        power_supply_dir: Path = POWER_SUPPLY_DIR,
    ) -> None:
        self._nitro_base = nitro_base
        self._power_supply_dir = power_supply_dir
        self._paths: dict[str, Path] = dict(SYSFS_PATHS if paths is None else paths)
        self._resolve_power_supply_paths()

    def _resolve_power_supply_paths(self) -> None:
        """Fallback scan for AC/Battery nodes when ACAD/BAT1 names differ."""
        if not self._power_supply_dir.is_dir():
            return

        need_ac = not self._paths["ac_online"].exists()
        need_bat = (
            not self._paths["bat_capacity"].exists()
            or not self._paths["bat_status"].exists()
        )
        if not need_ac and not need_bat:
            return

        try:
            entries = sorted(self._power_supply_dir.iterdir())
        except OSError:
            return

        for entry in entries:
            if not entry.is_dir():
                continue
            type_file = entry / "type"
            try:
                supply_type = type_file.read_text(encoding="utf-8").strip()
            except OSError:
                continue

            if need_ac and supply_type == "Mains":
                candidate = entry / "online"
                if candidate.exists():
                    self._paths["ac_online"] = candidate
                    need_ac = False
            elif need_bat and supply_type == "Battery":
                cap = entry / "capacity"
                status = entry / "status"
                if cap.exists():
                    self._paths["bat_capacity"] = cap
                if status.exists():
                    self._paths["bat_status"] = status
                if cap.exists() and status.exists():
                    need_bat = False

            if not need_ac and not need_bat:
                break

    def is_driver_loaded(self) -> bool:
        """Return True if the linuwu-sense nitro_sense sysfs directory exists."""
        return self._nitro_base.is_dir()

    def get_path(self, key: str) -> Path | None:
        """Return the configured sysfs Path for key, or None if unknown."""
        return self._paths.get(key)

    def is_node_available(self, key: str) -> bool:
        """Return True if the sysfs node exists on this system."""
        path = self._paths.get(key)
        if path is None:
            return False
        try:
            return path.exists()
        except OSError:
            return False

    def read_node(self, key: str) -> str | None:
        """Read and strip a sysfs node, returning None if missing or unreadable."""
        path = self._paths.get(key)
        if path is None:
            return None
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return value if value else None

    def read_or_na(self, key: str) -> str:
        """Read a sysfs node with defensive fallback to 'N/A'."""
        value = self.read_node(key)
        return value if value is not None else "N/A"

    def get_available_profiles(self) -> list[str]:
        """Dynamically read valid ACPI platform profiles, filtered for battery mode."""
        raw = self.read_node("platform_profile_choices")
        if not raw:
            return []
        choices = [token for token in raw.split() if token]
        if self.read_node("ac_online") == "0":
            return [prof for prof in choices if prof in {"low-power", "balanced"}]
        return choices

    def validate_value(self, key: str, value: str) -> tuple[bool, str]:
        """Validate a value before writing to a sysfs node."""
        if key in READ_ONLY_KEYS:
            return False, f"{key} is read-only and cannot be modified."

        if key not in self._paths:
            return False, f"Unknown sysfs key: {key}"

        cleaned = value.strip()

        if key == "fan_speed":
            parts = cleaned.split(",")
            if len(parts) != 2:
                return False, "Fan speed must be formatted as CPU,GPU."
            try:
                cpu = int(parts[0].strip())
                gpu = int(parts[1].strip())
            except ValueError:
                return False, "Fan speed values must be integers (0-100)."
            if not (0 <= cpu <= 100 and 0 <= gpu <= 100):
                return False, "Fan speed values must be between 0 and 100."
            return True, f"{cpu},{gpu}"

        if key == "platform_profile":
            choices = self.get_available_profiles()
            if not choices:
                return False, "No platform_profile_choices exposed by kernel."
            if cleaned not in choices:
                return False, f"Profile '{cleaned}' unavailable ({', '.join(choices)})."
            return True, cleaned

        if key in {"battery_limiter", "backlight_timeout", "battery_calibration"}:
            if cleaned not in VALID_BINARY_VALUES:
                return False, f"{key} expects '0' or '1'."
            return True, cleaned

        if key == "usb_charging":
            if cleaned not in USB_CHARGING_VALUES:
                return False, "USB charging expects one of: 0, 10, 20, 30."
            return True, cleaned

        return False, f"Unsupported writable key: {key}"

    def write_node(self, key: str, value: str) -> tuple[bool, str]:
        """Validate and write a value to a sysfs node."""
        ok, result = self.validate_value(key, value)
        if not ok:
            return False, result

        path = self._paths[key]
        if not self.is_node_available(key):
            return False, f"Sysfs node unavailable: {path}"

        try:
            path.write_text(f"{result}\n", encoding="utf-8")
        except OSError as exc:
            return False, f"Failed writing {key}: {exc}"

        if key == "platform_profile":
            self._apply_epp_for_profile(result)

        return True, result

    def resolve_epp(self, profile: str) -> str | None:
        """Resolve the target CPU EPP value for a platform_profile and AC state."""
        ac_online = self.read_node("ac_online")
        if ac_online == "1":
            return PP_EPP_AC_MAP.get(profile)
        if profile == "low-power":
            return PP_EPP_BAT_MAP.get("quiet", "power")
        return PP_EPP_BAT_MAP.get(profile)

    def sync_epp(self) -> tuple[bool, str]:
        """Sync CPU EPP to the currently active platform_profile and AC state."""
        profile = self.read_node("platform_profile")
        if not profile:
            return False, "No active platform_profile found."
        epp = self.resolve_epp(profile)
        if epp is None:
            return False, f"No EPP mapping for platform_profile '{profile}'."
        self._apply_epp_for_profile(profile)
        return True, f"Synced CPU EPP={epp} for active profile '{profile}'"

    def _apply_epp_for_profile(self, profile: str) -> None:
        """Write the mapped EPP value to all available CPU cpufreq nodes."""
        epp = self.resolve_epp(profile)
        if epp is None:
            return

        cpu_epp_path = self._paths.get("cpu_epp")
        if cpu_epp_path is None:
            return

        cpu_root = cpu_epp_path.parent.parent.parent
        targets = sorted(cpu_root.glob("cpu*/cpufreq/energy_performance_preference")) if cpu_root.is_dir() else []
        if not targets and cpu_epp_path.exists():
            targets = [cpu_epp_path]

        for target in targets:
            try:
                target.write_text(f"{epp}\n", encoding="utf-8")
            except OSError:
                continue

    def collect_telemetry(self) -> dict[str, str]:
        """Read and format all hardware status values defensively."""
        fan_raw = self.read_node("fan_speed")
        if fan_raw is None:
            fan_speed = "N/A"
        elif fan_raw == "0,0":
            fan_speed = "0,0 (Auto)"
        else:
            fan_speed = f"{fan_raw} (CPU,GPU)"

        profile = self.read_or_na("platform_profile")
        cpu_epp = self.read_or_na("cpu_epp")

        ac_raw = self.read_node("ac_online")
        if ac_raw == "1":
            power_source = "Plugged In"
        elif ac_raw == "0":
            power_source = "On Battery"
        else:
            power_source = "N/A"

        bat_cap = self.read_node("bat_capacity")
        bat_status = self.read_node("bat_status")
        if bat_cap is not None and bat_status is not None:
            battery_level = f"{bat_cap}% [{bat_status}]"
        elif bat_cap is not None:
            battery_level = f"{bat_cap}%"
        else:
            battery_level = "N/A"

        bat_lim_raw = self.read_node("battery_limiter")
        if bat_lim_raw == "1":
            battery_limiter = "Active (Hold 80%)"
        elif bat_lim_raw == "0":
            battery_limiter = "Disabled"
        elif bat_lim_raw is not None:
            battery_limiter = f"Unknown ({bat_lim_raw})"
        else:
            battery_limiter = "N/A"

        usb_raw = self.read_node("usb_charging")
        usb_map = {
            "0": "Disabled",
            "10": "Active (Until Battery 10%)",
            "20": "Active (Until Battery 20%)",
            "30": "Active (Until Battery 30%)",
        }
        if usb_raw is None:
            usb_charging = "N/A"
        else:
            usb_charging = usb_map.get(usb_raw, f"Unknown ({usb_raw})")

        bl_raw = self.read_node("backlight_timeout")
        if bl_raw == "1":
            backlight_timeout = "Enabled (30s)"
        elif bl_raw == "0":
            backlight_timeout = "Disabled"
        elif bl_raw is not None:
            backlight_timeout = f"Unknown ({bl_raw})"
        else:
            backlight_timeout = "N/A"

        cal_raw = self.read_node("battery_calibration")
        if cal_raw == "1":
            battery_calibration = "Active (Calibrating)"
        elif cal_raw == "0":
            battery_calibration = "Inactive"
        elif cal_raw is not None:
            battery_calibration = f"Unknown ({cal_raw})"
        else:
            battery_calibration = "N/A"

        return {
            "fan_speed": fan_speed,
            "platform_profile": profile,
            "cpu_epp": cpu_epp,
            "power_source": power_source,
            "battery_level": battery_level,
            "battery_limiter": battery_limiter,
            "usb_charging": usb_charging,
            "backlight_timeout": backlight_timeout,
            "battery_calibration": battery_calibration,
        }
