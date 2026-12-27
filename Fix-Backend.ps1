#Requires -RunAsAdministrator
$nssm    = "C:\Users\Sam\Desktop\Expense\tools\nssm\nssm.exe"
$uvicorn = "C:\Users\Sam\Desktop\Expense\backend\venv\Scripts\uvicorn.exe"
$workdir = "C:\Users\Sam\Desktop\Expense\backend"
$logdir  = "C:\Users\Sam\Desktop\Expense\logs"

# 1. Kill and remove the broken service
& $nssm stop   SiteLedger-Backend confirm
& $nssm remove SiteLedger-Backend confirm

# 2. Clear the stale log so we see fresh output
Clear-Content "$logdir\backend-stderr.log" -ErrorAction SilentlyContinue
Clear-Content "$logdir\backend-stdout.log" -ErrorAction SilentlyContinue

# 3. Re-register cleanly — exe only at install time, args via set
& $nssm install SiteLedger-Backend $uvicorn
& $nssm set SiteLedger-Backend AppParameters  "app.main:app --host 127.0.0.1 --port 8000 --workers 1"
& $nssm set SiteLedger-Backend AppDirectory   $workdir
& $nssm set SiteLedger-Backend AppStdout      "$logdir\backend-stdout.log"
& $nssm set SiteLedger-Backend AppStderr      "$logdir\backend-stderr.log"
& $nssm set SiteLedger-Backend AppRotateFiles 1
& $nssm set SiteLedger-Backend AppRotateBytes 5242880
& $nssm set SiteLedger-Backend Start          SERVICE_AUTO_START
& $nssm set SiteLedger-Backend ObjectName     LocalSystem

# 4. Start and wait a moment for it to settle
Start-Service SiteLedger-Backend
Start-Sleep -Seconds 5

# 5. Report status and last log lines
Get-Service SiteLedger-Backend | Format-Table Name, Status -AutoSize

Write-Host "`n-- backend-stderr.log (last 20 lines) --" -ForegroundColor Yellow
Get-Content "$logdir\backend-stderr.log" -Tail 20 -ErrorAction SilentlyContinue

Write-Host "`n-- backend-stdout.log (last 20 lines) --" -ForegroundColor Yellow
Get-Content "$logdir\backend-stdout.log" -Tail 20 -ErrorAction SilentlyContinue
