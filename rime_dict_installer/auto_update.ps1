# 物种名输入法 - 后台静默词库更新器（Windows / PowerShell 5.1+）
# 由 Windows 计划任务定时调用，无窗口。读在线 manifest，按 SHA256 只下载变化的文件。
# 设计：OSS 主源，失败自动切 GitHub；下载到临时文件校验通过后原子替换；全程写日志。

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$OSS_BASE = 'https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/'
$GH_BASE  = 'https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/'
$MANIFEST_URLS = @($OSS_BASE + 'manifest.json', $GH_BASE + 'manifest.json')

# 解析 Rime 用户目录：优先注册表 RimeUserDir，否则 %APPDATA%\Rime
function Get-RimeDir {
    $dir = $env:APPDATA + '\Rime'
    try {
        $rud = (Get-ItemProperty -Path 'HKCU:\Software\Rime\Weasel' -Name 'RimeUserDir' -ErrorAction Stop).RimeUserDir
        if ($rud -and (Test-Path -LiteralPath $rud)) { $dir = $rud }
    } catch {}
    return $dir
}

$RIME = Get-RimeDir
$LOG  = Join-Path $RIME 'auto_update.log'
$STATE = Join-Path $RIME 'species_update.json'

function Log([string]$msg) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    try { Add-Content -LiteralPath $LOG -Value $line -Encoding UTF8 } catch {}
}

function Get-Sha256([string]$path) {
    try { return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
    catch { return $null }
}

function Fetch-Json([string[]]$urls) {
    foreach ($u in $urls) {
        try {
            Log "  尝试清单源：$u"
            $wc = New-Object Net.WebClient
            $wc.Encoding = [Text.Encoding]::UTF8
            $wc.Headers.Add('User-Agent', 'RimeSpeciesUpdater/3.0')
            $raw = $wc.DownloadString($u)
            $m = $raw | ConvertFrom-Json
            if ($null -eq $m.version -or $null -eq $m.files) { throw '清单格式不正确' }
            return $m
        } catch {
            Log "  清单源失败：$($_.Exception.Message)"
        }
    }
    return $null
}

# 下载单个文件：依次尝试 urls，校验 SHA256，临时文件 + 原子替换
function Download-One([string]$name, $meta) {
    $destDir = if ($meta.target -eq 'config') { $RIME } else { Join-Path $RIME 'build' }
    if (-not (Test-Path -LiteralPath $destDir)) { New-Item -ItemType Directory -Path $destDir -Force | Out-Null }
    $dest = Join-Path $destDir $name
    $tmp  = Join-Path $destDir ('.dl-' + $name + '.' + [Guid]::NewGuid().ToString('N').Substring(0,8))

    foreach ($u in $meta.urls) {
        try {
            $wc = New-Object Net.WebClient
            $wc.Headers.Add('User-Agent', 'RimeSpeciesUpdater/3.0')
            $wc.DownloadFile($u, $tmp)
            $actual = Get-Sha256 $tmp
            if ($actual -ne $meta.sha256.ToLowerInvariant()) {
                throw "SHA256 不符（期望 $($meta.sha256.Substring(0,12))，实际 $($actual.Substring(0,12))）"
            }
            if (Test-Path -LiteralPath $dest) { Copy-Item -LiteralPath $dest -Destination ($dest + '.bak') -Force }
            Move-Item -LiteralPath $tmp -Destination $dest -Force
            if ($name.EndsWith('.bin')) { (Get-Item -LiteralPath $dest).LastWriteTime = Get-Date }
            Log "  ✓ $name"
            return $true
        } catch {
            $srcHost = try { ([uri]$u).Host } catch { '未知源' }
            Log "  ✗ $name 从 $srcHost 失败：$($_.Exception.Message)"
            if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
        }
    }
    return $false
}

function Get-LocalVersion {
    if (Test-Path -LiteralPath $STATE) {
        try { return (Get-Content -LiteralPath $STATE -Raw -Encoding UTF8 | ConvertFrom-Json).version }
        catch {}
    }
    return $null
}

function Save-LocalVersion([string]$version) {
    $obj = [ordered]@{ version = $version; updated_at = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') }
    $obj | ConvertTo-Json | Set-Content -LiteralPath $STATE -Encoding UTF8
}

function Read-ManifestFiles {
    # 本地随包 manifest 作为兜底（当在线源全挂时，至少能判断本地是否一致，不误报更新）
    $local = Join-Path $PSScriptRoot 'manifest.json'
    if (Test-Path -LiteralPath $local) {
        try { return (Get-Content -LiteralPath $local -Raw -Encoding UTF8 | ConvertFrom-Json).files }
        catch {}
    }
    return $null
}

# ==================== 主流程 ====================
Log '===== 检查词库更新 ====='

$m = Fetch-Json $MANIFEST_URLS
if ($null -eq $m) {
    Log '所有在线源不可用，本次跳过（不影响已装词库）'
    exit 0
}
Log "远端版本 $($m.version)；本地版本 $(Get-LocalVersion)"

# 只处理 Windows 平台文件（config + build；跳过 platform=windows 之外的特殊标记）
$toUpdate = @()
foreach ($prop in $m.files.PSObject.Properties) {
    $name = $prop.Name
    $meta = $prop.Value
    if ($meta.platform -eq 'macos') { continue }
    $destDir = if ($meta.target -eq 'config') { $RIME } else { Join-Path $RIME 'build' }
    $dest = Join-Path $destDir $name
    $need = $false
    if (-not (Test-Path -LiteralPath $dest)) { $need = $true }
    elseif ((Get-Item -LiteralPath $dest).Length -ne [int64]$meta.size) { $need = $true }
    elseif ((Get-Sha256 $dest) -ne $meta.sha256.ToLowerInvariant()) { $need = $true }
    if ($need) { $toUpdate += [pscustomobject]@{ name = $name; meta = $meta } }
}

if ($toUpdate.Count -eq 0) {
    Log "已是最新，无需更新"
    exit 0
}

Log "发现 $($toUpdate.Count) 个文件需要更新：$($toUpdate.name -join ', ')"
$fail = 0
foreach ($item in $toUpdate) {
    if (-not (Download-One $item.name $item.meta)) { $fail++ }
}

if ($fail -eq 0) {
    Save-LocalVersion $m.version
    # 词库更新后让输入法重新加载：重启 WeaselServer
    try {
        $srv = $null
        foreach ($d in @('C:\Program Files\Rime\weasel-0.17.4', 'C:\Program Files (x86)\Rime\weasel-0.17.4')) {
            if (Test-Path -LiteralPath (Join-Path $d 'WeaselServer.exe')) { $srv = Join-Path $d 'WeaselServer.exe'; break }
        }
        if (-not $srv) {
            $srv = (Get-Process WeaselServer -ErrorAction SilentlyContinue | Select-Object -First 1).Path
        }
        if ($srv) {
            Stop-Process -Name WeaselServer -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
            Start-Process -FilePath $srv -WindowStyle Hidden
            Log '已重启输入法服务使词库生效'
        }
    } catch { Log "重启输入法失败（不影响文件更新）：$($_.Exception.Message)" }
    Log "✓ 词库已更新到 $($m.version)"
} else {
    Log "⚠ $fail 个文件更新失败，下次计划任务会重试"
}
