# 安装时注册 Windows 计划任务：登录时 + 每 1 小时，静默运行词库更新器。
# 由 一键安装.bat 调用；任何失败都不影响安装主流程。
$ErrorActionPreference = 'Stop'

$src = Split-Path -Parent $MyInvocation.MyCommand.Path
$taskName = 'RimeSpeciesDictAutoUpdate'
$taskOnLogon = 'RimeSpeciesDictAutoUpdateOnLogon'

# 目标目录：注册表 RimeUserDir 优先，否则 %APPDATA%\Rime
$rimedir = Join-Path $env:APPDATA 'Rime'
try {
    $rud = (Get-ItemProperty -Path 'HKCU:\Software\Rime\Weasel' -Name 'RimeUserDir' -ErrorAction Stop).RimeUserDir
    if ($rud -and (Test-Path -LiteralPath $rud)) { $rimedir = $rud }
} catch {}

New-Item -ItemType Directory -Path $rimedir -Force | Out-Null
$updaterDst = Join-Path $rimedir 'auto_update.ps1'
$runnerDst  = Join-Path $rimedir '自动更新.bat'
Copy-Item -LiteralPath (Join-Path $src 'auto_update.ps1') -Destination $updaterDst -Force
if (Test-Path -LiteralPath (Join-Path $src '自动更新.bat')) {
    Copy-Item -LiteralPath (Join-Path $src '自动更新.bat') -Destination $runnerDst -Force
}

# runner bat：计划任务调它，避免 schtasks /TR 内嵌引号问题
if (-not (Test-Path -LiteralPath $runnerDst)) {
    $runnerContent = "@echo off`npowershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$updaterDst`"`n"
    Set-Content -LiteralPath $runnerDst -Value $runnerContent -Encoding Default
}

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$updaterDst`""
$triggerHourly = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -Hidden

try {
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $triggerHourly -Settings $settings -Force | Out-Null
} catch {
    # 回退到 schtasks
    schtasks /Create /TN $taskName /TR "`"$runnerDst`"" /SC HOURLY /MO 1 /F | Out-Null
}

$triggerLogon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
try {
    Register-ScheduledTask -TaskName $taskOnLogon -Action $action -Trigger $triggerLogon -Settings $settings -Force | Out-Null
} catch {
    schtasks /Create /TN $taskOnLogon /TR "`"$runnerDst`"" /SC ONLOGON /F | Out-Null
}

# 立即静默检查一次
Start-Process -FilePath 'powershell.exe' -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$updaterDst`"" -WindowStyle Hidden
exit 0
