# Data Availability

This repository includes derived, publication-oriented outputs only.

## Included data

`data/catalogue/`

- `catalogo_epof_auditado.csv`: conservative audited rare-disease operational catalogue used for the primary analysis.
- `catalogo_epof_sensibilidad.csv`: broader sensitivity catalogue excluding only final `EXCLUDE` decisions.
- `decisiones_por_codigo_validado.csv`: final per-code clinical-validation decision table.
- audit summaries and pre/post impact reports.

`data/bridge_code_associations/`

- Patient-level and event-level bridge-code association tables.
- Significant-only and no-same-code subsets.
- Artifact and interpretation fields:
  - `same_ICD10_chapter`
  - `Z_code_bridge`
  - `unspecified_to_specific`
  - `interpretive_class`
  - `suggested_validation_step`

`data/facility_113130_aggregates/`

- Aggregate tables for Hospital Dr. Exequiel Gonzalez Cortes feasibility analysis.
- These are aggregate summaries, not patient-level trajectories.

## Excluded data

The following are not included:

- Raw FONASA GRD/GRD-IR discharge and major ambulatory surgery files.
- Full event-level national datasets.
- Patient-level derived trajectory files.
- Any file containing encrypted patient identifiers or line-level hospital trajectories.

## Source data

Raw GRD/GRD-IR files should be obtained from the official FONASA Datos Abiertos portal:

https://datosabiertos.fonasa.cl

The analysis uses publicly released, de-identified administrative hospital-discharge data. The illustrative trajectory in the manuscript is shown only at ICD-10-code and relative-time level, without calendar dates, institution sequence, sex, age, municipality, or other quasi-identifiers.
