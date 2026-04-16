#!/bin/bash
# Install CLI tools to /usr/local/bin (or ~/.local/bin)
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="${1:-/usr/local/bin}"

if [ ! -w "$INSTALL_DIR" ]; then
    INSTALL_DIR="$HOME/.local/bin"
    mkdir -p "$INSTALL_DIR"
    echo "Note: /usr/local/bin not writable. Installing to $INSTALL_DIR"
    echo "Make sure $INSTALL_DIR is in your PATH."
fi

for tool in hermes-say hermes-cmd hermes-notify; do
    cp "$SCRIPT_DIR/${tool}.py" "$INSTALL_DIR/${tool}"
    chmod +x "$INSTALL_DIR/${tool}"
    echo "Installed: $INSTALL_DIR/${tool}"
done

echo ""
echo "Done. CLI tools:"
echo "  hermes-say    — send text to speaker (Hermes → OpenHome)"
echo "  hermes-cmd    — send command to terminal (OpenHome → Hermes)"
echo "  hermes-notify — one-way notifications (either direction)"
