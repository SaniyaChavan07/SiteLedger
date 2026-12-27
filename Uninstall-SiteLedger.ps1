#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Removes SiteLedger Windows Services (does NOT delete application files).
#>

$NssmExe  = Join-Path $PSScriptRoot 'tools\nssm\nssm.exe'
$Services = 'SiteLedger-Backend', 'SiteLedger-Frontend'

foreach ($svc in $Services) {
    if (Get-Service $svc -ErrorAction SilentlyContinue) {
        & $NssmExe stop   $svc confirm
        & $NssmExe remove $svc confirm
        Write-Host "Removed: $svc"
    } else {
        Write-Host "Not found: $svc"
    }
}
