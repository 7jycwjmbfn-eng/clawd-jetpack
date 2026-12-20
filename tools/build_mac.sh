#!/bin/bash
# 打包 Mac 版，产物在 dist/Clawd Jetpack.app 和 dist/clawd-jetpack-mac-<芯片>.zip
# 需要先：pip install pyinstaller pillow
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/make_icon.py build-icon.icns
common=(--noconfirm --clean --log-level ERROR --specpath build --workpath build --onedir)
python3 -m PyInstaller "${common[@]}" --console --name clawd_hook --distpath build/h1 clawd_hook.py
python3 -m PyInstaller "${common[@]}" --windowed --name "Clawd Jetpack" --icon "$PWD/build-icon.icns" \
  --osx-bundle-identifier io.github.clawd-jetpack --add-data "$PWD/clawd_hook_dsh.mjs:." --distpath dist clawd.pyw
rm -rf build-icon.icns "dist/Clawd Jetpack"
app="dist/Clawd Jetpack.app"
cp -R build/h1/clawd_hook "$app/Contents/Resources/hook"
cp LICENSE NOTICE.md "$app/Contents/Resources/"
plutil -replace LSUIElement -bool true "$app/Contents/Info.plist"     # 不占程序坞
version=${CLAWD_VERSION:-0.3.0}
plutil -replace CFBundleShortVersionString -string "$version" "$app/Contents/Info.plist"
codesign --force --deep --sign - "$app"                                # 临时签名，没有公证
codesign --verify --deep --strict "$app"
ditto -c -k --keepParent "$app" "dist/clawd-jetpack-mac-$(uname -m).zip"
