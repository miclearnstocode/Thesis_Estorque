param(
    [Parameter(Mandatory)][string]$MariaDbRoot,
    [Parameter(Mandatory)][string]$InnoCompiler,
    [Parameter(Mandatory)][string]$BuildRoot,
    [Parameter(Mandatory)][string]$OutputDirectory
)

$ErrorActionPreference = "Stop"
$MariaDbRoot = (Resolve-Path -LiteralPath $MariaDbRoot).Path
$InnoCompiler = (Resolve-Path -LiteralPath $InnoCompiler).Path
foreach ($binary in @("mariadbd.exe", "mariadb-install-db.exe")) {
    if (-not (Test-Path -LiteralPath (Join-Path $MariaDbRoot "bin\$binary"))) {
        throw "The MariaDB Windows distribution is missing $binary."
    }
}
New-Item -ItemType Directory -Force -Path $BuildRoot, $OutputDirectory | Out-Null
$BuildRoot = (Resolve-Path -LiteralPath $BuildRoot).Path
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path

Push-Location $PSScriptRoot
try {
    python -m PyInstaller --clean --noconfirm --distpath (Join-Path $BuildRoot "app") --workpath (Join-Path $BuildRoot "build") Main.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
    $bundle = Join-Path $BuildRoot "app\Main"
    if (Get-ChildItem -LiteralPath $bundle -Filter "config.ini" -Recurse -File) {
        throw "The app bundle must exclude database configuration files."
    }
    $iss = Join-Path (Split-Path -Parent $PSScriptRoot) "Myapp_setup.iss"
    & $InnoCompiler "/DAppBundle=$bundle" "/DMariaDbRoot=$MariaDbRoot" "/DSetupOutput=$OutputDirectory" $iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }
}
finally {
    Pop-Location
}

