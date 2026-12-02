# ------------------------------------------------------------------------------
# Flash one of the two images with CMSIS-DAP + OpenOCD.
#
#   powershell -ExecutionPolicy Bypass -File tools\flash_openocd.ps1
#   powershell -ExecutionPolicy Bypass -File tools\flash_openocd.ps1 -Variant 4s
#
# The OpenOCD bundled with STM32CubeIDE 2.2.0 ships without target scripts, so
# -Scripts must point at a full OpenOCD installation, for example:
#
#   ...\flash_openocd.ps1 -OpenOcd "C:\OpenOCD\bin\openocd.exe" `
#                         -Scripts "C:\OpenOCD\share\openocd\scripts"
#
# In CubeIDE, just press Run: it uses "08-10_02_PWM_BreathingLED Debug.cfg".
# ------------------------------------------------------------------------------
param(
    [ValidateSet('2s', '4s', 'demo')]
    [string]$Variant = '2s',
    [string]$Elf = '',
    [string]$OpenOcd = '',
    [string]$Scripts = '',
    [switch]$VerifyOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if (-not $Elf) {
    $dir = switch ($Variant) {
        '4s'   { 'build4s' }
        'demo' { 'build_demo' }
        default { 'build' }
    }
    $Elf = Join-Path $root "$dir\08-10_02_PWM_BreathingLED.elf"
}
if (-not (Test-Path $Elf)) { throw "ELF not found: $Elf  (run tools\build_firmware.ps1 first)" }

if (-not $OpenOcd) {
    $bundled = 'C:\ST\STM32CubeIDE_2.2.0\STM32CubeIDE\plugins\com.st.stm32cube.ide.mcu.externaltools.openocd.win32_2.4.500.202604080855\tools\bin\openocd.exe'
    if (Test-Path $bundled) { $OpenOcd = $bundled }
}
if (-not $OpenOcd) { throw "-OpenOcd not given and no CubeIDE OpenOCD found" }
if (-not $Scripts) {
    throw @"
-Scripts is required: the CubeIDE OpenOCD has no target scripts.
Point it at a full OpenOCD install, or use CubeIDE's Run button instead.
"@
}

$cfg = Join-Path $root 'tools\cmsis-dap.cfg'
$action = if ($VerifyOnly) { 'verify reset exit' } else { 'program "' + $Elf + '" verify reset exit' }

Write-Host "OpenOCD : $OpenOcd"
Write-Host "Scripts : $Scripts"
Write-Host "ELF     : $Elf"
Write-Host "Action  : $action"

& $OpenOcd -s $Scripts -f $cfg -c 'init' -c 'cmsis-dap quirk enable' -c $action
if ($LASTEXITCODE -ne 0) { throw "OpenOCD exited with $LASTEXITCODE" }

Write-Host "Download finished. The LED must breathe on its own without the debugger."
