#requires -Version 5.1
# Invoked in a fresh process. Keep the argument list intact for app.launch.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$launchOptions = @($args)
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$env:PYTHONUTF8 = '1'
$env:UV_PROJECT_ENVIRONMENT = Join-Path $root '.venv'

function Test-FileHash([string] $Path, [string] $Expected) {
    if (-not [IO.File]::Exists($Path)) { return $false }
    # Use .NET directly, even when another shell has overridden PSModulePath.
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try {
            $digest = [BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-', '')
            return ($digest -eq $Expected)
        } finally { $stream.Dispose() }
    } finally { $algorithm.Dispose() }
}

function Get-ExistingUv {
    # Do not install or update anything globally. PATH may not yet include a user install.
    $paths = @()
    $onPath = Get-Command 'uv.exe' -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($onPath) { $paths += $onPath.Source }
    if ($env:USERPROFILE) { $paths += Join-Path $env:USERPROFILE '.local\bin\uv.exe' }
    if ($env:LOCALAPPDATA) { $paths += Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe' }
    foreach ($candidate in $paths) {
        if (-not [IO.File]::Exists($candidate)) { continue }
        try {
            $versionText = & $candidate --version 2>$null
            if ($LASTEXITCODE -eq 0 -and $versionText -match '^uv (\d+\.\d+\.\d+)') {
                if ([version]$Matches[1] -ge [version]'0.12.2') { return $candidate }
            }
        } catch { continue }
    }
}

function Get-ProjectUv {
    $arch = $env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }
    switch ($arch) {
        'AMD64' { $target = 'x86_64-pc-windows-msvc' }
        'ARM64' { $target = 'aarch64-pc-windows-msvc' }
        default { throw '请使用 64 位 Windows（x64 或 ARM64）。' }
    }
    $list = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'uv-checksums.txt') -Encoding UTF8
    $version = $list[0].Trim()
    $line = @($list | Where-Object { $_.StartsWith("$target ") })
    if ($version -notmatch '^\d+\.\d+\.\d+$' -or $line.Count -ne 1 -or
        $line[0] -notmatch '^\S+ ([a-f0-9]{64}) ([a-f0-9]{64})$') {
        throw '安装文件的校验表不完整。请重新解压完整发行包。'
    }
    $archiveHash = $Matches[1]
    $exeHash = $Matches[2]
    $folder = Join-Path $root ".local\uv\$version\$target"
    $exe = Join-Path $folder 'uv.exe'
    if (Test-FileHash $exe $exeHash) { return $exe }
    if ([IO.File]::Exists($exe)) { throw '本地 uv 校验失败，已停止。请移走项目内的 .local\uv 后重试。' }
    $work = Join-Path $folder ([guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($work)
    try {
        $zip = Join-Path $work 'uv.zip'
        $file = Join-Path $work 'uv.exe'
        $url = "https://github.com/astral-sh/uv/releases/download/$version/uv-$target.zip"
        Write-Host "正在从 GitHub 官方发行页下载 uv $version（$arch）…"
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        for ($n = 1; $n -le 2; $n++) {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -TimeoutSec 120
                break
            } catch {
                if ($n -eq 2) { throw '无法下载 uv，请检查网络后再试，或根据 README 手动安装 uv。' }
                Start-Sleep -Seconds 2
            }
        }
        if (-not (Test-FileHash $zip $archiveHash)) { throw '下载的 uv 压缩包校验失败，已停止。' }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $archive = [IO.Compression.ZipFile]::OpenRead($zip)
        try {
            $entry = $archive.GetEntry('uv.exe')
            if (-not $entry) { throw '下载包中没有 uv.exe。' }
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $file)
        } finally { $archive.Dispose() }
        if (-not (Test-FileHash $file $exeHash)) { throw '下载的 uv.exe 校验失败，已停止。' }
        try { [IO.File]::Move($file, $exe) }
        catch { if (-not (Test-FileHash $exe $exeHash)) { throw } }
        return $exe
    } finally {
        if ([IO.Directory]::Exists($work)) { [IO.Directory]::Delete($work, $true) }
    }
}

try {
    Set-Location -LiteralPath $root
    foreach ($item in 'pyproject.toml', 'uv.lock', '.python-version', 'app\launch.py', 'scripts\uv-checksums.txt') {
        if (-not (Test-Path -LiteralPath (Join-Path $root $item) -PathType Leaf)) {
            throw '缺少项目文件。请先完整解压 ZIP，再双击启动文件。'
        }
    }
    $uv = $null
    if ($env:XINGYU_USE_LOCAL_UV -ne '1') { $uv = Get-ExistingUv }
    if (-not $uv) { $uv = Get-ProjectUv }
    Write-Host '正在检查 Python 3.12 和项目依赖，首次运行会自动下载缺少的组件…'
    & $uv sync --frozen --python 3.12 --no-dev --inexact
    if ($LASTEXITCODE -ne 0) { throw '环境准备失败。请检查网络、磁盘空间和文件夹写入权限后重试。' }
    $python = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts\python.exe'
    if (-not [IO.File]::Exists($python)) { throw '未找到项目虚拟环境中的 Python。' }
    & $python -m app.launch @launchOptions
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine('星屿无法启动。' + $_.Exception.Message)
    exit 1
}
