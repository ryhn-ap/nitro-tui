#!/usr/bin/env bash
set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "Error: uninstall.sh must be run as root (e.g., sudo ./uninstall.sh)." >&2
    exit 1
fi

PURGE_CONFIG=""

for arg in "$@"; do
    case "$arg" in
        --purge)
            PURGE_CONFIG="yes"
            ;;
        --keep-config)
            PURGE_CONFIG="no"
            ;;
        -h|--help)
            echo "Usage: sudo ./uninstall.sh [--purge | --keep-config]"
            echo "  --purge        Remove configuration directory without prompting"
            echo "  --keep-config  Keep configuration directory without prompting"
            exit 0
            ;;
        *)
            echo "Error: Unknown option '$arg'. Use --help for usage." >&2
            exit 1
            ;;
    esac
done

LIB_DIR="${LIB_DIR:-/usr/local/lib/nitro-tui}"
BIN_PATH="${BIN_PATH:-$(command -v nitro-tui 2>/dev/null || echo "/usr/local/bin/nitro-tui")}"
SERVICE_PATH="${SERVICE_PATH:-/etc/systemd/system/nitro-tui.service}"
UDEV_RULE_PATH="${UDEV_RULE_PATH:-/etc/udev/rules.d/99-nitro-tui-power.rules}"
CONFIG_DIR="${CONFIG_DIR:-/etc/nitro-tui}"

echo ":: Stopping and disabling nitro-tui.service..."
if systemctl is-active --quiet nitro-tui.service 2>/dev/null; then
    systemctl stop nitro-tui.service
fi
if systemctl is-enabled --quiet nitro-tui.service 2>/dev/null; then
    systemctl disable nitro-tui.service
fi

echo ":: Removing systemd service (${SERVICE_PATH})..."
rm -f "${SERVICE_PATH}"

echo ":: Removing udev power rule (${UDEV_RULE_PATH})..."
rm -f "${UDEV_RULE_PATH}"

echo ":: Removing executable (${BIN_PATH})..."
rm -f "${BIN_PATH}"

echo ":: Removing nitro_tui package (${LIB_DIR})..."
rm -rf "${LIB_DIR}"

echo ":: Reloading systemd and udev rules..."
systemctl daemon-reload
udevadm control --reload-rules

if [ -d "${CONFIG_DIR}" ]; then
    if [ -z "${PURGE_CONFIG}" ]; then
        read -r -p ":: Remove configuration directory ${CONFIG_DIR}? [y/N] " reply
        case "$reply" in
            [yY]|[yY][eE][sS])
                PURGE_CONFIG="yes"
                ;;
            *)
                PURGE_CONFIG="no"
                ;;
        esac
    fi

    if [ "${PURGE_CONFIG}" = "yes" ]; then
        echo ":: Removing configuration directory (${CONFIG_DIR})..."
        rm -rf "${CONFIG_DIR}"
    else
        echo ":: Keeping configuration directory (${CONFIG_DIR})."
    fi
fi

echo ":: Uninstallation complete!"
