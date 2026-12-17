"""Persistent JSON configuration management for nitro-tui."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from .constants import CONFIG_PATH, CONFIG_VERSION, PERSISTED_KEYS

if TYPE_CHECKING:
    from .sysfs import LinuwuDriver


class ConfigManager:
    """Handles atomic persistence and headless application of hardware settings."""

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        self._config_path = config_path

    @property
    def path(self) -> Path:
        return self._config_path

    def load(self) -> dict[str, str]:
        """Load persisted settings dictionary; return empty dict if absent or invalid."""
        if not self._config_path.exists():
            return {}
        try:
            raw = self._config_path.read_text(encoding="utf-8")
            payload = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return {}

        if not isinstance(payload, dict):
            return {}

        settings = payload.get("settings")
        if not isinstance(settings, dict):
            return {}

        return {
            str(k): str(v)
            for k, v in settings.items()
            if k in PERSISTED_KEYS and isinstance(v, (str, int))
        }

    def save(self, settings: dict[str, str]) -> tuple[bool, str]:
        """Atomically persist settings to config.json using temp file + os.replace."""
        filtered = {k: str(v) for k, v in settings.items() if k in PERSISTED_KEYS}
        payload = {
            "version": CONFIG_VERSION,
            "settings": filtered,
        }
        serialized = json.dumps(payload, indent=2) + "\n"

        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
            fd, tmp_name = tempfile.mkstemp(
                prefix=".config.",
                suffix=".tmp",
                dir=str(self._config_path.parent),
            )
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(serialized)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(tmp_path, 0o644)
                os.replace(tmp_path, self._config_path)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
        except OSError as exc:
            return False, f"Failed saving config {self._config_path}: {exc}"

        return True, f"Saved configuration to {self._config_path}"

    def update_setting(self, key: str, value: str) -> tuple[bool, str]:
        """Update a single persisted setting if eligible and write atomically."""
        if key not in PERSISTED_KEYS:
            return True, f"{key} is session-only and not persisted."

        settings = self.load()
        settings[key] = value
        return self.save(settings)

    def apply_persisted(
        self,
        driver: LinuwuDriver,
        keys: tuple[str, ...] | None = None,
    ) -> tuple[bool, list[str]]:
        """Apply persisted settings to sysfs in safe order; gracefully skip unavailable ones."""
        if not self._config_path.exists():
            return True, [f"No persisted config at {self._config_path}; nothing to apply."]

        settings = self.load()
        if not settings:
            return True, ["Config contains no valid persisted settings; nothing to apply."]

        target_keys = PERSISTED_KEYS if keys is None else tuple(k for k in PERSISTED_KEYS if k in keys)
        messages: list[str] = []
        had_error = False

        for key in target_keys:
            if key not in settings:
                continue

            value = settings[key]
            if not driver.is_node_available(key):
                messages.append(f"WARN: Skipping '{key}' (sysfs node unavailable).")
                continue

            if key == "platform_profile":
                available = driver.get_available_profiles()
                if value not in available:
                    messages.append(
                        f"WARN: Skipping platform_profile '{value}' "
                        f"(not in current choices: {', '.join(available) or 'none'})."
                    )
                    epp_ok, epp_msg = driver.sync_epp()
                    if epp_ok:
                        messages.append(f"OK: {epp_msg}")
                    continue

            ok, detail = driver.write_node(key, value)
            if ok:
                messages.append(f"OK: Applied {key}={detail}")
            elif key == "platform_profile" and driver.read_node("ac_online") == "0":
                messages.append(f"WARN: {detail}")
                epp_ok, epp_msg = driver.sync_epp()
                if epp_ok:
                    messages.append(f"OK: {epp_msg}")
            else:
                had_error = True
                messages.append(f"ERROR: {detail}")

        return not had_error, messages
