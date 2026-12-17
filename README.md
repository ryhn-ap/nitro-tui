# nitro-tui

Lightweight, zero-dependency Python 3.14+ Terminal User Interface (TUI) for managing Acer Nitro laptop hardware features on Linux via the [Linuwu-sense](https://github.com/0x7375646F/Linuwu-Sense) kernel module.

## Motivation

When using a tiling window manager, adjusting the hardware settings is often a quick in-and-out task, such as opening a terminal, changing the fan speed, and exiting right away. Relying on a GUI can feel like a bottleneck for quick adjustments, and...i'm always prefer keyboard first interface.

`nitro-tui` started as a lightweight, no-nonsense Terminal UI rewrite of my earlier `nitro.sh` script, built to be fast, minimal, and directly tailored to the [Linuwu-sense](https://github.com/0x7375646F/Linuwu-Sense) 'sysfs' interface without unnecessary overhead.

## Prerequisites

This utility is a standalone TUI frontend and **does not bundle any kernel driver code**. You must have the [Linuwu-sense](https://github.com/0x7375646F/Linuwu-Sense) kernel module installed and loaded on your system before running `nitro-tui`.

- **Upstream Kernel Driver:** [0x7375646F/Linuwu-Sense](https://github.com/0x7375646F/Linuwu-Sense)

### System Requirements

- **OS:** Linux with [Linuwu-sense](https://github.com/0x7375646F/Linuwu-Sense) kernel module loaded
- **Python:** 3.14+ (Standard Library only — zero external packages)
- **Font:** A Nerd Font (e.g., *JetBrains Mono Nerd Font*) for status icons

## Installation

Install the package to `/usr/local/lib/nitro-tui`, the executable to `/usr/local/bin/nitro-tui`, the systemd persistence service, and the udev power rule. It can be done by running:

```bash
sudo ./install.sh
```

Alternatively, after copying the binary and package, you can manage the systemd unit via CLI with:

```bash
sudo nitro-tui --install-service
sudo nitro-tui --uninstall-service
```

## Uninstallation

For Removing the package, executable, systemd service, and udev rule can be done by running:

```bash
sudo ./uninstall.sh
```

By default, `uninstall.sh` prompts whether to remove the configuration folder `/etc/nitro-tui`. For non-interactive usage, pass `--purge` (remove config) or `--keep-config` (retain config).

## Usage

```bash
# Launch interactive TUI (auto-elevates via sudo if run in a TTY)
nitro-tui

# Print current hardware telemetry without root privileges
nitro-tui --status

# Apply saved /etc/nitro-tui/config.json settings headlessly (used by systemd)
sudo nitro-tui --apply

# Re-apply only platform_profile and CPU EPP on AC/battery transitions (used by udev)
sudo nitro-tui --apply-power
```

## Keybindings

| Key | Action |
| :--- | :--- |
| `↑` / `k` | Move cursor up |
| `↓` / `j` | Move cursor down |
| `Enter` / `→` / `l` | Enter submenu or apply highlighted option |
| `Esc` / `←` / `h` / `q` | Back to previous menu / Exit on main menu |
| `r` | Manually refresh all status readings |

## Architecture

- `nitro_tui/constants.py` — Sysfs paths, config/systemd paths, Nerd Font icons, validation constants
- `nitro_tui/sysfs.py` — Defensive sysfs reader/writer (`LinuwuDriver`) with power supply fallback, battery-mode profile filtering for upstream `linuwu-sense`, and CPU EPP syncing
- `nitro_tui/config.py` — Atomic JSON state persistence (`/etc/nitro-tui/config.json`)
- `nitro_tui/service.py` — Systemd unit and udev power rule management
- `nitro_tui/osd.py` — Best-effort desktop OSD notification via `notify-send` on AC transitions
- `nitro_tui/tui.py` — Transparent `curses` UI (`use_default_colors`) with event-driven status updates & manual refresh
- `nitro_tui/cli.py` — Argument parsing and root privilege checks
- `nitro-tui` — Executable entry point

## Credits & Acknowledgments

- **[0x7375646F/Linuwu-Sense](https://github.com/0x7375646F/Linuwu-Sense)** — For reverse-engineering Acer's WMI/EC interfaces and providing the `linuwu_sense` Linux kernel module.

## Disclaimer

This tool writes directly to hardware sysfs nodes exposed by [Linuwu-sense](https://github.com/0x7375646F/Linuwu-Sense) and `acpi/platform_profile`. Tested on my Acer Nitro 5 (AN515-58) laptop, use at your own risk.

## License

This project is licensed under the **MIT License** (see the [LICENSE](LICENSE.md) file for details).
