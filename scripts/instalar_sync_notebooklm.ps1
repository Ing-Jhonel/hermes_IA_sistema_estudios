param([Parameter(Mandatory = $true)][string]$Python)
$ErrorActionPreference = 'Stop'
$pythonw = Join-Path (Split-Path $Python -Parent) 'pythonw.exe'
$script = Join-Path $PSScriptRoot 'notebook_sync.py'
foreach ($file in @($Python, $pythonw, $script)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "No existe: $file" }
}
$name = 'Hermes Estudios - Moodle a NotebookLM'
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$cmd = [Security.SecurityElement]::Escape($pythonw)
$argsXml = [Security.SecurityElement]::Escape(('-B "{0}"' -f $script))
$work = [Security.SecurityElement]::Escape((Split-Path $PSScriptRoot -Parent))
$when = (Get-Date).AddHours(1).ToString('yyyy-MM-ddTHH:mm:ss')
$xml = @"
<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Importa archivos publicados de Moodle sin llamar a un modelo de IA.</Description></RegistrationInfo>
  <Triggers><TimeTrigger><Repetition><Interval>PT1H</Interval></Repetition><StartBoundary>$when</StartBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>
  <Principals><Principal id="Account"><UserId>$sid</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><Enabled>true</Enabled><ExecutionTimeLimit>PT45M</ExecutionTimeLimit></Settings>
  <Actions Context="Account"><Exec><Command>$cmd</Command><Arguments>$argsXml</Arguments><WorkingDirectory>$work</WorkingDirectory></Exec></Actions>
</Task>
"@
Register-ScheduledTask -TaskName $name -Xml $xml -User $user -Force | Out-Null
$installed = Get-ScheduledTask -TaskName $name
$info = Get-ScheduledTaskInfo -TaskName $name
if ($installed.State -eq 'Disabled' -or $installed.Actions.Execute -ne $pythonw -or $installed.Triggers.Repetition.Interval -ne 'PT1H') {
    throw 'La tarea registrada no coincide con la configuracion esperada.'
}
[pscustomobject]@{Tarea=$installed.TaskName; Estado=$installed.State.ToString(); Siguiente=$info.NextRunTime.ToString('o'); Intervalo=$installed.Triggers.Repetition.Interval; Ejecutable=$installed.Actions.Execute; Argumentos=$installed.Actions.Arguments} | ConvertTo-Json -Compress
