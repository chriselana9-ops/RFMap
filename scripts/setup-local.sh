#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RFMAP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
RTL_DIR="${RTL_POWER_FFTW_DIR:-$HOME/rtl-power-fftw}"
PREFIX="${CMAKE_INSTALL_PREFIX:-$HOME/.local}"
SKIP_APT=0
SKIP_BUILD=0

for arg in "$@"; do
    case "$arg" in
        --skip-apt) SKIP_APT=1 ;;
        --skip-build) SKIP_BUILD=1 ;;
        -h|--help)
            echo "Usage: $0 [--skip-apt] [--skip-build]"
            echo "Installs build deps, builds rtl-power-fftw into $PREFIX, adds $PREFIX/bin to PATH, and creates a Linux desktop shortcut for RFMap."
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

if [ "$SKIP_APT" -eq 0 ] && command -v apt-get >/dev/null 2>&1; then
    echo "Installing build dependencies (requires sudo)..."
    sudo apt-get update
    sudo apt-get install -y git cmake build-essential pkg-config libfftw3-dev libtclap-dev librtlsdr-dev php-cli php-sqlite3
fi

if [ "$SKIP_BUILD" -eq 0 ]; then
    if [ ! -d "$RTL_DIR/.git" ]; then
        git clone https://github.com/AD-Vega/rtl-power-fftw.git "$RTL_DIR"
    fi
    mkdir -p "$RTL_DIR/build"
    cmake -DCMAKE_INSTALL_PREFIX="$PREFIX" -B "$RTL_DIR/build" -S "$RTL_DIR"
    make -C "$RTL_DIR/build" -j"$(nproc 2>/dev/null || echo 1)"
    make -C "$RTL_DIR/build" install
fi

# Add PREFIX/bin to PATH in shell profiles (idempotent)
PATH_LINE="export PATH=\"$PREFIX/bin:\$PATH\""
for rc in "$HOME/.profile" "$HOME/.bashrc"; do
    if [ -f "$rc" ] && ! grep -Fq "$PREFIX/bin" "$rc"; then
        printf '\n# Added by RFMap setup-local.sh\n%s\n' "$PATH_LINE" >> "$rc"
        echo "Added $PREFIX/bin to $rc"
    fi
done

# Install desktop shortcut (.desktop file)
APPS_DIR="$HOME/.local/share/applications"
mkdir -p "$APPS_DIR"
DESKTOP_FILE="$APPS_DIR/rfmap.desktop"
sed "s|__RFMAP_DIR__|$RFMAP_DIR|g" "$SCRIPT_DIR/rfmap.desktop.template" > "$DESKTOP_FILE"
chmod +x "$DESKTOP_FILE" "$SCRIPT_DIR/launch-rfmap.sh"
echo "Installed application launcher: $DESKTOP_FILE"

if [ -d "$HOME/Desktop" ]; then
    cp "$DESKTOP_FILE" "$HOME/Desktop/RFMap.desktop"
    chmod +x "$HOME/Desktop/RFMap.desktop"
    echo "Copied shortcut to: $HOME/Desktop/RFMap.desktop"
fi

echo "Done! Restart your shell or run: $PATH_LINE"
