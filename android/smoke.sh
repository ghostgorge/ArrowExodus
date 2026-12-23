#!/usr/bin/env bash
# 模拟器冒烟测试：bash android/smoke.sh dist/ArrowExodus.apk  -> smoke/*.png + logcat.txt
set -euo pipefail
apk=$1
pkg=org.ghostgorge.arrowexodus
mkdir -p smoke
export PATH="$ANDROID_SDK_ROOT/emulator:$ANDROID_SDK_ROOT/platform-tools:$PATH"

emulator -avd phone -no-window -no-audio -no-boot-anim -no-snapshot \
    -gpu swiftshader_indirect > smoke/emulator.txt 2>&1 &
trap 'adb logcat -d > smoke/logcat.txt || true; adb emu kill || true' EXIT
timeout 300 adb wait-for-device
timeout 300 bash -c 'until [ "$(adb shell getprop sys.boot_completed | tr -d "\r")" = 1 ]; do sleep 2; done'
adb shell settings put system screen_off_timeout 1800000
adb shell settings put secure immersive_mode_confirmations confirmed
adb shell input keyevent 82

adb install -r "$apk"
adb logcat -c
adb shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1

shot() { adb exec-out screencap -p > "smoke/$1.png"; }
alive() { adb shell pidof "$pkg" > /dev/null || { echo "!! 闪退：$1"; adb logcat -d | grep -i python | tail -60; exit 1; }; }

# 第一次启动要解包，等到 python 打出版本号为止
timeout 180 bash -c 'until adb logcat -d | grep -q "arrowexodus ready"; do
    if adb logcat -d | grep -q "Traceback"; then exit 1; fi; sleep 2; done' \
    || { shot timeout; alive start; echo "!! 没进标题页"; adb logcat -d | grep -i python | tail -60; exit 1; }
sleep 4; shot 1-title; alive title

# 坐标按版面 1152x720 给，换算到实际屏幕（版面居中）
read -r W H < <(adb shell wm size | tail -1 | sed "s/.*: //" | tr -d "\r" | tr x " ")
if [ "$W" -lt "$H" ]; then t=$W; W=$H; H=$t; fi
tap() { adb shell input tap $(( W / 2 + ($1 - 576) * H / 720 )) $(( $2 * H / 720 )); sleep "${3:-1}"; }

tap 226 385 3;  shot 2-play;  alive play            # 开始 -> 第 1 关
tap 974 573 2;  shot 3-nudge; alive nudge           # 点拨一下
adb shell input keyevent 4; sleep 2; shot 4-back; alive back     # 返回键回标题页
tap 226 454 3;  shot 5-chapters; alive chapters
adb shell input keyevent 3; sleep 2                 # 切到桌面再回来
adb shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1; sleep 4
shot 6-resume; alive resume
if adb logcat -d | grep -q "Traceback"; then adb logcat -d | grep -i python | tail -60; exit 1; fi
python android/compare.py smoke
echo "安卓冒烟测试通过"
