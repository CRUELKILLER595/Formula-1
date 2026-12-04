$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Runner = Join-Path $RepoRoot 'run_trackside_weekly.bat'
$Python = Join-Path $RepoRoot 'env\Scripts\python.exe'
$Pipeline = Join-Path $RepoRoot 'backend\updates\weekly_pipeline.py'
$Adc = Join-Path $env:APPDATA 'gcloud\application_default_credentials.json'

foreach ($Required in @($Runner, $Python, $Pipeline, $Adc)) {
    if (-not (Test-Path $Required)) { throw "Required file not found: $Required" }
}

$TaskName = 'TrackSide-Weekly-Data-Refresh'
$Action = New-ScheduledTaskAction -Execute $Runner -WorkingDirectory $RepoRoot
# Windows local time: Monday at 08:30. StartWhenAvailable catches up after a missed trigger.
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At '8:30AM'
$Principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Highest
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
$Description = 'Refresh TrackSide Firestore data, derived driver/team history, news retention and local ChromaDB embeddings every Monday at 08:30 local time.'

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Description $Description -Force | Out-Null
Write-Host "Installed task: $TaskName" -ForegroundColor Green
Write-Host 'Schedule: Every Monday at 08:30 (Windows local time).'
Write-Host 'The task runs as your current Windows user and uses that user''s Google ADC file.'
Write-Host 'Run the preflight now: .\run_trackside_weekly.bat --check-only'
Write-Host "To run manually: Start-ScheduledTask -TaskName 'TrackSide-Weekly-Data-Refresh'"
