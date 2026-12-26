# 在新的 Windows 机器上复原本机运行环境。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File .\runtime\restore-local.ps1
param(
    [switch]$SkipRuntimeInstall,
    [switch]$SkipSchedule,
    [switch]$SkipShortcut
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$app = Join-Path $root 'A_stocks\ma_strategy_project\pybroker_integration'
$venvPython = Join-Path $app '.venv\Scripts\python.exe'
$lock = Join-Path $PSScriptRoot 'requirements-lock.txt'
$front = Join-Path $app 'workflow-platform'
$pipIndex = 'https://pypi.tuna.tsinghua.edu.cn/simple'
$npmRegistry = 'https://registry.npmmirror.com'

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Install-WingetPackage([string]$Id, [string]$Version) {
    if (-not (Test-Command 'winget')) {
        throw "缺少 winget，无法自动安装 $Id。请先安装对应运行时后再执行本脚本。"
    }
    $args = @('install', '--id', $Id, '-e', '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity')
    if ($Version) { $args += @('--version', $Version) }
    Write-Host "正在安装 $Id $Version"
    & winget @args
    if ($LASTEXITCODE -ne 0 -and $Version) {
        Write-Host "指定版本安装失败，改用 $Id 的可用版本"
        & winget install --id $Id -e --accept-package-agreements --accept-source-agreements --disable-interactivity
    }
    Refresh-Path
}

function Get-Python312 {
    $candidates = @(
        (Join-Path $env:LocalAppData 'Programs\Python\Python312\python.exe'),
        'C:\Program Files\Python312\python.exe'
    )
    foreach ($item in $candidates) {
        if (Test-Path -LiteralPath $item) { return $item }
    }
    if (Test-Command 'py') {
        $found = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $found) { return $found.Trim() }
    }
    return $null
}

Refresh-Path

if (-not $SkipRuntimeInstall) {
    if (-not (Test-Command 'git')) { Install-WingetPackage 'Git.Git' '' }
    if (-not (Get-Python312)) { Install-WingetPackage 'Python.Python.3.12' '3.12.10' }
    $nodeOk = $false
    if (Test-Command 'node') {
        $nodeVer = (& node --version).TrimStart('v')
        $nodeOk = ([version]$nodeVer -ge [version]'22.18.0' -and [version]$nodeVer -lt [version]'23.0.0') -or ([version]$nodeVer -ge [version]'24.11.0')
    }
    if (-not $nodeOk) { Install-WingetPackage 'OpenJS.NodeJS' '22.24.0' }
    Refresh-Path
}

$python312 = Get-Python312
if (-not $python312) { throw '未找到 Python 3.12。请安装 Python 3.12 后重试。' }
if (-not (Test-Command 'node') -or -not (Test-Command 'npm')) { throw '未找到 Node.js / npm。请安装 Node.js 22 后重试。' }
if (-not (Test-Command 'git')) { throw '未找到 Git。请安装 Git 后重试。' }

Write-Host "Python: $python312"
& $python312 --version
Write-Host "Node: $(& node --version)  npm: $(& npm --version)  Git: $(& git --version)"

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host '创建虚拟环境 .venv'
    & $python312 -m venv (Join-Path $app '.venv')
}
if (-not (Test-Path -LiteralPath $venvPython)) { throw "虚拟环境创建失败：$venvPython" }

Write-Host '安装 Python 锁定依赖到虚拟环境'
& $venvPython -m pip install --upgrade pip -i $pipIndex
& $venvPython -m pip install -r $lock -i $pipIndex
if ($LASTEXITCODE -ne 0) {
    Write-Host '清华镜像安装失败，改用默认 PyPI'
    & $venvPython -m pip install -r $lock
}
if ($LASTEXITCODE -ne 0) { throw '虚拟环境依赖安装失败' }

Write-Host '同步同一套依赖到当前 Python 3.12，供启动脚本直接调用 python'
& $python312 -m pip install -r $lock -i $pipIndex
if ($LASTEXITCODE -ne 0) { throw '系统 Python 依赖安装失败' }

$pybroker = & $venvPython -c "import importlib.metadata as m; print(m.version('lib-pybroker'))"
if ($pybroker.Trim() -ne '1.2.14') {
    throw "lib-pybroker 版本是 $pybroker，必须保持 1.2.14"
}

Write-Host '安装前端依赖'
Push-Location $front
try {
    if (Test-Path -LiteralPath (Join-Path $front 'package-lock.json')) {
        & npm ci
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'npm ci 失败，改用国内镜像'
            & npm ci --registry $npmRegistry
        }
    } else {
        & npm install --registry $npmRegistry
    }
    if ($LASTEXITCODE -ne 0) { throw '前端依赖安装失败' }
} finally {
    Pop-Location
}

if (-not $SkipSchedule) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'register-daily-brief-tasks.ps1')
}
if (-not $SkipShortcut) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'create-console-shortcut.ps1')
}

Write-Host ''
Write-Host '环境已复原。启动方式：'
Write-Host "  $app\启动流控制台.bat"
Write-Host '  前端 http://127.0.0.1:5173/    后端 http://127.0.0.1:8765/'
Write-Host '复盘简报定时任务：每天 18:50，失败则 19:30 重试。'
