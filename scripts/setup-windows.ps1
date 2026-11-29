#Requires -Version 5.1
<#
.SYNOPSIS
    安装「错题喵」Windows 构建环境。

.DESCRIPTION
    自动安装 Rust（stable MSVC）、Visual Studio Build Tools 2022（C++ 工作负载）
    和 WebView2 Runtime，并检查 Node.js 版本。
    Node.js 需要自行安装（22 LTS，>= 22.12）。

    用法（管理员 PowerShell）：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1

    跳过 WebView2：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1 -SkipWebView2

.NOTES
    适用于 Windows 10 1809+ / Windows 11，64 位。
    安装 VS Build Tools 会下载数 GB 数据，请预留时间和磁盘空间。
    请用当前登录账户完成 UAC 提权；如果换成另一个管理员账户运行，
    Rust 会装到那个账户的用户目录里。
#>
[CmdletBinding()]
param(
    [switch]$SkipWebView2
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
} catch {
    # 旧系统上设置失败不影响后续
}

function Write-Step { param([string]$Message) Write-Host "`n==> $Message" -ForegroundColor Cyan }
function Write-Ok { param([string]$Message) Write-Host "    [OK] $Message" -ForegroundColor Green }
function Write-Warn { param([string]$Message) Write-Host "    [!]  $Message" -ForegroundColor Yellow }
function Write-Err { param([string]$Message) Write-Host "    [X]  $Message" -ForegroundColor Red }

function Test-Admin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $identity
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Update-SessionPath {
    $cargoBin = Join-Path $env:USERPROFILE '.cargo\bin'
    if ((Test-Path $cargoBin) -and ($env:Path -notlike "*$cargoBin*")) {
        $env:Path = "$cargoBin;$env:Path"
    }
}

function Add-CargoToUserPath {
    # winget 静默安装或某些环境不会写 PATH，这里显式补一次，保证新终端能找到 cargo。
    $cargoBin = Join-Path $env:USERPROFILE '.cargo\bin'
    if (-not (Test-Path $cargoBin)) { return }

    if ($env:Path -notlike "*$cargoBin*") {
        $env:Path = "$cargoBin;$env:Path"
    }

    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if ($null -eq $userPath) { $userPath = '' }
    $entries = @($userPath.Split(';') | Where-Object { $_ -ne '' })
    if ($entries -notcontains $cargoBin) {
        $newPath = if ($userPath.Trim() -eq '') { $cargoBin } else { "$($userPath.TrimEnd(';'));$cargoBin" }
        [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
        Write-Ok "已把 $cargoBin 加入用户 PATH（新终端生效）"
    }
}

function Get-Winget {
    return Get-Command winget -ErrorAction SilentlyContinue
}

function Get-VsWhere {
    $candidates = @(
        "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe",
        "$env:ProgramFiles\Microsoft Visual Studio\Installer\vswhere.exe"
    )
    foreach ($path in $candidates) {
        if (Test-Path $path) { return $path }
    }
    return $null
}

function Test-VcTools {
    $vswhere = Get-VsWhere
    if (-not $vswhere) { return $false }
    $installPath = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2>$null
    return [bool]$installPath
}

function Test-WebView2 {
    $roots = @(
        "${env:ProgramFiles(x86)}\Microsoft\EdgeWebView\Application",
        "$env:ProgramFiles\Microsoft\EdgeWebView\Application",
        "$env:LOCALAPPDATA\Microsoft\EdgeWebView\Application"
    )
    foreach ($root in $roots) {
        if (-not (Test-Path $root)) { continue }
        $hit = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path (Join-Path $_.FullName 'msedgewebview2.exe') } |
            Select-Object -First 1
        if ($hit) { return $true }
    }
    return $false
}

function Test-Node {
    Write-Step 'Node.js'
    $node = Get-Command node -ErrorAction SilentlyContinue
    if (-not $node) {
        Write-Warn '未找到 node，请安装 Node.js 22 LTS（>= 22.12）：https://nodejs.org/'
        return
    }

    $version = (& node -v).TrimStart('v')
    $parts = $version.Split('.')
    $major = [int]$parts[0]
    $minor = [int]$parts[1]
    $ok = ($major -gt 22) -or ($major -eq 22 -and $minor -ge 12) -or ($major -eq 20 -and $minor -ge 19)
    if ($ok) {
        Write-Ok "node v$version"
    } else {
        Write-Warn "node v$version 偏低，Vite 8 需要 >= 20.19 或 >= 22.12"
    }
}

function Install-Rust {
    Write-Step 'Rust (stable MSVC)'
    Update-SessionPath

    if (Get-Command rustup -ErrorAction SilentlyContinue) {
        Write-Ok "已安装 rustup $((& rustup --version) | Select-Object -First 1)"
    } else {
        $installed = $false
        if (Get-Winget) {
            Write-Host '    使用 winget 安装 Rustup ...'
            winget install --id Rustlang.Rustup -e --source winget --silent `
                --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -eq 0) { $installed = $true }
        }
        Update-SessionPath

        if (-not (Get-Command rustup -ErrorAction SilentlyContinue)) {
            Write-Host '    回退到 rustup-init.exe ...'
            $exe = Join-Path $env:TEMP 'rustup-init.exe'
            Invoke-WebRequest -Uri 'https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe' -OutFile $exe -UseBasicParsing
            & $exe -y --default-toolchain stable-x86_64-pc-windows-msvc --profile default
            if ($LASTEXITCODE -ne 0) { throw 'rustup-init 安装失败' }
            $installed = $true
            Update-SessionPath
        }

        if (-not $installed -and -not (Get-Command rustup -ErrorAction SilentlyContinue)) {
            throw 'Rust 安装失败，请手动安装：https://rustup.rs'
        }
    }

    if (-not (Get-Command rustup -ErrorAction SilentlyContinue)) {
        throw '找不到 rustup，请重新打开终端后重试'
    }

    rustup toolchain install stable-x86_64-pc-windows-msvc --profile default
    rustup default stable-x86_64-pc-windows-msvc
    rustup target add x86_64-pc-windows-msvc
    Add-CargoToUserPath
    Write-Ok (& rustc -V)
}

function Install-VsBuildTools {
    Write-Step 'Visual Studio Build Tools 2022 (C++)'
    if (Test-VcTools) {
        Write-Ok '已安装 MSVC + Windows SDK'
        return
    }

    $overrideArgs = '--quiet --wait --norestart --nocache --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended'
    $done = $false

    if (Get-Winget) {
        Write-Host '    使用 winget 安装（下载约 2-4 GB，请耐心等待）...'
        winget install --id Microsoft.VisualStudio.2022.BuildTools -e --source winget `
            --accept-package-agreements --accept-source-agreements --override $overrideArgs
        if (Test-VcTools) { $done = $true }
    }

    if (-not $done) {
        Write-Host '    回退到微软官方引导安装器 ...'
        $exe = Join-Path $env:TEMP 'vs_buildtools.exe'
        Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vs_buildtools.exe' -OutFile $exe -UseBasicParsing
        $procArgs = @(
            '--quiet', '--wait', '--norestart', '--nocache',
            '--add', 'Microsoft.VisualStudio.Workload.VCTools', '--includeRecommended'
        )
        $proc = Start-Process -FilePath $exe -ArgumentList $procArgs -Wait -PassThru
        if ($proc.ExitCode -ne 0 -and $proc.ExitCode -ne 3010) {
            throw "VS Build Tools 安装失败，退出码 $($proc.ExitCode)"
        }
    }

    if (Test-VcTools) {
        Write-Ok 'MSVC + Windows SDK 安装完成'
    } else {
        Write-Warn '暂未检测到 VC 工具，可能仍在安装或需要重启；请打开 Visual Studio Installer 确认'
    }
}

function Install-WebView2 {
    Write-Step 'WebView2 Runtime'
    if (Test-WebView2) {
        Write-Ok '已安装'
        return
    }

    $done = $false
    if (Get-Winget) {
        Write-Host '    使用 winget 安装 ...'
        winget install --id Microsoft.EdgeWebView2Runtime -e --source winget `
            --accept-package-agreements --accept-source-agreements --silent
        if (Test-WebView2) { $done = $true }
    }

    if (-not $done) {
        Write-Host '    回退到微软官方 Evergreen 安装器 ...'
        $exe = Join-Path $env:TEMP 'MicrosoftEdgeWebview2Setup.exe'
        Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $exe -UseBasicParsing
        $proc = Start-Process -FilePath $exe -ArgumentList '/silent', '/install' -Wait -PassThru
        if ($proc.ExitCode -ne 0 -and $proc.ExitCode -ne 3010) {
            throw "WebView2 安装失败，退出码 $($proc.ExitCode)"
        }
    }

    if (Test-WebView2) {
        Write-Ok 'WebView2 Runtime 安装完成'
    } else {
        Write-Warn '未检测到 WebView2，可稍后手动安装：https://developer.microsoft.com/microsoft-edge/webview2/'
    }
}

# ------------------------------ main ------------------------------

Write-Host '错题喵 · Windows 构建环境安装' -ForegroundColor Magenta
Write-Host 'Rust (MSVC) + VS Build Tools 2022 + WebView2'

if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    Write-Warn "当前架构为 $env:PROCESSOR_ARCHITECTURE，脚本按 x64 安装；ARM64 请改用对应的 Rust target"
}

if (-not (Test-Admin)) {
    Write-Warn '安装 VS Build Tools / WebView2 需要管理员权限，正在提权 ...'
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-File', ('"{0}"' -f $PSCommandPath))
    if ($SkipWebView2) { $argList += '-SkipWebView2' }
    Start-Process -FilePath 'powershell.exe' -ArgumentList $argList -Verb RunAs
    exit
}

Test-Node
Install-Rust
Install-VsBuildTools
if ($SkipWebView2) {
    Write-Step 'WebView2 Runtime'
    Write-Warn '已按参数跳过'
} else {
    Install-WebView2
}

Write-Step '验证'
Update-SessionPath

if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Ok "node $((& node -v))"
} else {
    Write-Err 'node 未安装'
}

if (Get-Command rustc -ErrorAction SilentlyContinue) {
    Write-Ok (& rustc -V)
} else {
    Write-Err 'rustc 不可用，请重新打开终端后重试'
}

if (Get-Command cargo -ErrorAction SilentlyContinue) {
    Write-Ok (& cargo -V)
} else {
    Write-Err 'cargo 不可用：请重新打开终端；仍不行就把 %USERPROFILE%\.cargo\bin 手动加入用户 PATH'
}

if (Test-VcTools) {
    Write-Ok 'MSVC 工具链可用'
} else {
    Write-Err '未检测到 MSVC 工具链'
}

if (-not $SkipWebView2) {
    if (Test-WebView2) {
        Write-Ok 'WebView2 Runtime 可用'
    } else {
        Write-Err 'WebView2 Runtime 不可用'
    }
}

Write-Host "`n完成。请重新打开一个终端，然后执行：" -ForegroundColor Magenta
Write-Host '  npm ci'
Write-Host '  $env:VITE_API_BASE_URL="http://<服务器IP>/api/v1"'
Write-Host '  npm run tauri build'
Write-Host "`n只出 NSIS 安装包：npm run tauri build -- --bundles nsis"
