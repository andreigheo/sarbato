#!/bin/bash
# Single-device native navigation checks. Run after assembleDebug on the Sarbato AVD.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/Android/Sdk/platform-tools:$PATH" ANDROID_SERIAL=emulator-5580
[[ $(adb emu avd name | head -1 | tr -d '\r') == Sarbato ]]
[[ $(adb shell wm size) == "Physical size: 720x1560" ]]
[[ $(adb shell wm density) == "Physical density: 320" ]]
out=$(mktemp -d /tmp/sarbato-welcome-XXXXXX)
echo "$out"
anim=$(adb shell settings get global animator_duration_scale)
font=$(adb shell settings get system font_scale)
night=$(adb shell cmd uimode night | awk '{print $NF}')
restore() {
    adb shell settings put global animator_duration_scale "$anim"
    adb shell settings put system font_scale "$font"
    adb shell cmd uimode night "$night"
    adb shell wm size reset
    adb shell wm density reset
}
trap restore EXIT
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
apk=mobile/android/build/outputs/apk/debug/Sarbato-debug.apk
smoke() {
    echo "$@"
    adb shell wm size "$2"
    adb shell wm density "$3"
    adb shell settings put system font_scale "$4"
    adb shell cmd uimode night "$5"
    adb shell settings put global animator_duration_scale "$6"
    sleep 2
    local -a options=()
    if [[ $1 == compact && ${inspect_bottom:-} == yes ]]; then options+=(--inspect-bottom); fi
    python3 mobile/qa/android-smoke.py --apk "$apk" --output "$out/$1" "${options[@]}"
    local installed
    installed=$(adb shell 'sha256sum $(pm path ro.sarbato.mobile.debug | cut -d: -f2)' | cut -d' ' -f1)
    [[ "$installed" == "$(sha256sum "$apk" | cut -d' ' -f1)" ]]
    echo "Instalat pe emulator $installed"
}
if [[ ${1:-} == --dimensions ]]; then
    inspect_bottom=yes
    smoke phone 1224x2700 442 1.0 no 1
    smoke reference 500x1055 200 1.0 no 1
    smoke compact 640x1136 320 1.5 yes 0
    exit 0
fi
smoke reference 500x1055 200 1.0 no 1
smoke compact 640x1136 320 1.5 yes 0
smoke tall 720x1560 320 1.0 no 1

# A short landscape window forces real scrolling even with the smaller illustration.
adb shell wm size 1136x640
adb shell settings put system font_scale 2.0
sleep 2
adb exec-out screencap -p > "$out/landscape.png"
adb shell input swipe 568 540 568 90 300
sleep 1
adb shell input swipe 568 540 568 90 300
sleep 1
adb exec-out screencap -p > "$out/landscape-bottom.png"
adb shell cmd uimode night yes
sleep 2
adb exec-out screencap -p > "$out/landscape-restored.png"
adb shell uiautomator dump /sdcard/sarbato-restored.xml
adb exec-out cat /sdcard/sarbato-restored.xml > "$out/landscape-restored.xml"
python3 mobile/qa/android-smoke.py --check-xml "$out/landscape-restored.xml"
