# Build the Gaokao 2027 firmware (ESP32-P4-Nano + W700 7-inch).
$env:MSYSTEM = $null
if (-not $env:IDF_TOOLS_PATH) { $env:IDF_TOOLS_PATH="C:\Espressif\tools" }
if (-not $env:IDF_PYTHON_ENV_PATH) { $env:IDF_PYTHON_ENV_PATH="C:\Espressif\tools\python\v6.1.1\venv" }
if (-not $env:IDF_PATH) { $env:IDF_PATH="C:\esp\v6.1.1\esp-idf" }
if (-not $env:ESP_IDF_VERSION) { $env:ESP_IDF_VERSION="6.1" }
$env:IDF_CCACHE_ENABLE="1"
$env:PATH="C:\Espressif\tools\ccache\4.12.1\;C:\Espressif\tools\cmake\4.0.3\bin;C:\Espressif\tools\ninja\1.12.1\;C:\Espressif\tools\riscv32-esp-elf\esp-15.2.0_20251204\riscv32-esp-elf\bin;C:\Espressif\tools\python\v6.1.1\venv\Scripts;C:\Espressif\tools\idf-exe\1.0.3\;$env:PATH"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$build = "$root\build"
if (-not (Test-Path "$build\CMakeCache.txt")) {
  & cmake.exe -S $root -B $build -G Ninja `
    "-DCMAKE_TOOLCHAIN_FILE=$env:IDF_PATH/tools/cmake/toolchain-esp32p4.cmake" `
    -DIDF_TARGET=esp32p4
  if ($LASTEXITCODE -ne 0) { exit 1 }
}
Push-Location $build
& ninja -j 8
$code = $LASTEXITCODE
Pop-Location
exit $code
