<#
.SYNOPSIS
Packages the harmonized Meridian Transition Credibility dataset bundle for Zenodo release.

.DESCRIPTION
Copies `public/data/tci_bundle.json` and `output/tables/*.csv` into `output/zenodo_release/`,
writes `DATA_LICENSE_CC_BY_NC_4.0.txt` and `SHA256SUMS.txt`, and optionally creates a Zenodo
draft deposition when `$env:ZENODO_TOKEN` is set.
#>

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ReleaseDir = Join-Path $RepoRoot "output\zenodo_release"
$BundleSrc = Join-Path $RepoRoot "public\data\tci_bundle.json"
$TablesDir = Join-Path $RepoRoot "output\tables"

if (-not (Test-Path $BundleSrc)) {
    throw "Missing web bundle at $BundleSrc. Run the pipeline first."
}

if (Test-Path $ReleaseDir) {
    Remove-Item -Path $ReleaseDir -Recurse -Force
}
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $ReleaseDir "tables") -Force | Out-Null

Copy-Item -Path $BundleSrc -Destination (Join-Path $ReleaseDir "tci_bundle.json") -Force

if (Test-Path $TablesDir) {
    Get-ChildItem -Path $TablesDir -Filter "*.csv" | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination (Join-Path $ReleaseDir "tables\$($_.Name)") -Force
    }
}

$LicenseText = @"
Meridian Transition Credibility (Model #3) — Harmonized Dataset Release
Copyright (c) 2026 El99Link Research and Technologies LTD, Kumasi, Ghana
Principal Investigator: Samuel Asumadu Sarkodie (ORCID: 0000-0001-5035-5983)
Contact: samuel.sarkodie@el99link.com

DATA LICENSE: Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)
https://creativecommons.org/licenses/by-nc/4.0/

Academic and non-commercial researchers may copy, redistribute, and adapt these
harmonized tables and summary bundles with attribution. Commercial entities, asset
managers, banks, or consultancies require a separate Commercial Data License from
El99Link Research and Technologies LTD, Kumasi, Ghana.
"@

$LicensePath = Join-Path $ReleaseDir "DATA_LICENSE_CC_BY_NC_4.0.txt"
Set-Content -Path $LicensePath -Value $LicenseText -Encoding UTF8

$ChecksumsPath = Join-Path $ReleaseDir "SHA256SUMS.txt"
$HashLines = Get-ChildItem -Path $ReleaseDir -Recurse -File |
    Where-Object { $_.Name -ne "SHA256SUMS.txt" } |
    Sort-Object FullName |
    ForEach-Object {
        $rel = $_.FullName.Substring($ReleaseDir.Length + 1).Replace("\", "/")
        $hash = (Get-FileHash -Path $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $rel"
    }
Set-Content -Path $ChecksumsPath -Value $HashLines -Encoding UTF8

Write-Host "[zenodo] Staged release package in: $ReleaseDir"
Write-Host "[zenodo] Files staged: $($HashLines.Count)"

if ($env:ZENODO_TOKEN) {
    Write-Host "[zenodo] ZENODO_TOKEN detected. Creating draft deposition..."
    $headers = @{ Authorization = "Bearer $($env:ZENODO_TOKEN)" }
    $meta = @{
        metadata = @{
            title = "Replication Data for: Talk–Action Gaps in Corporate Decarbonization: Sentence-Level Transition Credibility, Mandatory Assurance, and Left-Tail Equity Crash Risk"
            upload_type = "dataset"
            description = "Harmonized SEC EDGAR climate stance, verified green CapEx, and empirical-Bayes Transition Credibility Index dataset (CC BY-NC 4.0)."
            creators = @(
                @{
                    name = "Sarkodie, Samuel Asumadu"
                    affiliation = "El99Link Research and Technologies LTD, Kumasi, Ghana"
                    orcid = "0000-0001-5035-5983"
                }
            )
            license = "cc-by-nc-4.0"
        }
    } | ConvertTo-Json -Depth 6

    $dep = Invoke-RestMethod -Uri "https://zenodo.org/api/deposit/depositions" -Method Post -Headers $headers -ContentType "application/json" -Body $meta
    $bucketUrl = $dep.links.bucket
    Write-Host "[zenodo] Draft deposition ID: $($dep.id)"
    Get-ChildItem -Path $ReleaseDir -File | ForEach-Object {
        Invoke-RestMethod -Uri "$bucketUrl/$($_.Name)" -Method Put -Headers $headers -InFile $_.FullName | Out-Null
    }
    Write-Host "[zenodo] Uploaded root release files to draft deposition $($dep.id)."
    Write-Host "[zenodo] Review and publish at: $($dep.links.html)"
} else {
    Write-Host ""
    Write-Host "Next steps to publish dataset & wire GitHub Pages:"
    Write-Host "  1. Upload files from $ReleaseDir to https://zenodo.org/deposit/new (use .zenodo.json metadata)."
    Write-Host "  2. Copy the published direct download URL for tci_bundle.json."
    Write-Host "  3. Set the GitHub repository variable so GitHub Pages fetches the bundle automatically:"
    Write-Host "     gh variable set ZENODO_BUNDLE_URL --body `"https://zenodo.org/records/<RECORD_ID>/files/tci_bundle.json?download=1`""
}
