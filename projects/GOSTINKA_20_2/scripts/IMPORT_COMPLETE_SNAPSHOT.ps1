param(
    [string]$ArchivePath = "",
    [switch]$CommitAndPush
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$repoRoot = (Resolve-Path (Join-Path $projectDir "..\..")).Path

if ([string]::IsNullOrWhiteSpace($ArchivePath)) {
    $ArchivePath = Join-Path $repoRoot "GOSTINKA_20_2_E01_COMPLETE_SNAPSHOT.zip"
}
$ArchivePath = (Resolve-Path -LiteralPath $ArchivePath).Path
if (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf)) {
    throw "Snapshot ZIP not found: $ArchivePath"
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead($ArchivePath)
try {
    $names = @()
    foreach ($entry in $zip.Entries) {
        $name = $entry.FullName.Replace("\", "/")
        if ($name.StartsWith("/") -or $name -match "^[A-Za-z]:" -or ($name.Split("/") -contains "..")) {
            throw "Unsafe path in ZIP: $($entry.FullName)"
        }
        $names += $name
    }
}
finally {
    $zip.Dispose()
}

$required = @(
    "apartment.yaml",
    "project_manifest.json",
    "Техническая_карточка_E-01.md",
    "QA_REPORT.md",
    "drawings/АР-01_E01_CONCEPT.pdf",
    "drawings/АР-01_E01_CONCEPT.dxf",
    "drawings/АР-01_E01_CONCEPT_preview.png",
    "drawings/geometry_check.json",
    "references/Исходная_схема_из_объявления.webp",
    "archive/field_measurement_templates_NOT_APPLICABLE/Журнал_обмера_M01-M07_NOT_APPLICABLE.xlsx"
)
foreach ($path in $required) {
    if ($names -notcontains $path) {
        throw "Required artifact missing from ZIP: $path"
    }
}

$stage = Join-Path ([IO.Path]::GetTempPath()) ("GOSTINKA_20_2_IMPORT_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    Expand-Archive -LiteralPath $ArchivePath -DestinationPath $stage -Force
    $manifestPath = Join-Path $stage "project_manifest.json"
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "project_manifest.json not found after extraction."
    }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

    foreach ($item in $manifest.files) {
        $relative = [string]$item.path
        if ([string]::IsNullOrWhiteSpace($relative) -or $relative.StartsWith("/") -or ($relative.Split("/") -contains "..")) {
            throw "Unsafe path in project manifest: $relative"
        }
        $target = Join-Path $stage $relative
        if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
            throw "Manifest file missing: $relative"
        }
        $info = Get-Item -LiteralPath $target
        if ([int64]$info.Length -ne [int64]$item.bytes) {
            throw "Size mismatch for $relative. Expected $($item.bytes), got $($info.Length)"
        }
        $actualHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualHash -ne ([string]$item.sha256).ToLowerInvariant()) {
            throw "SHA-256 mismatch for $relative"
        }
    }

    Copy-Item -Path (Join-Path $stage "*") -Destination $projectDir -Recurse -Force

    $git = Get-Command git -ErrorAction Stop
    & $git.Source -C $repoRoot add -- projects/GOSTINKA_20_2
    if ($LASTEXITCODE -ne 0) {
        throw "git add failed with exit code $LASTEXITCODE"
    }

    Write-Host "Snapshot extracted and all manifest hashes verified." -ForegroundColor Green
    Write-Host ("Project files staged in: " + $projectDir)
    Write-Host ("Review staged changes with: git -C " + $repoRoot + " status --short")
    if ($CommitAndPush) {
        & $git.Source -C $repoRoot commit -m "Import complete GOSTINKA_20_2 E-01 concept artifacts"
        if ($LASTEXITCODE -ne 0) { throw "git commit failed: $LASTEXITCODE" }
        & $git.Source -C $repoRoot push
        if ($LASTEXITCODE -ne 0) { throw "git push failed: $LASTEXITCODE" }
        Write-Host "Commit created and pushed." -ForegroundColor Green
    }
    else {
        Write-Host "After reviewing, commit and push the staged files manually."
    }
}
finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
}
