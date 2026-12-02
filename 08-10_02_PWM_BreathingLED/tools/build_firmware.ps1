# ------------------------------------------------------------------------------
# Rebuild 08-10_02_PWM_BreathingLED with the toolchain that ships with
# STM32CubeIDE 2.2.0 (GNU Arm 14.3.1 + the make/sh bundle).  Nothing is
# installed on the machine.
#
#   powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1
#   powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1 -Variant 4s
#   powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1 -Variant both
# ------------------------------------------------------------------------------
param(
    [ValidateSet('2s', '4s', 'demo', 'both')]
    [string]$Variant = '2s'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$ide  = 'C:\ST\STM32CubeIDE_2.2.0\STM32CubeIDE\plugins'
$gcc  = Join-Path $ide 'com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.14.3.rel1.win32_1.0.100.202602081740\tools\bin'
$make = Join-Path $ide 'com.st.stm32cube.ide.mcu.externaltools.make.win32_2.2.200.202604021615\tools\bin'

foreach ($dir in @($gcc, $make)) {
    if (-not (Test-Path $dir)) { throw "tool folder missing: $dir" }
}
$env:PATH = "$gcc;$make;$env:PATH"

$makeExe = Join-Path $make 'make.exe'
switch ($Variant) {
    'both' { & $makeExe -C $root both }
    '4s'   { & $makeExe -C $root VARIANT=4s }
    'demo' { & $makeExe -C $root VARIANT=demo }
    default { & $makeExe -C $root }
}
if ($LASTEXITCODE -ne 0) { throw "build failed with exit code $LASTEXITCODE" }

if ($Variant -eq 'both') {
    Copy-Item (Join-Path $root 'build4s\08-10_02_PWM_BreathingLED.hex') `
              (Join-Path $root 'build\08-10_02_PWM_BreathingLED_4s.hex') -Force
}
if ($Variant -eq 'demo') {
    Copy-Item (Join-Path $root 'build_demo\08-10_02_PWM_BreathingLED.hex') `
              (Join-Path $root 'build\08-10_02_PWM_BreathingLED_demo.hex') -Force
}

Get-ChildItem $root -Directory | Where-Object { $_.Name -like 'build*' } | ForEach-Object {
    Get-ChildItem $_.FullName -File -Filter '*.hex' | Select-Object @{n='Image';e={$_.FullName.Substring($root.Length+1)}},Length
} | Format-Table -AutoSize
