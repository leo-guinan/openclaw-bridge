#!/bin/bash
# Build all OpenClaw Bridge abilities into deployable zips
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BUILD_DIR="/tmp/openclaw-build"
OUTPUT_DIR="$SCRIPT_DIR/builds"

rm -rf "$BUILD_DIR" "$OUTPUT_DIR"
mkdir -p "$BUILD_DIR" "$OUTPUT_DIR"

build_ability() {
    local name="$1"
    local src="$SCRIPT_DIR/abilities/$name"
    local dest="$BUILD_DIR/$name"

    if [ ! -d "$src" ]; then
        echo "SKIP: $name (not found at $src)"
        return
    fi

    mkdir -p "$dest"

    # Copy files if they exist
    [ -f "$src/main.py" ] && cp "$src/main.py" "$dest/"
    [ -f "$src/background.py" ] && cp "$src/background.py" "$dest/"
    [ -f "$src/__init__.py" ] && cp "$src/__init__.py" "$dest/"

    # Copy any additional files (MP3s, configs, etc.)
    for f in "$src"/*.mp3 "$src"/*.json "$src"/*.yaml; do
        [ -f "$f" ] && cp "$f" "$dest/"
    done

    # Zip
    cd "$BUILD_DIR"
    zip -r "$OUTPUT_DIR/${name}.zip" "$name/"

    echo "BUILT: $OUTPUT_DIR/${name}.zip"
}

echo "=== Building OpenClaw Bridge Abilities ==="

build_ability "openclaw-bridge"
build_ability "notification-hub"
build_ability "ambient-logger"

echo ""
echo "=== Build Summary ==="
ls -lh "$OUTPUT_DIR"/
echo ""
echo "Upload to: app.openhome.com → Abilities → Add Custom Ability"
