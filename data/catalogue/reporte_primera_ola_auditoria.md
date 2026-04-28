# Reporte primera ola de auditoria

Este reporte resume las decisiones iniciales propuestas por reglas automaticas.
Las decisiones tienen estatus `PROPUESTA_INICIAL` y deben validarse antes de reemplazar el catalogo original.

## Resumen de decisiones

- `EXCLUDE`: 1
- `KEEP`: 315
- `MAP_TO_SPECIFIC_ORPHA`: 1
- `NARROW_DEFINITION`: 109
- `REVIEW_CLINICAL`: 216
- Requieren revision clinica/metodologica: 357

## Top 50 por priorizacion

| rank | codigo | decision | confianza | reviewer_flag | eventos nacional | odiseas nacional | eventos H113130 | primera tardia H113130 |
|---:|---|---|---|---|---:|---:|---:|---:|
| 1 | `Q53.1` | `EXCLUDE` | alta | MANUAL_RULE_FROM_INITIAL_AUDIT | 5,703 | 599 | 425 | 31 |
| 2 | `G93.4` | `NARROW_DEFINITION` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 1,125 | 408 | 13 | 7 |
| 3 | `Q12.0` | `NARROW_DEFINITION` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 341 | 119 | 46 | 8 |
| 4 | `G04.9` | `NARROW_DEFINITION` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 555 | 209 | 18 | 6 |
| 5 | `E84.9` | `MAP_TO_SPECIFIC_ORPHA` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 181 | 119 | 14 | 6 |
| 6 | `D76.1` | `REVIEW_CLINICAL` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 107 | 60 | 16 | 4 |
| 7 | `G40.4` | `NARROW_DEFINITION` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 825 | 415 | 34 | 12 |
| 8 | `G40.8` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 1,988 | 777 | 4 | 3 |
| 9 | `G47.3` | `NARROW_DEFINITION` | media | MANUAL_RULE_FROM_INITIAL_AUDIT | 1,409 | 484 | 59 | 14 |
| 10 | `J98.4` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 1,248 | 372 | 2 | 2 |
| 11 | `D69.5` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 353 | 236 | 4 | 3 |
| 12 | `Q43.1` | `NARROW_DEFINITION` | media | HIGH_IMPACT_MULTIPLE_MAPPING | 402 | 220 | 22 | 5 |
| 13 | `D69.3` | `KEEP` | media | VALIDATE_HIGH_IMPACT_KEEP | 2,283 | 890 | 43 | 1 |
| 14 | `Q74.0` | `NARROW_DEFINITION` | media | HIGH_IMPACT_MULTIPLE_MAPPING | 388 | 39 | 95 | 3 |
| 15 | `Q18.0` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 329 | 58 | 19 | 1 |
| 16 | `E16.1` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 400 | 130 | 4 | 2 |
| 17 | `N04.8` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 791 | 314 | 4 | 0 |
| 18 | `J38.0` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 223 | 121 | 3 | 3 |
| 19 | `D69.4` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 617 | 235 | 5 | 0 |
| 20 | `Q25.1` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_NO_ORPHA_ICD | 504 | 235 | 6 | 1 |
| 21 | `G93.8` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 460 | 157 | 1 | 1 |
| 22 | `Q83.1` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_NO_ORPHA_ICD | 527 | 47 | 8 | 2 |
| 23 | `Q55.2` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 293 | 21 | 3 | 0 |
| 24 | `Q87.0` | `NARROW_DEFINITION` | media | HIGH_IMPACT_MULTIPLE_MAPPING | 299 | 130 | 24 | 1 |
| 25 | `Q27.8` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 166 | 66 | 6 | 1 |
| 26 | `G40.3` | `NARROW_DEFINITION` | media | HIGH_IMPACT_MULTIPLE_MAPPING | 1,553 | 472 | 14 | 1 |
| 27 | `D83.9` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 110 | 95 | 0 | 0 |
| 28 | `Q72.8` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 83 | 23 | 3 | 0 |
| 29 | `J84.8` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 716 | 276 | 0 | 0 |
| 30 | `Q44.2` | `REVIEW_CLINICAL` | baja | NO_ORPHA_ICD_EVIDENCE | 141 | 83 | 13 | 0 |
| 31 | `N13.5` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 415 | 192 | 0 | 0 |
| 32 | `D47.1` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 278 | 117 | 1 | 0 |
| 33 | `C91.1` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 392 | 190 | 0 | 0 |
| 34 | `D57.0` | `KEEP` | media | VALIDATE_HIGH_IMPACT_KEEP | 267 | 154 | 41 | 11 |
| 35 | `D48.9` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 186 | 49 | 1 | 1 |
| 36 | `G25.3` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 117 | 34 | 8 | 0 |
| 37 | `D18.1` | `REVIEW_CLINICAL` | baja | NO_ORPHA_ICD_EVIDENCE | 161 | 47 | 4 | 1 |
| 38 | `K75.9` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 169 | 36 | 1 | 1 |
| 39 | `G81.9` | `REVIEW_CLINICAL` | baja | NO_ORPHA_ICD_EVIDENCE | 147 | 18 | 6 | 2 |
| 40 | `K85.0` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_NO_ORPHA_ICD | 899 | 205 | 0 | 0 |
| 41 | `Q70.4` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 147 | 16 | 8 | 0 |
| 42 | `G44.8` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 364 | 96 | 0 | 0 |
| 43 | `Q17.2` | `KEEP` | media | VALIDATE_HIGH_IMPACT_KEEP | 487 | 141 | 60 | 3 |
| 44 | `Q33.0` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 65 | 19 | 3 | 1 |
| 45 | `M31.3` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_STRUCTURAL_MISMATCH | 218 | 102 | 0 | 0 |
| 46 | `K50.9` | `REVIEW_CLINICAL` | media | HIGH_IMPACT_NO_ORPHA_ICD | 441 | 207 | 0 | 0 |
| 47 | `D69.0` | `KEEP` | media | VALIDATE_HIGH_IMPACT_KEEP | 648 | 127 | 41 | 3 |
| 48 | `E23.2` | `REVIEW_CLINICAL` | baja | NO_ORPHA_ICD_EVIDENCE | 59 | 28 | 3 | 2 |
| 49 | `E76.2` | `NARROW_DEFINITION` | media | HIGH_IMPACT_MULTIPLE_MAPPING | 638 | 611 | 1 | 1 |
| 50 | `E10.7` | `REVIEW_CLINICAL` | media | STRUCTURAL_MISMATCH | 136 | 73 | 0 | 0 |

## Exclusiones iniciales propuestas

| codigo | motivo | eventos nacional | eventos H113130 |
|---|---|---:|---:|
| `Q53.1` | Exclusion inicial por discrepancia estructural de alto impacto: el catalogo cruza Q53.1 con CIE10 Orphanet D53.1 y la etiqueta usada no corresponde al codigo operacional observado en GRD. | 5,703 | 425 |