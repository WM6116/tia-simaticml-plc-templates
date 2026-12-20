param(
    [string]$TiaRoot = $env:TIA_PORTAL_ROOT,
    [string]$ApiVersion = "V15",
    [string]$OutExe = "$PSScriptRoot\bin\tia.exe"
)
$ErrorActionPreference = "Stop"
if (-not $TiaRoot) {
    $TiaRoot = "C:\Program Files\Siemens\Automation\Portal V15"
}
$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path -LiteralPath $csc)) { throw "csc.exe (.NET Framework 4.x) not found: $csc" }

$apiDir = Join-Path $TiaRoot "PublicAPI\$ApiVersion"
$engDll = Join-Path $apiDir "Siemens.Engineering.dll"
$hmiDll = Join-Path $apiDir "Siemens.Engineering.Hmi.dll"
if (-not (Test-Path -LiteralPath $engDll)) { throw "Openness DLL not found: $engDll (set -TiaRoot or `$env:TIA_PORTAL_ROOT)" }

$outDir = Split-Path -Parent $OutExe
if (-not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }

& $csc /nologo /target:exe /platform:x64 /out:$OutExe /r:$engDll /r:$hmiDll "$PSScriptRoot\Tia.cs"
if ($LASTEXITCODE -ne 0) { throw "Compilation failed with exit code $LASTEXITCODE" }
Write-Host "Built Openness CLI -> $OutExe"
