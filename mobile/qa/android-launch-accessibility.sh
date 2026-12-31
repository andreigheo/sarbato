#!/bin/bash
# Capture both sides of the launch transition, with no private profile on the AVD.
set -euo pipefail
export PATH="$HOME/Android/Sdk/platform-tools:$PATH" ANDROID_SERIAL=emulator-5580
[[ $(adb emu avd name | head -1 | tr -d '\r') == Sarbato ]]
[[ $(adb shell settings get secure enabled_accessibility_services) == null ]]
[[ $(adb shell settings get secure accessibility_enabled) == 0 ]]
[[ $(adb shell wm size) == "Physical size: 720x1560" ]]
[[ $(adb shell wm density) == "Physical density: 320" ]]
cutout=com.android.internal.display.cutout.emulation.tall
adb shell cmd overlay list | grep -F "[ ] $cutout"
out=$(mktemp -d /tmp/sarbato-access-XXXXXX)
echo "$out"
anim=$(adb shell settings get global animator_duration_scale)
cleanup() {
    adb shell settings delete secure enabled_accessibility_services
    adb shell settings put secure accessibility_enabled 0
    adb shell wm size reset
    adb shell wm density reset
    adb shell cmd overlay disable "$cutout"
    adb shell settings put global animator_duration_scale "$anim"
}
trap cleanup EXIT
activity=ro.sarbato.mobile.debug/ro.sarbato.mobile.LaunchActivity
capture() {
    adb shell am start -S -W -n "$activity"
    if [[ $1 == cutout || $1 == wide ]]; then sleep 0.4; fi
    adb exec-out screencap -p > "$out/$1.png"
}
adb shell settings put global animator_duration_scale 10
adb shell am start -S -W -n "$activity"
adb shell uiautomator dump /sdcard/sarbato-launch.xml
adb exec-out cat /sdcard/sarbato-launch.xml > "$out/launch.xml"
python3 - "$out/launch.xml" <<'PY'
import sys
from xml.etree import ElementTree

nodes = list(ElementTree.parse(sys.argv[1]).iter("node"))
labels = [node.get("content-desc") or node.get("text") for node in nodes]
if list(filter(bool, labels)) != ["Sarbato, organizator de evenimente"]:
    raise SystemExit("FAIL — Este necesară o singură descriere a mărcii")
if any(node.get("clickable") == "true" for node in nodes):
    raise SystemExit("FAIL — Controale active sub siglă")
PY
sleep 6
adb shell uiautomator dump /sdcard/sarbato-welcome.xml
adb exec-out cat /sdcard/sarbato-welcome.xml > "$out/welcome.xml"
python3 "$(dirname "$0")/android-smoke.py" --check-xml "$out/welcome.xml"
adb shell cmd overlay enable "$cutout"
sleep 2
capture cutout
sleep 6
adb exec-out screencap -p > "$out/cutout-end.png"
adb shell cmd overlay disable "$cutout"
adb shell wm size 1136x640
sleep 2
capture wide
sleep 6
adb exec-out screencap -p > "$out/wide-end.png"
adb shell wm size 500x1055
adb shell wm density 200
adb shell settings put global animator_duration_scale 1
sleep 2
adb shell "am start -S -W -n $activity; sleep 0.08; screencap -p /sdcard/sarbato-instant.png"
adb exec-out cat /sdcard/sarbato-instant.png > "$out/normal.png"
sleep 2
adb shell 'input tap 250 835; input tap 250 835'
sleep 2
adb shell dumpsys window | grep 'mCurrentFocus=.*ro.sarbato.mobile.EntryActivity'
adb shell input keyevent KEYCODE_BACK
sleep 1
adb shell dumpsys window | grep 'mCurrentFocus=.*ro.sarbato.mobile.LaunchActivity'
adb shell settings put secure enabled_accessibility_services com.google.android.marvin.talkback/.TalkBackService
adb shell settings put secure accessibility_enabled 1
sleep 6
adb shell dumpsys accessibility | grep -Ei 'TalkBackService|TalkBack 15|Bound services' | cut -c1-220
capture talkback
sleep 3
adb shell dumpsys window | grep mCurrentFocus
adb exec-out screencap -p > "$out/talkback-end.png"
for control in first second third; do
    adb shell input keyevent KEYCODE_TAB
    sleep 1
    adb exec-out screencap -p > "$out/talkback-$control.png"
done
