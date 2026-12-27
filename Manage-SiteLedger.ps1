#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Manage SiteLedger Windows Services.

.EXAMPLE
    .\Manage-SiteLedger.ps1 start
    .\Manage-SiteLedger.ps1 stop
    .\Manage-SiteLedger.ps1 restart
    .\Manage-SiteLedger.ps1 status
    .\Manage-SiteLedger.ps1 logs
#>

param(
    [ValidateSet('start','stop','restart','status','logs')]
    [string]$Action = 'status'
)

$Services = @('SiteLedger-Backend', 'SiteLedger-Frontend')
$LogDir   = Join-Path $PSScriptRoot 'logs'

switch ($Action) {
    'start' {
        $Services | ForEach-Object { Start-Service $_ ; Write-Host "Started $_" }
    }
    'stop' {
        [array]::Reverse($Services)
        $Services | ForEach-Object { Stop-Service $_ -Force ; Write-Host "Stopped $_" }
    }
    'restart' {
        [array]::Reverse($Services)
        $Services | ForEach-Object { Stop-Service $_ -Force }
        Start-Sleep -Seconds 2
        [array]::Reverse($Services)
        $Services | ForEach-Object { Start-Service $_ ; Write-Host "Started $_" }
    }
    'status' {
        Get-Service $Services | Format-Table Name, Status, StartType -AutoSize
    }
    'logs' {
        if (Test-Path $LogDir) {
            Get-ChildItem $LogDir -Filter '*.log' |
                Sort-Object LastWriteTime -Descending |
                ForEach-Object {
                    Write-Host "`n── $($_.Name) ──" -ForegroundColor Yellow
                    Get-Content $_.FullName -Tail 30
                }
        } else {
            Write-Host "Log directory not found: $LogDir"
        }
    }
}
