[CmdletBinding()]
param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'SignalRGB Simple')
)

$ErrorActionPreference = 'Stop'
$compilerPaths = @(
    (Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe')
    (Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe')
)
$compiler = $compilerPaths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $compiler) {
    throw 'The .NET Framework C# compiler was not found. Enable .NET Framework 4.x in Windows and retry.'
}

$folder = New-Item -ItemType Directory -Path $InstallDirectory -Force
$source = Join-Path $PSScriptRoot 'CanvasTrigger.cs'
$onPath = Join-Path $folder.FullName 'SignalRgbSimpleOn.exe'
$offPath = Join-Path $folder.FullName 'SignalRgbSimpleOff.exe'

& $compiler /nologo /target:winexe /platform:anycpu "/out:$onPath" $source
if ($LASTEXITCODE -ne 0) {
    throw 'The launcher could not be built. Close any running trigger and retry.'
}

Copy-Item -LiteralPath $onPath -Destination $offPath -Force

Write-Host ''
Write-Host 'Use these commands in HASS.Agent .NET10 (Type: Program, Active and Tray app checked):'
Write-Host "  SignalRGB Simple On   $onPath"
Write-Host "  SignalRGB Simple Off  $offPath"
Write-Host ''
Write-Host 'In SignalRGB, create two Application Started macros and enable Macros:'
Write-Host '  SignalRgbSimpleOn.exe   -> Play/Pause Canvas -> Play'
Write-Host '  SignalRgbSimpleOff.exe  -> Play/Pause Canvas -> Pause'
