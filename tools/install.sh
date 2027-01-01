#!/bin/sh
# Build OrionLayer from source on Linux or Apple silicon macOS.
#
#     tools/install.sh "$HOME/Master of Orion 2"
#
# Run it from the orionlayerv3 folder you cloned. It
#   1. clones the engine (the fork Data-crea/orion2re, branch orionlayer)
#      BESIDE this folder, as ../orion2re — where setup looks for it —,
#      or uses the clone already there, and builds it into the game folder;
#   2. makes the Python environment .venv and installs what OrionLayer needs;
#   3. runs setup with the engine and the game folder.
# It installs no system packages: when a tool is missing it prints the
# prerequisites for your system and stops.
set -e

# The README's package line, word for word (a smoke check holds the two
# equal): the build tools, git, Python's venv, xdotool, and what SDL3 — part
# of the engine — needs to build (its own docs/README-linux.md).
PACKAGES="build-essential cmake ninja-build pkg-config git python3-venv xdotool libasound2-dev libpulse-dev libaudio-dev libfribidi-dev libjack-dev libsndio-dev libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxfixes-dev libxi-dev libxss-dev libxtst-dev libxkbcommon-dev libdrm-dev libgbm-dev libgl1-mesa-dev libgles2-mesa-dev libegl1-mesa-dev libdbus-1-dev libibus-1.0-dev libudev-dev libthai-dev libusb-1.0-0-dev libpipewire-0.3-dev libwayland-dev libdecor-0-dev liburing-dev"
FORK="https://github.com/Data-crea/orion2re.git"

GAME="$1"
if [ -z "$GAME" ]; then
    echo "usage: tools/install.sh \"/path/to/Master of Orion 2\"" >&2
    exit 2
fi
if [ ! -d "$GAME" ]; then
    echo "not a folder: $GAME — give the folder of your Master of Orion 2" >&2
    exit 2
fi
GAME=$(cd "$GAME" && pwd)
HERE=$(cd "$(dirname "$0")/.." && pwd)
ENGINE_SRC="$(dirname "$HERE")/orion2re"

# Prefer versions with pygame wheels. A system or Intel Python earlier
# on PATH must not hide a usable native interpreter further down it.
mac_python() {
    "$1" -c '
import ensurepip, platform, sys, venv
if sys.version_info[:2] not in ((3, 12), (3, 13)) or platform.machine() != "arm64":
    sys.exit(1)
print(sys.executable)
' 2>/dev/null
}
find_mac_python() (
    IFS=:
    set -f
    for name in python3.13 python3.12 python3; do
        for dir in $PATH; do
            candidate="${dir:-.}/$name"
            if [ -x "$candidate" ] && mac_python "$candidate"; then
                exit 0
            fi
        done
    done
    exit 1
)

missing=""
tools="git cmake ninja cc c++"
case "$(uname -s)" in
    Darwin)
        if [ "$(uname -m)" != arm64 ]; then
            echo "Use a native arm64 terminal on an Apple silicon Mac." >&2
            exit 1
        fi
        preset=osx-release
        xcrun --sdk macosx --show-sdk-path >/dev/null 2>&1 || missing=" macOS SDK"
        if [ -d "$HERE/.venv" ]; then
            python=$(mac_python "$HERE/.venv/bin/python") || {
                echo "Move the incompatible $HERE/.venv aside and run tools/install.sh again." >&2
                exit 1
            }
        else
            python=$(find_mac_python) || missing="$missing arm64 Python 3.12 or 3.13 with venv"
        fi
        ;;
    Linux)
        preset=linux-release
        python=python3
        tools="$tools pkg-config python3"
        if ! python3 -c "import ensurepip, venv" >/dev/null 2>&1; then
            missing="$missing python3-venv"
        fi
        ;;
    *) echo "Use this script on Linux or Apple silicon macOS." >&2; exit 1 ;;
esac
for tool in $tools; do
    command -v "$tool" >/dev/null 2>&1 || missing="$missing $tool"
done
if [ -n "$missing" ]; then
    echo "missing:$missing" >&2
    if [ "$preset" = osx-release ]; then
        echo "For the compiler, SDK and git: xcode-select --install" >&2
        echo "For the other tools with Homebrew: brew install cmake ninja python@3.13" >&2
        echo "Make sure the Homebrew bin directory is on PATH." >&2
    else
        echo "On Debian or Ubuntu install everything with:" >&2
        echo "  sudo apt install $PACKAGES" >&2
    fi
    exit 1
fi

echo "== 1. the engine: $ENGINE_SRC"
if [ -f "$ENGINE_SRC/CMakePresets.json" ]; then
    echo "   using the source already there (not updated)"
else
    git clone --recurse-submodules --branch orionlayer "$FORK" "$ENGINE_SRC"
fi
if ! "$python" "$HERE/tools/version_check.py" "$ENGINE_SRC" >/dev/null; then
    echo "$ENGINE_SRC is not the matching OrionLayer engine. Use the orionlayer branch of $FORK." >&2
    echo "For details: \"$python\" \"$HERE/tools/version_check.py\" \"$ENGINE_SRC\"" >&2
    exit 1
fi
cd "$ENGINE_SRC"
set -- --preset "$preset" -DORION2RE_EXT=ON "-DORION2RE_GAME_DIR=$GAME"
if [ "$preset" = osx-release ]; then
    set -- "$@" -DCMAKE_OSX_ARCHITECTURES=arm64
fi
cmake "$@"
cmake --build --preset "$preset"

echo "== 2. OrionLayer's Python environment: $HERE/.venv"
cd "$HERE"
"$python" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

echo "== 3. setup"
.venv/bin/python tools/setup.py --engine "$GAME/orion2re" --game "$GAME" --extract
# the launcher's "pulled and not yet built": only when everything went through
rm -f "$ENGINE_SRC/out/.orionlayer_unbuilt"
echo "Done. Start the game with: .venv/bin/python play.py"
