$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "report")

$latexmk = Get-Command latexmk -ErrorAction SilentlyContinue
if ($latexmk) {
    & $latexmk.Source "-pdf" "-interaction=nonstopmode" "report.tex"
    exit $LASTEXITCODE
}

$pdflatex = Get-Command pdflatex -ErrorAction SilentlyContinue
if (-not $pdflatex) {
    $miktexPdflatex = Join-Path $env:LOCALAPPDATA "Programs\MiKTeX\miktex\bin\x64\pdflatex.exe"
    if (Test-Path $miktexPdflatex) {
        $pdflatex = Get-Item $miktexPdflatex
    }
}
if (-not $pdflatex) {
    throw "LaTeX is not installed or pdflatex is not on PATH."
}

& $pdflatex.Source "-interaction=nonstopmode" "-halt-on-error" "report.tex"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $pdflatex.Source "-interaction=nonstopmode" "-halt-on-error" "report.tex"
exit $LASTEXITCODE
