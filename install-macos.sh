#!/usr/bin/env bash
# Install Classifier on macOS (current user, no admin needed).
#
#   bash install-macos.sh
#
# Creates .venv in this folder with PyQt6, writes the `classifier` command into
# ~/.local/bin, installs claude-classifier-docker (the locked-down container Claude
# runs in for Review with Claude) next to it, and puts a Classifier app (with its icon)
# in ~/Applications, so it opens from Launchpad, Spotlight or the Dock.
# Classifier's registry and settings go to ~/Library/Application Support/Classifier.
# Review with Claude needs Docker Desktop; the GitHub features need git and gh.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
APPS_DIR="${APPS_DIR:-$HOME/Applications}"
NAME="Classifier"
MIN="3.10"            # oldest Python Classifier supports
MAX=""                # newest (blank = no limit)

if [ "$(uname -s)" != "Darwin" ] && [ -z "${INSTALL_TEST:-}" ]; then
  echo "This installer is for macOS. On Linux use install.sh; on Windows install.ps1." >&2
  exit 1
fi

ver_ok() {  # $1 = "3.12"
  python3_ver="$1"
  awk -v v="$python3_ver" -v lo="$MIN" -v hi="$MAX" 'BEGIN {
    split(v, a, "."); split(lo, b, "."); n = a[1]*100 + a[2]; m = b[1]*100 + b[2];
    ok = (n >= m); if (hi != "") { split(hi, c, "."); ok = ok && (n <= c[1]*100 + c[2]) }
    exit ok ? 0 : 1 }'
}

PY=""
for cand in python3.13 python3.12 python3.14 python3.11 python3.10 \
            /opt/homebrew/bin/python3 /usr/local/bin/python3 \
            /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
            python3 /usr/bin/python3; do
  exe="$(command -v "$cand" 2>/dev/null || true)"
  [ -n "$exe" ] || continue
  case "$exe" in */.venv/*|*/venv/*) continue ;; esac     # another program's environment
  v="$("$exe" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true)"
  if [ -n "$v" ] && ver_ok "$v"; then PY="$exe"; break; fi
done
if [ -z "$PY" ]; then
  echo "$NAME needs Python 3.10 or newer. Install it, then run this again:" >&2
  echo "    brew install python@3.13        (Homebrew: https://brew.sh)" >&2
  echo "  or the installer from https://www.python.org/downloads/macos/" >&2
  exit 1
fi
echo "Python: $PY"

VENV="$APP_DIR/.venv"
if [ -x "$VENV/bin/python" ]; then
  v="$("$VENV/bin/python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  if ! ver_ok "$v"; then echo "Replacing .venv (it was made with Python $v)."; rm -rf "$VENV"; fi
fi
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
if [ -z "${SKIP_PIP:-}" ]; then
  "$VENV/bin/python" -m pip install --quiet --upgrade pip
  "$VENV/bin/python" -m pip install --quiet PyQt6
fi

# `classifier` command
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/classifier" <<EOT
#!/usr/bin/env bash
exec "$VENV/bin/python" "$APP_DIR/classifier_app.py" "\$@"
EOT
chmod +x "$BIN_DIR/classifier"
echo "Installed: $BIN_DIR/classifier"

# claude-classifier-docker, the container Claude runs in (into ~/.local/bin too)
"$VENV/bin/python" "$APP_DIR/claude-classifier-docker/claude-classifier-docker" --install

# Classifier.app in ~/Applications
APP="$APPS_DIR/$NAME.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$APP_DIR/icons/classifier.icns" "$APP/Contents/Resources/classifier.icns"
cat > "$APP/Contents/MacOS/classifier" <<EOT
#!/usr/bin/env bash
cd "$APP_DIR"
exec "$VENV/bin/python" "$APP_DIR/classifier_app.py" "\$@"
EOT
chmod +x "$APP/Contents/MacOS/classifier"
cat > "$APP/Contents/Info.plist" <<EOT
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$NAME</string>
  <key>CFBundleDisplayName</key><string>$NAME</string>
  <key>CFBundleIdentifier</key><string>local.classifier</string>
  <key>CFBundleExecutable</key><string>classifier</string>
  <key>CFBundleIconFile</key><string>classifier.icns</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>Classifier opens Review with Claude in a Terminal window.</string>
</dict>
</plist>
EOT
LSREG=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
[ -x "$LSREG" ] && "$LSREG" -f "$APP" >/dev/null 2>&1 || true
echo "App: $APP  (in Launchpad and Spotlight)"

if ! command -v docker >/dev/null 2>&1 && [ ! -x /usr/local/bin/docker ] && [ ! -x "$HOME/.docker/bin/docker" ]; then
  echo
  echo "Review with Claude needs Docker Desktop, which is not installed yet:"
  echo "    brew install --cask docker        or https://docs.docker.com/desktop/setup/install/mac-install/"
fi
echo
case ":$PATH:" in
  *":$BIN_DIR:"*) echo "Done. Run it with:  classifier      (or open $NAME from Launchpad)" ;;
  *) echo "Done. Open $NAME from Launchpad, or add $BIN_DIR to your PATH to use \`classifier\`:"
     echo "    echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zprofile" ;;
esac
command -v git >/dev/null 2>&1 || echo "The GitHub features need git:  xcode-select --install   (or: brew install git)"
command -v gh >/dev/null 2>&1 || [ -x /opt/homebrew/bin/gh ] || [ -x /usr/local/bin/gh ] || \
  echo "The GitHub features need the GitHub CLI:  brew install gh   (then: gh auth login)"
echo "The first Review with Claude builds Claude's container (one time, a few minutes)."
