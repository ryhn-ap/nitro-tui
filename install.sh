#!/usr/bin/env bash
set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "Error: install.sh must be run as root (e.g., sudo ./install.sh)." >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR="/usr/local/lib/nitro-tui"
BIN_PATH="/usr/local/bin/nitro-tui"
SERVICE_PATH="/etc/systemd/system/nitro-tui.service"
UDEV_RULE_PATH="/etc/udev/rules.d/99-nitro-tui-power.rules"

echo ":: Installing nitro_tui package and assets to ${LIB_DIR}..."
rm -rf "${LIB_DIR}/nitro_tui" "${LIB_DIR}/systemd" "${LIB_DIR}/udev"
mkdir -p "${LIB_DIR}"
cp -r "${SCRIPT_DIR}/nitro_tui" "${LIB_DIR}/nitro_tui"
cp -r "${SCRIPT_DIR}/systemd" "${LIB_DIR}/systemd"
cp -r "${SCRIPT_DIR}/udev" "${LIB_DIR}/udev"
find "${LIB_DIR}/nitro_tui" -type d -name "__pycache__" -exec rm -rf {} +

echo ":: Installing executable to ${BIN_PATH}..."
install -m 0755 "${SCRIPT_DIR}/nitro-tui" "${BIN_PATH}"

echo ":: Installing systemd service to ${SERVICE_PATH}..."
install -m 0644 "${SCRIPT_DIR}/systemd/nitro-tui.service" "${SERVICE_PATH}"

echo ":: Installing udev power rule to ${UDEV_RULE_PATH}..."
install -m 0644 "${SCRIPT_DIR}/udev/99-nitro-tui-power.rules" "${UDEV_RULE_PATH}"

echo ":: Reloading systemd and enabling nitro-tui.service..."
systemctl daemon-reload
systemctl enable nitro-tui.service

echo ":: Reloading udev rules..."
udevadm control --reload-rules

echo ":: Installation complete! Run 'sudo nitro-tui' to launch."
