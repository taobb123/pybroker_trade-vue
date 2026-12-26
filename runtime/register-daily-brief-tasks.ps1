# 注册本机复盘简报定时任务：每天 18:50 生成，失败则 19:30 重试。
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$work = Join-Path $root 'A_stocks\ma_strategy_project\pybroker_integration'
$script = Join-Path $work 'scripts\run_daily_brief.ps1'
if (-not (Test-Path -LiteralPath $script)) {
    throw "找不到简报脚本：$script"
}

function Register-BriefTask {
    param(
        [string]$Name,
        [string]$Time,
        [string]$ArgumentTail,
        [string]$Description
    )
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"$ArgumentTail" -WorkingDirectory $work
    $trigger = New-ScheduledTaskTrigger -Daily -At $Time
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 40) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description $Description -Force | Out-Null
    Write-Host "已注册 $Name  每天 $Time"
}

Register-BriefTask -Name '复盘简报1850' -Time '18:50' -ArgumentTail '' -Description '每个交易日18:50生成当日收盘复盘简报。非交易日由脚本跳过。错过时间后开机补跑。'
Register-BriefTask -Name '复盘简报1930重试' -Time '19:30' -ArgumentTail ' -Retry' -Description '若当天18:50复盘简报未成功，19:30再跑一次。'
