param(
    [ValidateSet("auto", "live", "offline")][string]$Mode = "auto",
    [switch]$SkipPaper
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Resolve-Tool([string]$CommandName, [string[]]$Candidates) {
    $found = Get-Command $CommandName -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    foreach ($c in $Candidates) {
        if (Test-Path $c) { return $c }
    }
    throw "Required tool '$CommandName' not found on PATH or standard locations."
}

$RScript = Resolve-Tool "Rscript" @("C:\Program Files\R\R-4.5.2\bin\x64\Rscript.exe", "C:\Program Files\R\R-4.4.1\bin\x64\Rscript.exe")
$StataExe = Resolve-Tool "StataMP-64" @("C:\Program Files\Stata17\StataMP-64.exe", "C:\Program Files\Stata18\StataMP-64.exe")
$QuartoExe = Resolve-Tool "quarto" @("C:\Program Files\RStudio\resources\app\bin\quarto\bin\quarto.exe", "C:\Users\$env:USERNAME\AppData\Local\Programs\Quarto\bin\quarto.exe")

Write-Host "[Model 3] Stage 01a: SEC EDGAR 10-K/20-F & XBRL ($Mode)" -ForegroundColor Cyan
python pipeline/python/01_edgar_filings.py --mode $Mode
if ($LASTEXITCODE -ne 0) { throw "Stage 01a failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 01b: Patents & Facility Emissions ($Mode)" -ForegroundColor Cyan
python pipeline/python/01b_patents_emissions.py --mode $Mode
if ($LASTEXITCODE -ne 0) { throw "Stage 01b failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 01c: Equity Returns & French 5F+Mom ($Mode)" -ForegroundColor Cyan
python pipeline/python/01c_market_factors.py --mode $Mode
if ($LASTEXITCODE -ne 0) { throw "Stage 01c failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 02: Point-in-Time NLP Credibility Index ($Mode)" -ForegroundColor Cyan
python pipeline/python/02_llm_credibility_index.py --mode $Mode
if ($LASTEXITCODE -ne 0) { throw "Stage 02 failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 03: R Asset-Pricing & EB Shrinkage" -ForegroundColor Cyan
& $RScript --vanilla pipeline/r/03_portfolio_bayesian.R
if ($LASTEXITCODE -ne 0) { throw "Stage 03 (R) failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 04: Stata 17 MP Panel & Staggered DiD" -ForegroundColor Cyan
$proc = Start-Process -FilePath $StataExe -ArgumentList '/e', 'do', 'pipeline/stata/04_greenwashing_panel.do' -WorkingDirectory $Root -Wait -PassThru
Remove-Item (Join-Path $Root '04_greenwashing_panel.log') -ErrorAction SilentlyContinue
if ($proc.ExitCode -ne 0) { throw "Stage 04 (Stata) failed with exit code $($proc.ExitCode)" }

Write-Host "[Model 3] Stage 04b: 32-Specification Multiverse & Placebos" -ForegroundColor Cyan
python pipeline/python/04b_multiverse_placebo.py
if ($LASTEXITCODE -ne 0) { throw "Stage 04b failed with exit code $LASTEXITCODE" }

Write-Host "[Model 3] Stage 05: Publication Figures & Web Bundle" -ForegroundColor Cyan
python pipeline/python/05_figures.py
if ($LASTEXITCODE -ne 0) { throw "Stage 05 failed with exit code $LASTEXITCODE" }

if (-not $SkipPaper -and (Test-Path (Join-Path $Root 'paper\manuscript.qmd'))) {
    Write-Host "[Model 3] Stage 06: Quarto/XeLaTeX Manuscript Render" -ForegroundColor Cyan
    & $QuartoExe render paper/manuscript.qmd --to pdf
    if ($LASTEXITCODE -ne 0) { throw "Manuscript render failed with exit code $LASTEXITCODE" }
    if (Test-Path (Join-Path $Root 'paper\si_appendix.qmd')) {
        & $QuartoExe render paper/si_appendix.qmd --to pdf
        if ($LASTEXITCODE -ne 0) { throw "SI Appendix render failed with exit code $LASTEXITCODE" }
    }
}

Write-Host "[Model 3] Stage 07: 6-Test Automated Integrity Suite" -ForegroundColor Cyan
python -m pytest tests/test_credibility_integrity.py -v
if ($LASTEXITCODE -ne 0) { throw "Pytest integrity suite failed with exit code $LASTEXITCODE" }
