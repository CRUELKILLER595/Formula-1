$TaskName = "Formula1-Weekly-Data-Refresh"

Unregister-ScheduledTask `
    -TaskName $TaskName `
    -Confirm:$false `
    -ErrorAction SilentlyContinue

Write-Host "Removed scheduled task: $TaskName"
