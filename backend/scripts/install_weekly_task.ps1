$ErrorActionPreference = "Stop"

# This installer assumes the repository is at C:\F1 and Phase 1's virtual
# environment is C:\F1\env. It also works if the repository is moved, provided
# the same env\Scripts\python.exe layout is retained.
$BackendDir = Split-Path -Parent $PSScriptRoot
$ProjectRoot = Split-Path -Parent $BackendDir
$PythonExe = Join-Path $ProjectRoot "env\Scripts\python.exe"
$PipelineScript = Join-Path $BackendDir "updates\weekly_pipeline.py"
$TaskName = "Formula1-Weekly-Data-Refresh"

if (-not (Test-Path $PythonExe)) {
    throw "Virtual-environment Python not found: $PythonExe. Create/activate env first."
}

if (-not (Test-Path $PipelineScript)) {
    throw "Weekly pipeline script not found: $PipelineScript"
}

$Action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "`"$PipelineScript`"" `
    -WorkingDirectory $BackendDir

# Sundays at 06:00 in the Windows machine's local timezone.
$Trigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek Sunday `
    -At "6:00AM"

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -WakeToRun `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

# Runs as the current Windows user, without saving a password.
# The user must be logged on for an Interactive task to run.
$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Principal = New-ScheduledTaskPrincipal `
    -UserId $CurrentUser `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Refresh Formula-1 Firestore data weekly: profiles, standings, schedule and news." `
    -Force | Out-Null

Write-Host ""
Write-Host "Installed scheduled task: $TaskName" -ForegroundColor Green
Write-Host "Schedule: Every Sunday at 06:00 (Windows local time)"
Write-Host "Python: $PythonExe"
Write-Host "Pipeline: $PipelineScript"
Write-Host ""
Write-Host "To run it now:"
Write-Host "Start-ScheduledTask -TaskName '$TaskName'"
Write-Host ""
Write-Host "To inspect it:"
Write-Host "Get-ScheduledTaskInfo -TaskName '$TaskName'"
Write-Host ""
Write-Host "Logs are written to: $BackendDir\logs"
Write-Host "Note: Windows must be awake (or support WakeToRun) and your user must be logged in."
