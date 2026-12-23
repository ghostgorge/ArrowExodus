#!/usr/bin/env bash
# 打安卓包：bash android/build.sh  ->  dist/ArrowExodus.apk
# 需要 Linux、JDK 17、Android SDK 33、NDK 25c、pip install python-for-android==2024.1.21
set -euo pipefail
cd "$(dirname "$0")/.."
export ANDROIDSDK="${ANDROIDSDK:-$ANDROID_SDK_ROOT}"
export ANDROIDNDK="${ANDROIDNDK:-$ANDROIDSDK/ndk/25.2.9519653}"
export ANDROIDAPI=33 NDKAPI=21
version=$(python -c "from core.settings import VERSION; print(VERSION)")

app=$(mktemp -d)
cp -r main.py core ui assets "$app"

args=()
for a in ${ARCHS:-arm64-v8a armeabi-v7a x86_64}; do args+=(--arch "$a"); done
mkdir -p dist
p4a apk --private "$app" --package org.ghostgorge.arrowexodus \
    --name "离阵" --version "$version" --bootstrap sdl2 --dist-name arrowexodus \
    --requirements python3,pygame,pyjnius --permission android.permission.VIBRATE \
    --local-recipes "$PWD/android/recipes" \
    --orientation landscape --orientation landscape-reverse \
    --manifest-orientation sensorLandscape \
    --icon "$PWD/android/icon.png" --presplash "$PWD/android/presplash.png" \
    --icon-fg "$PWD/android/icon-fg.png" --icon-bg "$PWD/android/icon-bg.png" \
    --presplash-color "#141826" --android-apptheme "@style/Game" \
    --resource "$PWD/android/res/values/theme.xml:values/theme.xml" \
    --resource "$PWD/android/res/values-v28/theme.xml:values-v28/theme.xml" \
    --android-api 33 --ndk-api 21 "${args[@]}"
mv ./*.apk dist/ArrowExodus.apk
ls -la dist
