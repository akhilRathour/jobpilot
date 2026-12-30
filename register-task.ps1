param([switch]$Remove)
$ErrorActionPreference='Stop'
$name="AI JobPilot - $env:USERNAME"
if ($Remove) { Unregister-ScheduledTask -TaskName $name -Confirm:$false; return }
$user=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$action=New-ScheduledTaskAction -Execute "$PSScriptRoot\.venv\Scripts\pythonw.exe" -Argument '-m pilot serve --no-open' -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -AtLogOn -User $user
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $name -Trigger $trigger -Action $action -Principal $principal -Settings $settings -Force
