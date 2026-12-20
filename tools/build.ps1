# 打包成免装 Python 的版本，产物在 dist\clawd-jetpack 和 dist\clawd-jetpack-windows.zip
# 需要先：pip install pyinstaller pillow
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
python tools\make_icon.py build-icon.ico
$common = "--noconfirm", "--clean", "--log-level", "ERROR", "--specpath", "build", "--workpath", "build"
# 钩子单独打包：体积小、启动快。一份带控制台，一份不带
python -m PyInstaller @common --onedir --console --name clawd_hook --distpath build\h1 clawd_hook.py
python -m PyInstaller @common --onedir --windowed --name clawd_hookw --distpath build\h2 clawd_hook.py
python -m PyInstaller @common --onedir --windowed --name clawd-jetpack --icon "$PWD\build-icon.ico" --add-data "$PWD\clawd_hook_dsh.mjs;." --distpath dist clawd.pyw
if ($LASTEXITCODE) { throw "打包失败" }
$out = "dist\clawd-jetpack"
Copy-Item -Recurse build\h1\clawd_hook "$out\hook"
Copy-Item build\h2\clawd_hookw\clawd_hookw.exe "$out\hook"
Copy-Item LICENSE, NOTICE.md, README.md "$out" -ErrorAction SilentlyContinue
Remove-Item build-icon.ico
Compress-Archive -Force $out dist\clawd-jetpack-windows.zip
