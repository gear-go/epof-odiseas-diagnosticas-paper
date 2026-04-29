# In-hospital diagnostic odysseys in rare diseases in Chile

This repository contains the manuscript, reproducibility code, audited catalogue outputs, aggregate bridge-code results, and figure assets for:

**In-hospital diagnostic odysseys in rare diseases: a nationwide audited Orphanet--ICD-10--DRG analysis in Chile, 2019--2024**

The paper develops an audited Orphanet--ICD-10 operational rare-disease catalogue for Chilean administrative hospital data and uses it to characterize observed in-hospital diagnostic odysseys, bridge-code associations, and facility-level feasibility at Hospital Dr. Exequiel Gonzalez Cortes.

## Repository layout

```text
.
├── manuscript/
│   ├── preprint_epof_odiseas_v3.tex
│   └── preprint_epof_odiseas_v3.pdf
├── figures/
│   ├── main/
│   └── supplementary/
├── data/
│   ├── catalogue/
│   ├── bridge_code_associations/
│   └── facility_113130_aggregates/
├── scripts/
│   ├── audit/
│   ├── figures/
│   └── run_reproduction.ps1
├── agentic_skill/
│   └── validacion-clinica-epof/
└── docs/
```

## What is included

- Manuscript source and compiled PDF.
- Main and supplementary figure files used by the manuscript.
- Audited catalogue outputs:
  - conservative primary catalogue (`KEEP + MAP_TO_SPECIFIC_ORPHA`)
  - broader sensitivity catalogue
  - final per-code validation decisions
  - audit impact summaries
- Aggregate bridge-code association tables with enrichment statistics and artifact/interpretation flags.
- Aggregate facility-level outputs for Hospital Dr. Exequiel Gonzalez Cortes.
- Scripts used for catalogue auditing, bridge-code association analyses, and figure regeneration.
- The agentic clinical-validation skill used to structure clinical review.

## What is not included

Raw GRD/GRD-IR discharge and major ambulatory surgery files from FONASA and patient-level derived files are **not redistributed** in this repository. The manuscript uses public, de-identified administrative data released through FONASA Datos Abiertos, but the raw files are large and should be obtained from the official source:

https://datosabiertos.fonasa.cl

Patient-level derived files are intentionally excluded from this public repository. The included CSV outputs are catalogue-level, association-level, or aggregate facility-level files suitable for audit and reproduction of manuscript tables/figures without exposing individual trajectories.

## Reproducing outputs

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

The included aggregate outputs and figures can be inspected directly. Full end-to-end regeneration from raw GRD/GRD-IR files requires placing the official FONASA source files in the original analysis layout and running the analysis scripts.

From this repository root, manuscript compilation can be checked with:

```powershell
cd manuscript
pdflatex -interaction=nonstopmode -halt-on-error preprint_epof_odiseas_v3.tex
pdflatex -interaction=nonstopmode -halt-on-error preprint_epof_odiseas_v3.tex
```

## Citation

If using this repository, cite the manuscript and the repository release. A draft citation file is provided in `CITATION.cff`; update DOI, version, and release date after Zenodo/GitHub release.

## License

Licensing should be confirmed by all co-authors before public release. Suggested split:

- Code: MIT License.
- Text/figures/documentation: CC BY 4.0.
- Data outputs: CC BY 4.0 where permitted by source-data terms.

See `LICENSE_PENDING.md`.
