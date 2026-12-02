# ------------------------------------------------------------------------------
# One-time firewall fix so the phone can reach the gateway on 8765 (and the raw
# line stream on 9000) while the hotspot network is classified as "Public".
#
# Why it is needed: this machine already has inbound allow rules for python.exe
# but they are Private-profile only, while the phone hotspot is Public.  Windows
# therefore drops the phone's connection even though the server is listening.
#
# Run it once, elevated:
#   powershell -ExecutionPolicy Bypass -File tools\allow_firewall.ps1
#   powershell -ExecutionPolicy Bypass -File tools\allow_firewall.ps1 -MakePrivate
#
# -MakePrivate additionally marks the hotspot network as Private, which is the
# other way to let the existing python rules apply.  It changes a system-wide
# network setting, so it is off by default.
# ------------------------------------------------------------------------------
param(
    [switch]$MakePrivate,
    [int[]]$Ports = @(8765, 9000),
    [string]$InterfaceAlias = 'WLAN'
)

$ErrorActionPreference = 'Stop'

# --- self elevate (UAC) --------------------------------------------------------
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Not elevated: asking for administrator rights ..."
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    if ($MakePrivate) { $argList += '-MakePrivate' }
    $ports = ($Ports | ForEach-Object { $_ }) -join ','
    $argList += @('-Ports', $ports, '-InterfaceAlias', $InterfaceAlias)
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $argList
    return
}

Write-Host "Elevated. Adding inbound TCP rules for: $($Ports -join ', ')"

foreach ($port in $Ports) {
    $name = "1103_UART_Mobile_Web TCP $port"
    $existing = Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "  rule exists, refreshing: $name"
        Remove-NetFirewallRule -DisplayName $name
    }
    New-NetFirewallRule -DisplayName $name `
        -Description 'DHT11 serial-to-web gateway (phone access on the hotspot)' `
        -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -Profile Any | Out-Null
    Write-Host "  added: $name (TCP $port, all profiles)"
}

if ($MakePrivate) {
    $profile = Get-NetConnectionProfile -InterfaceAlias $InterfaceAlias -ErrorAction SilentlyContinue
    if ($null -eq $profile) {
        Write-Warning "interface '$InterfaceAlias' has no connection profile; skipped -MakePrivate"
    }
    elseif ($profile.NetworkCategory -ne 'Private') {
        Set-NetConnectionProfile -InterfaceAlias $InterfaceAlias -NetworkCategory Private
        Write-Host "  network '$($profile.Name)' switched to Private"
    }
    else {
        Write-Host "  network already Private"
    }
}

Write-Host ""
Write-Host "Current inbound allow rules:"
Get-NetFirewallRule -DisplayName '1103_UART_Mobile_Web*' |
    Select-Object DisplayName, Profile, Direction, Action, Enabled |
    Format-Table -AutoSize

$ip = (Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -like '192.168.*' -or $_.IPAddress -like '172.2*' -or $_.IPAddress -like '10.*' } |
    Select-Object -First 1).IPAddress
Write-Host "Phone URL: http://${ip}:8765/   (start the gateway first)"
Write-Host "Test from the phone; if it still fails, check the hotspot client isolation setting."
