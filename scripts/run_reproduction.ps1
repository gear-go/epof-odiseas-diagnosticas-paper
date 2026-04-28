param(
    [switch]$CompileManuscript
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Repository root: $Root"
Write-Host "This repository contains publication-ready derived outputs."
Write-Host "Full national regeneration requires raw DEIS-MINSAL GRD/DRG files, which are not redistributed here."

if ($CompileManuscript) {
    Push-Location (Join-Path $Root "manuscript")
    try {
        pdflatex -interaction=nonstopmode -halt-on-error preprint_epof_odiseas_v2.tex
        pdflatex -interaction=nonstopmode -halt-on-error preprint_epof_odiseas_v2.tex
    }
    finally {
        Pop-Location
    }
}
