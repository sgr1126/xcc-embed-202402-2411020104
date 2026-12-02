# ------------------------------------------------------------------------------
# Rebuild 1103_UART_Mobile_Web exactly as the report's evidence describes.
#
# Adds the two tool folders shipped with STM32CubeIDE 2.2.0 (GNU Arm 14.3.1 and
# the make/sh/rm bundle) to PATH, then runs make.  Nothing is installed.
#
#   powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1
# ------------------------------------------------------------------------------
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot

$ide  = 'C:\ST\STM32CubeIDE_2.2.0\STM32CubeIDE\plugins'
$gcc  = Join-Path $ide 'com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.14.3.rel1.win32_1.0.100.202602081740\tools\bin'
$make = Join-Path $ide 'com.st.stm32cube.ide.mcu.externaltools.make.win32_2.2.200.202604021615\tools\bin'

foreach ($dir in @($gcc, $make)) {
    if (-not (Test-Path $dir)) { throw "tool folder missing: $dir" }
}

$env:PATH = "$gcc;$make;$env:PATH"

& (Join-Path $make 'make.exe') -C $root -j8 @args
if ($LASTEXITCODE -ne 0) { throw "build failed with exit code $LASTEXITCODE" }

Get-ChildItem (Join-Path $root 'build') -File |
    Where-Object { $_.Extension -in '.elf', '.hex', '.bin', '.map' } |
    Select-Object Name, Length, LastWriteTime |
    Format-Table -AutoSize
