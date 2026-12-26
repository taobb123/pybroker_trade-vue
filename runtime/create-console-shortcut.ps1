# 在桌面创建“启动流控制台”快捷方式，启动后端和 Vue 前端。
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$work = Join-Path $root 'A_stocks\ma_strategy_project\pybroker_integration'
$bat = Join-Path $work '启动流控制台.bat'
if (-not (Test-Path -LiteralPath $bat)) {
    throw "找不到启动脚本：$bat"
}

$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop '启动流控制台.lnk'
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($lnkPath)
$shortcut.TargetPath = $bat
$shortcut.WorkingDirectory = $work
$shortcut.WindowStyle = 1
$shortcut.Description = '启动 Vue 流控制台和本地工作流服务'
$shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,13"
$shortcut.Save()
Write-Host "已创建快捷方式：$lnkPath"
