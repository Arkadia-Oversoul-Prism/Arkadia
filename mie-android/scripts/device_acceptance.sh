#!/usr/bin/env bash
#
# Automated half of the on-device acceptance run described in
# docs/control-plane/evidence/mie-studio-workstation-engine-01/DEVICE-ACCEPTANCE.md
#
# usage:
#   scripts/device_acceptance.sh            # install, launch, capture launch evidence
#   scripts/device_acceptance.sh collect    # pull projects/exports off the device
#
# The manual half (import -> analyse -> finish -> approve -> export) stays manual on
# purpose: it is the artist's journey, and a script cannot judge whether the
# waveform looks right.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
APK="${APK:-$ROOT/app/build/outputs/apk/debug/app-debug.apk}"
APP_ID="${APP_ID:-com.arkadia.mie.debug}"
MODE="${1:-run}"
OUT="${OUT:-$ROOT/build/device-acceptance-$(date +%Y%m%d-%H%M%S)}"

fail() {
    echo "device-acceptance: $*" >&2
    exit 1
}

ADB="${ADB:-}"
if [ -z "$ADB" ]; then
    if command -v adb >/dev/null 2>&1; then
        ADB=$(command -v adb)
    else
        ADB="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}/platform-tools/adb"
    fi
fi
[ -x "$ADB" ] || fail "adb not found: set ADB=/path/to/adb or ANDROID_HOME"

attached=$("$ADB" devices | awk 'NR > 1 && $2 == "device" { print $1 }')
[ -n "$attached" ] || fail "no device is attached: connect a phone with USB debugging enabled, accept the RSA prompt, then confirm 'adb devices' lists it"
[ "$(printf '%s\n' "$attached" | wc -l)" -eq 1 ] || fail "more than one device attached (${attached//$'\n'/ }): set ANDROID_SERIAL to choose one"
echo "device: $attached"

mkdir -p "$OUT"

if [ "$MODE" = "collect" ]; then
    # Project files live in app-private storage; `run-as` is available because the
    # debug build is debuggable. The archive keeps the tree layout intact so version
    # lineage can be inspected offline.
    "$ADB" exec-out run-as "$APP_ID" sh -c 'cd files && tar -cf - .' >"$OUT/files.tar" ||
        fail "could not read app storage; is the installed build the debug variant ($APP_ID)?"
    tar -xf "$OUT/files.tar" -C "$OUT"
    echo "collected projects into $OUT (project.json, assets/, candidates/, exports/)"
    find "$OUT" -name project.json -maxdepth 3 | sed 's/^/  /'
    exit 0
fi

[ -f "$APK" ] || fail "no APK at $APK: run ./gradlew assembleDebug first (or set APK=...)"

sha256sum "$APK" | tee "$OUT/apk.txt"

"$ADB" install -r "$APK" 2>&1 | tee "$OUT/install.txt"
"$ADB" logcat -c
"$ADB" shell am start -W -n "$APP_ID/.MainActivity" 2>&1 | tee "$OUT/launch.txt"
sleep 3
"$ADB" exec-out screencap -p >"$OUT/01-projects.png"
"$ADB" logcat -d >"$OUT/logcat-after-launch.txt"

if grep -qE "FATAL EXCEPTION|ANR in $APP_ID" "$OUT/logcat-after-launch.txt"; then
    fail "the app crashed or ANR'd on launch: see $OUT/logcat-after-launch.txt"
fi

echo
echo "launch evidence written to $OUT"
echo "now walk DEVICE-ACCEPTANCE.md steps 3-12 by hand, capturing a screenshot after each,"
echo "then run 'scripts/device_acceptance.sh collect' to pull the projects and exports."
