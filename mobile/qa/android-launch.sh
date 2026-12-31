#!/bin/bash
# Reproducible, offline startup checks on the project's dedicated Android emulator.
set -euo pipefail
cd "$(dirname "$0")/../.."
export JAVA_HOME="$HOME/.local/share/ferm-dev/jdk" ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/platform-tools:$PATH" ANDROID_SERIAL=emulator-5580
if [[ $(adb emu avd name | head -1 | tr -d '\r') != Sarbato || $(adb shell getprop sys.boot_completed) != 1 ]]; then
    echo "Expected the booted Sarbato AVD on port 5580" >&2
    exit 1
fi
apk=mobile/android/build/outputs/apk/debug/Sarbato-debug.apk
[[ ${1:-} == baseline || ${1:-} == verify ]] || { echo "Use baseline or verify" >&2; exit 64; }
out=$(mktemp -d /tmp/sarbato-launch-XXXXXX)
echo "$out"
sha256sum "$apk" | tee "$out/hash.txt"
size=$(adb shell wm size | awk '/Override/{print $NF}')
density=$(adb shell wm density | awk '/Override/{print $NF}')
adb shell settings get global wifi_on
adb shell settings get global mobile_data
anim=$(adb shell settings get global animator_duration_scale)
font=$(adb shell settings get system font_scale)
night=$(adb shell cmd uimode night | awk '{print $NF}')
restore() {
    adb shell settings put global animator_duration_scale "$anim"
    adb shell settings put system font_scale "$font"
    adb shell cmd uimode night "$night"
    adb shell wm size "${size:-reset}"
    adb shell wm density "${density:-reset}"
}
trap restore EXIT
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell wm size 500x1055
adb shell wm density 200
adb shell settings put system font_scale 1.0
adb shell cmd uimode night no
pkg=ro.sarbato.mobile.debug
activity=$pkg/ro.sarbato.mobile.LaunchActivity
capture() {
    local dir="$out/$1"
    mkdir "$dir"
    adb shell settings put global animator_duration_scale "$2"
    adb shell am force-stop "$pkg"
    sleep 1
    adb shell am start -W -n "$activity"
    for i in {01..05}; do
        adb exec-out screencap -p > "$dir/$i.png"
    done
    sleep "$2"
    adb exec-out screencap -p > "$dir/end.png"
}
adb install -r "$apk"
capture normal 1
capture slow 10
if [[ $1 == baseline ]]; then exit 0; fi
adb shell settings put global animator_duration_scale 1
python3 mobile/qa/android-smoke.py --apk "$apk" --output "$out/smoke"
adb shell input keyevent KEYCODE_HOME
sleep 1
adb shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "$activity"
sleep 1
adb exec-out screencap -p > "$out/resume.png"
adb shell wm size 640x1136
adb shell wm density 320
adb shell settings put system font_scale 1.5
adb shell cmd uimode night yes
capture compact 5
adb shell wm size 720x1560
adb shell settings put system font_scale 1.0
capture tall 5
capture reduced 0
