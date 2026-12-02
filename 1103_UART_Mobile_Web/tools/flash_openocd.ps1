# ------------------------------------------------------------------------------
# Flash build\1103_UART_Mobile_Web.elf with CMSIS-DAP + OpenOCD.
#
# STM32CubeIDE's Run button is the primary path; this script exists for a
# head-less/CI style download and mirrors the teacher manual's command:
#
#   openocd -s <scripts> -f cmsis-dap.cfg -c "init" -c "cmsis-dap quirk enable"
#           -c "program <elf> verify reset exit"
#
# The OpenOCD shipped inside STM32CubeIDE 2.2.0 has no target scripts, so
# -OpenOcd and -Scripts must point at a full OpenOCD installation:
#
#   powershell -ExecutionPolicy Bypass -File tools\flash_openocd.ps1 `
#       -OpenOcd "C:\OpenOCD\bin\openocd.exe" -Scripts "C:\OpenOCD\share\openocd\scripts"
# ------------------------------------------------------------------------------
param(
    [string]$Elf = "",
    [string]$OpenOcd = "",
    [string]$Scripts = "",
    [switch]$VerifyOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if (-not $Elf) { $Elf = Join-Path $root 'build\1103_UART_Mobile_Web.elf' }
if (-not (Test-Path $Elf)) { throw "ELF not found: $Elf  (run tools\build_firmware.ps1 first)" }

if (-not $OpenOcd) {
    $bundled = 'C:\ST\STM32CubeIDE_2.2.0\STM32CubeIDE\plugins\com.st.stm32cube.ide.mcu.externaltools.openocd.win32_2.4.500.202604080855\tools\bin\openocd.exe'
    if (Test-Path $bundled) { $OpenOcd = $bundled }
}
if (-not $OpenOcd) { throw "-OpenOcd not given and no CubeIDE OpenOCD found" }
if (-not $Scripts) {
    throw @"
-Scripts is required: CubeIDE's OpenOCD has no target scripts.
Point it at a full OpenOCD install, e.g. C:\OpenOCD\share\openocd\scripts,
or use STM32CubeIDE's Run button instead (recommended, see docs/Lab7_Report.md).
"@
}

$cfg = Join-Path $root 'tools\cmsis-dap.cfg'
$program = if ($VerifyOnly) { 'verify reset exit' } else { 'program "' + $Elf + '" verify reset exit' }

Write-Host "OpenOCD : $OpenOcd"
Write-Host "Scripts : $Scripts"
Write-Host "ELF     : $Elf"
Write-Host "Action  : $program"

& $OpenOcd -s $Scripts -f $cfg -c 'init' -c 'cmsis-dap quirk enable' -c $program
if ($LASTEXITCODE -ne 0) { throw "OpenOCD exited with $LASTEXITCODE" }

Write-Host "Download finished. Watch the LCD: it must keep updating without the debugger attached."
