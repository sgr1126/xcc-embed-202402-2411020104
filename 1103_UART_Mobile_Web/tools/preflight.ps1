# ------------------------------------------------------------------------------
# Pre-flight check before the hardware test.  Read only: it opens no port and
# changes nothing, it only tells you what is ready and what is not.
#
#   powershell -ExecutionPolicy Bypass -File tools\preflight.ps1
#
# Checks: COM ports, hotspot IP/subnet, network category, firewall verdict for
# 8765, whether the gateway is already listening, and the exact phone URL.
# ------------------------------------------------------------------------------
$ErrorActionPreference = 'SilentlyContinue'

function Line($label, $value, $ok) {
    $mark = if ($ok -eq $null) { '  ' } elseif ($ok) { 'OK' } else { '!!' }
    Write-Host ("[{0}] {1,-22} {2}" -f $mark, $label, $value)
}

Write-Host "=== 1103_UART_Mobile_Web pre-flight ==="
Write-Host ""

# --- 1. serial ports -----------------------------------------------------------
$ports = @()
$key = 'HKLM:\HARDWARE\DEVICEMAP\SERIALCOMM'
if (Test-Path $key) {
    $ports = (Get-ItemProperty $key).PSObject.Properties |
        Where-Object { $_.Name -notlike 'PS*' } |
        ForEach-Object { $_.Value }
}
$pnp = Get-CimInstance Win32_PnPEntity -Filter "Name LIKE '%(COM%'" |
    Select-Object Name, Status

if ($ports.Count -gt 0) {
    Line 'COM ports' ($ports -join ', ') $true
    foreach ($p in $pnp) { Write-Host ("         " + $p.Name) }
    Line 'board present' 'as above: pick the USB serial one (not Bluetooth)' $true
}
else {
    Line 'COM ports' 'none - the board is not plugged in' $false
}

# --- 2. network ----------------------------------------------------------------
$wlan = Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    Select-Object -First 1
if ($wlan) {
    Line 'PC address' ("{0}/{1} on {2}" -f $wlan.IPAddress, $wlan.PrefixLength, $wlan.InterfaceAlias) $true
    $gw = (Get-NetRoute -DestinationPrefix '0.0.0.0/0' |
        Where-Object { $_.InterfaceIndex -eq $wlan.InterfaceIndex } |
        Select-Object -First 1).NextHop
    Line 'default gateway' "$gw  (the phone that runs the hotspot)" $true
}
else {
    Line 'PC address' 'no LAN/Wi-Fi address - connect to the hotspot first' $false
}

$profile = Get-NetConnectionProfile | Select-Object -First 1
if ($profile) {
    $cat = $profile.NetworkCategory
    Line 'network category' ("{0}  ({1})" -f $cat, $profile.Name) ($cat -eq 'Private')
    if ($cat -ne 'Private') {
        Write-Host "         Public network: inbound is default-block, the firewall line below says"
        Write-Host "         whether an allow rule actually covers 8765 on this profile."
    }
}

# --- 3. firewall verdict for 8765 ---------------------------------------------
# Query by name only and classify in PowerShell: the -Direction/-Action
# parameter filters of Get-NetFirewallRule return nothing on this build even
# when matching rules exist (a false negative that would wrongly blame the
# firewall), so filter client-side instead.
$rules = @()
foreach ($n in @('1103_UART_Mobile_Web*', 'python.exe')) {
    $rules += @(Get-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue)
}

$pythonPath = (Get-Command python -ErrorAction SilentlyContinue).Source
$publicAllow = @($rules | Where-Object {
        $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' -and $_.Action -eq 'Allow' -and
        ([string]$_.Profile -match 'Any|Public')
    })
$portAllow = @($rules | Where-Object {
        $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' -and $_.Action -eq 'Allow' -and
        ([string]$_.Profile -match 'Any|Public') -and
        ((($_ | Get-NetFirewallPortFilter).LocalPort) -contains '8765')
    })

if ($publicAllow.Count -gt 0 -or $portAllow.Count -gt 0) {
    $which = if ($portAllow.Count -gt 0) { 'port 8765 rule' } else { 'program rule for python.exe' }
    Line 'firewall 8765' "allowed on Public/Any ($which)" $true
}
else {
    Line 'firewall 8765' 'no allow rule covering Public - the phone will time out' $false
    Write-Host "         run: powershell -ExecutionPolicy Bypass -File tools\allow_firewall.ps1"
}

if ($pythonPath) {
    $coversPath = @($publicAllow | Where-Object {
            (($_ | Get-NetFirewallApplicationFilter).Program) -eq $pythonPath
        }).Count -gt 0
    if ($publicAllow.Count -gt 0) {
        Line 'rule matches python' ("{0}  ({1})" -f $pythonPath, $(if ($coversPath) { 'yes' } else { 'NO - different python' })) $coversPath
    }
}

# --- 4. gateway running? -------------------------------------------------------
$listening = Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8765, 8766, 9000 } |
    Select-Object LocalAddress, LocalPort
if ($listening) {
    Line 'gateway' (($listening | ForEach-Object { "$($_.LocalAddress):$($_.LocalPort)" }) -join ', ') $true
}
else {
    Line 'gateway' 'not running yet' $null
}

# --- 5. what to do next --------------------------------------------------------
Write-Host ""
if ($wlan) {
    Write-Host "Phone URL : http://$($wlan.IPAddress):8765/"
    Write-Host "Loopback  : http://127.0.0.1:8766/   (PC only, never from the phone)"
    Write-Host "Raw lines : telnet $($wlan.IPAddress) 9000"
}
Write-Host ""
Write-Host "Start the gateway (one of):"
Write-Host "  python host\gateway.py --serial COM7"
Write-Host "  python host\gateway.py --simulate"
Write-Host ""
Write-Host "On the board, after flashing: LCD must keep running with the PC gateway closed;"
Write-Host "that is the T1 check and it must pass before anything else."
