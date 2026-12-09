# 注册词库后台自动更新（由一键安装.bat 调用）
# 复制更新器到 Rime 目录，注册计划任务：登录时 + 每1小时，静默运行；并立即检查一次。
$ErrorActionPreference = 'Stop'

$src = $PSScriptRoot
$rime = $env:APPDATA + '\Rime'
if (-not (Test-Path -LiteralPath $rime)) { New-Item -ItemType Directory -Path $rime -Force | Out-Null }

$upd    = Join-Path $rime 'auto_update.ps1'
$runner = Join-Path $rime '自动更新.bat'
Copy-Item -LiteralPath (Join-Path $src 'auto_update.ps1') -Destination $upd -Force
Copy-Item -LiteralPath (Join-Path $src '自动更新.bat')    -Destination $runner -Force

# 计划任务动作：静默调用 runner bat
$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $upd + '"')

$onLogon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$hourly  = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) `
           -RepetitionInterval (New-TimeSpan -Hours 1)
$triggers = @($onLogon, $hourly)

$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -Hidden

$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

foreach ($name in @('RimeSpeciesDictAutoUpdate')) {
    try {
        Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers `
            -Settings $settings -Principal $principal -Force -ErrorAction Stop | Out-Null
    } catch {
        # 老系统不支持某些参数时，回退到 schtasks
        $tr = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $upd + '"'
        schtasks /Create /TN $name /TR ("powershell.exe " + $tr) /SC HOURLY /MO 1 /F 2>$null
        schtasks /Create /TN ($name + 'Logon') /TR ("powershell.exe " + $tr) /SC ONLOGON /F 2>$null
    }
}

# 立即静默检查一次
Start-Process -FilePath 'powershell.exe' -ArgumentList @(
    '-NoProfile','-ExecutionPolicy','Bypass','-WindowStyle','Hidden','-File', ('"' + $upd + '"')
) -WindowStyle Hidden
