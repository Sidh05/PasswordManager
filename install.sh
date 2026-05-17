#!/usr/bin/env bash
# Registers the native messaging host so Chrome and Opera can talk to the Python app.
# Run once after loading the extension in your browser.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NATIVE_HOST="$SCRIPT_DIR/app/native_host.py"

chmod +x "$NATIVE_HOST"

echo "=================================================="
echo "  Password Manager — Native Messaging Setup"
echo "=================================================="
echo ""
echo "  1. Open Chrome and go to:  chrome://extensions"
echo "  2. Enable 'Developer mode' (toggle, top-right)"
echo "  3. Click 'Load unpacked' and select:"
echo "       $SCRIPT_DIR/extension"
echo "  4. Copy the Extension ID shown on the card"
echo ""
read -rp "Paste Extension ID here: " EXT_ID

if [[ -z "$EXT_ID" ]]; then
  echo "No extension ID entered. Aborting."
  exit 1
fi

MANIFEST=$(python3 - <<PYEOF
import json
print(json.dumps({
    "name": "com.passwordmanager.host",
    "description": "Password Manager Native Messaging Host",
    "path": "$NATIVE_HOST",
    "type": "stdio",
    "allowed_origins": ["chrome-extension://$EXT_ID/"]
}, indent=2))
PYEOF
)

install_for() {
  local label="$1"
  local dir="$2"
  mkdir -p "$dir"
  echo "$MANIFEST" > "$dir/com.passwordmanager.host.json"
  echo "  [$label]  $dir/com.passwordmanager.host.json"
}

echo ""
echo "Installing native messaging manifest…"
install_for "Chrome" "$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts"
install_for "Opera"  "$HOME/Library/Application Support/com.operasoftware.Opera/NativeMessagingHosts"

echo ""
echo "Done!  To start the app:"
echo "  python3 $SCRIPT_DIR/app/main.py"
