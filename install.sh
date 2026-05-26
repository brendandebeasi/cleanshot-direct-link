#!/usr/bin/env bash
# Install the CleanShot direct-link clipboard watcher as a per-user LaunchAgent.
# Generates the plist with absolute paths for THIS clone, so nothing
# machine-specific needs to be committed.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LABEL="com.cleanshot.directlink.watcher"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

PYTHON="$(command -v python3 || true)"
[ -z "$PYTHON" ] && PYTHON="/usr/bin/python3"
if [ ! -x "$PYTHON" ]; then
  echo "error: python3 not found. Install the Command Line Tools: xcode-select --install" >&2
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents"

cat > "$PLIST" <<PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PYTHON</string>
        <string>$SCRIPT_DIR/watcher.py</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$SCRIPT_DIR/watcher.log</string>
    <key>StandardErrorPath</key>
    <string>$SCRIPT_DIR/watcher.log</string>
</dict>
</plist>
PLIST_EOF

# Reload idempotently.
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
sleep 1

if launchctl list | grep -q "$LABEL"; then
  echo "Installed and running."
  echo "Copy a https://cleanshot.com/share/... link and it becomes a direct image URL automatically."
else
  echo "Installed, but the agent isn't listed. Check the log: $SCRIPT_DIR/watcher.log" >&2
  exit 1
fi
