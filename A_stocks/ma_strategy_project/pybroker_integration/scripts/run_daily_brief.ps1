# 交易日收盘复盘简报。
# 默认直接生成；-Retry 只在当天 18:50 没有成功时再跑（供 19:30 任务使用）。
param([switch]$Retry)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pythonCandidates = @(
    (Join-Path $root '.venv\Scripts\python.exe'),
    (Join-Path $env:LocalAppData 'Programs\Python\Python312\python.exe'),
    'C:\Program Files\Python312\python.exe'
)
$python = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notmatch 'WindowsApps') { $python = $cmd.Source }
}
$statusDir = Join-Path $root '.cache\daily_brief'
$statusPath = Join-Path $statusDir 'scheduler_status.json'
$logPath = Join-Path $root 'reports\lianban_brief_scheduler.log'
New-Item -ItemType Directory -Force -Path $statusDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $logPath) | Out-Null

function Write-SchedulerLog([string]$Message) {
    $line = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $Message
    Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
}

function Get-ShanghaiDate {
    [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTime]::UtcNow, 'China Standard Time').ToString('yyyy-MM-dd')
}

$today = Get-ShanghaiDate
if ($Retry -and (Test-Path -LiteralPath $statusPath)) {
    try {
        $prev = Get-Content -LiteralPath $statusPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($prev.date -eq $today -and [int]$prev.exitCode -eq 0) {
            Write-SchedulerLog "19:30 跳过：当天简报已在 $($prev.ranAt) 成功"
            exit 0
        }
    } catch {
        Write-SchedulerLog "读取上次状态失败，19:30 仍会重跑：$($_.Exception.Message)"
    }
}

if (-not (Test-Path -LiteralPath $python)) {
    Write-SchedulerLog "找不到 Python：$python"
    exit 1
}

$env:PYTHONIOENCODING = 'utf-8'
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
Push-Location $root
try {
    & $python 'lianban_daily_brief.py'
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($null -eq $code) { $code = 1 }

@{
    date     = $today
    exitCode = [int]$code
    ranAt    = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    retry    = [bool]$Retry
} | ConvertTo-Json | Set-Content -LiteralPath $statusPath -Encoding UTF8

$label = if ($Retry) { '19:30 重跑' } else { '18:50 运行' }
Write-SchedulerLog "$label 结束，退出码 $code"
exit $code
