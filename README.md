# nitro-tui

Lightweight, zero-dependency Python 3.14+ Terminal User Interface (TUI) for managing Acer Nitro laptop hardware features on Linux via the **`linuwu-sense`** kernel module.

## Motivation

When using a tiling window manager, adjusting the hardware settings is often a quick in-and-out task, such as opening a terminal, changing the fan speed, and exiting right away. Relying on a GUI like DAMX can feel like a bottleneck for quick adjustments (for me 🙃).

`nitro-tui` started as a lightweight, no-nonsense Terminal UI rewrite of my earlier `nitro.sh` script, built to be fast, minimal, and directly tailored to the `linuwu_sense` sysfs interface without unnecessary overhead.

## Prerequisites

This utility is a standalone TUI frontend and **does not bundle any kernel driver code**. You must have the **`linuwu_sense`** kernel module installed and loaded on your system before running `nitro-tui` (`sudo modprobe linuwu_sense`).

- **Upstream Kernel Driver:** [0x7375646F/Linuwu-Sense](https://github.com/0x7375646F/Linuwu-Sense)
- **Full-Featured GUI & Driver Reference:** [PXDiv/Div-Acer-Manager-Max](https://github.com/PXDiv/Div-Acer-Manager-Max)

### System Requirements

- **OS:** Linux with `linuwu-sense` kernel module loaded
- **Python:** 3.14+ (Standard Library only — zero external packages)
- **Font:** A Nerd Font (e.g., *JetBrains Mono Nerd Font*) for status icons

## Installation

Install the package to `/usr/local/lib/nitro-tui`, the executable to `/usr/local/bin/nitro-tui`, the systemd persistence service, and the udev power rule:

```bash
sudo ./install.sh
```

Alternatively, after copying the binary and package, you can manage the systemd unit via CLI:

```bash
sudo nitro-tui --install-service
sudo nitro-tui --uninstall-service
```

## Uninstallation

Remove the package, executable, systemd service, and udev rule:

```bash
sudo ./uninstall.sh
```

By default, `uninstall.sh` prompts whether to remove `/etc/nitro-tui`. For non-interactive usage, pass `--purge` (remove config) or `--keep-config` (retain config).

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
- **[PXDiv/Div-Acer-Manager-Max](https://github.com/PXDiv/Div-Acer-Manager-Max)** — For inspiring this project's feature set and serving as the GUI reference that motivated a minimal, tiling-WM-friendly TUI alternative.

## Disclaimer

This tool writes directly to hardware sysfs nodes exposed by `linuwu_sense` and `acpi/platform_profile`. Tested on my Acer Nitro 5 (AN515-58), so use at your own risk 🫡.

## License

This project is licensed under the **MIT License** (see the [LICENSE](LICENSE.md) file for details).
