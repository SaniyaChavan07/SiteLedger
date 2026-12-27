#Requires -RunAsAdministrator
$nssm = "C:\Users\Sam\Desktop\Expense\tools\nssm\nssm.exe"

# Patch backend AppParameters
& $nssm set SiteLedger-Backend AppParameters "app.main:app --host 127.0.0.1 --port 8000 --workers 1"

# Patch frontend AppParameters
$py     = "C:\Users\Sam\Desktop\Expense\backend\venv\Scripts\python.exe"
$script = "C:\Users\Sam\Desktop\Expense\tools\serve_frontend.py"
$dist   = "C:\Users\Sam\Desktop\Expense\frontend\dist"
& $nssm set SiteLedger-Frontend Application   $py
& $nssm set SiteLedger-Frontend AppParameters "`"$script`" `"$dist`""

# Start both
Start-Service SiteLedger-Backend
Start-Sleep -Seconds 3
Start-Service SiteLedger-Frontend

Get-Service SiteLedger-Backend, SiteLedger-Frontend |
    Format-Table Name, Status -AutoSize
