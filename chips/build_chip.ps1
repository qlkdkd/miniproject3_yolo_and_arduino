# E18-D80NK 커스텀 칩을 WebAssembly(.chip.wasm)로 컴파일한다.
# chip.c 를 고쳤을 때만 다시 실행하면 된다. (wokwi-cli 필요: https://docs.wokwi.com/wokwi-ci/cli-installation)
#   powershell -ExecutionPolicy Bypass -File chips\build_chip.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
wokwi-cli chip compile "$here\e18-d80nk.chip.c" -o "$here\e18-d80nk.chip.wasm"
