# Nota metodologica: catalogo EPOF auditado para analisis GRD

Fecha: 2026-04-25  
Catalogo principal: `auditoria_catalogo_epof/outputs/catalogo_epof_auditado.csv`  
Decisiones finales: `auditoria_catalogo_epof/outputs/decisiones_por_codigo_validado.csv`

## Razon de la auditoria

El analisis original usaba como catalogo EPOF todos los codigos `CIE10_Colombia` de la homologacion Orphanet-Colombia. Al revisar el Hospital Dr. Exequiel Gonzalez Cortes se detectaron codigos de alto impacto con problemas de homologacion: discrepancias entre `CIE10_Colombia` y `CIE10_Orphanet`, codigos CIE-10 demasiado amplios, mapeos multiples y entidades Orphanet especificas que no pueden inferirse desde el codigo operacional GRD por si solo.

Por este motivo se realizo una auditoria metodologica y clinica del catalogo antes de usarlo como definicion operacional principal de EPOF.

## Flujo de auditoria

1. Se congelo el catalogo original y los conteos nacionales/hospitalarios.
2. Se generaron flags automaticas:
   - `STRUCTURAL_MISMATCH`
   - `NO_ORPHA_ICD_EVIDENCE`
   - `MULTIPLE_ORPHA_MAPPING`
   - `HIGH_IMPACT_NATIONAL`
   - `HIGH_IMPACT_H113130`
3. Se priorizaron 642 codigos por impacto nacional, impacto hospitalario y riesgo de mapeo.
4. Se genero una primera matriz de decisiones automaticas.
5. Se preparo un paquete de revision clinica por codigo.
6. Un agente clinico especializado valido 357 codigos priorizados usando evidencia Orphanet y reglas clinicas.
7. Se consolidaron las decisiones finales en `decisiones_por_codigo_validado.csv`.

## Estados finales del catalogo

| Decision final | Codigos | Uso en analisis principal |
|---|---:|---|
| `KEEP` | 341 | Incluido |
| `MAP_TO_SPECIFIC_ORPHA` | 93 | Incluido |
| `NARROW_DEFINITION` | 118 | Excluido del analisis principal; candidato a reglas futuras |
| `REVIEW_CLINICAL` | 44 | Excluido hasta revision humana adicional |
| `EXCLUDE` | 46 | Excluido |

El catalogo auditado conservador incluye `KEEP + MAP_TO_SPECIFIC_ORPHA`: 434 codigos unicos y 701 filas de catalogo.

## Escenarios reportados

| Escenario | Definicion | Uso |
|---|---|---|
| `original` | Catalogo completo original | Comparacion y reproducibilidad historica |
| `auditado_conservador` | Solo `KEEP` y `MAP_TO_SPECIFIC_ORPHA` | Resultado principal recomendado |
| `sensibilidad_sin_exclude` | Excluye solo codigos `EXCLUDE` | Limite superior plausible |

## Impacto nacional

| Metrica | Original | Auditado conservador | Reduccion |
|---|---:|---:|---:|
| Eventos EPOF principales | 76,215 | 42,445 | 44.3% |
| Pacientes EPOF principales | 64,344 | 34,632 | 46.2% |
| Casos de odisea | 25,962 | 16,300 | 37.2% |
| Pacientes con odisea | 19,151 | 11,566 | 39.6% |

## Impacto Hospital 113130

| Metrica | Original | Auditado conservador | Reduccion |
|---|---:|---:|---:|
| Eventos EPOF principales | 1,397 | 524 | 62.5% |
| Pacientes EPOF principales | 1,205 | 395 | 67.2% |
| Proporcion EPOF en egresos | 7.42% | 2.78% | - |
| Odisea tipo notebook | 406 | 232 | 42.9% |
| Primera EPOF tardia estricta | 227 | 101 | 55.5% |

## Regla operacional usada en resultados regenerados

Para los resultados principales regenerados se considera EPOF si:

1. `DIAGNOSTICO1` pertenece a `catalogo_epof_auditado.csv`.
2. El codigo tiene decision final `KEEP` o `MAP_TO_SPECIFIC_ORPHA`.
3. Para odisea diagnostica, el diagnostico EPOF aparece despues de al menos un evento previo del mismo paciente.

Los codigos `NARROW_DEFINITION` no se incluyen automaticamente, aunque varios tienen reglas estrechas propuestas. Esto evita incorporar casos no raros por codigos amplios hasta que esas reglas se implementen y validen con datos longitudinales adicionales.

## Archivos regenerados

### Hospital 113130

- `outputs/hospital_113130_epof_auditado/briefing_hospital_113130_epof.md`
- `outputs/hospital_113130_epof_auditado/hospital_113130_metricas_resumen.csv`
- `outputs/hospital_113130_epof_auditado/hospital_113130_eventos_epof_principal.csv`
- `outputs/hospital_113130_epof_auditado/hospital_113130_primera_epof_tardia.csv`
- `outputs/hospital_113130_epof_auditado/dashboard_posicion_epof_113130.png`
- `outputs/hospital_113130_epof_auditado/scatter_posicion_hospitales_113130.png`
- `outputs/hospital_113130_epof_auditado/heatmap_trayectorias_puente_113130.png`

### Figura principal

- `figura_principal_preprint_auditada.png`
- `figura_principal_preprint_auditada.pdf`
- `figura_principal_preprint_auditada_panel_c.csv`
- `figura_principal_preprint_auditada_panel_d_volcano.csv`

### Asociaciones bridge-code

- `auditoria_catalogo_epof/outputs/bridge_code_associations/bridge_code_associations_auditadas_soporte10.csv`
- `auditoria_catalogo_epof/outputs/bridge_code_associations/bridge_code_associations_auditadas_paciente_q005.csv`
- `auditoria_catalogo_epof/outputs/bridge_code_associations/bridge_code_associations_auditadas_no_same_q005.csv`
- `auditoria_catalogo_epof/outputs/bridge_code_associations/bridge_code_associations_auditadas_evento_soporte10.csv`
- `auditoria_catalogo_epof/outputs/bridge_code_associations/bridge_code_associations_resumen.md`

La tabla principal usa unidad paciente y conserva asociaciones EPOF-bridge con al menos 10 pacientes en el par directo. Para cada par se reporta OR, IC95%, p-valor de Fisher exact bilateral y q-valor Benjamini-Hochberg. El Panel D de la figura principal representa esta tabla primaria como volcano plot; se incluye además una tabla de sensibilidad a nivel evento/caso.

Resultado auditado: 143 asociaciones cumplieron soporte >=10 pacientes; 141 tuvieron q < 0.05 a nivel paciente. De ellas, 60 fueron pares same-code y 81 fueron asociaciones no same-code significativas.

## Frase sugerida para metodos

Se construyo una definicion operacional auditada de EPOF a partir de la homologacion Orphanet-CIE10. Los codigos fueron priorizados por impacto epidemiologico y riesgo de error de mapeo, y luego clasificados como `KEEP`, `MAP_TO_SPECIFIC_ORPHA`, `NARROW_DEFINITION`, `REVIEW_CLINICAL` o `EXCLUDE`. El analisis principal incluyo solo codigos `KEEP` y `MAP_TO_SPECIFIC_ORPHA`; los codigos amplios o no resueltos fueron excluidos del analisis principal y reservados para analisis de sensibilidad o revision clinica adicional.

## Limitaciones

- La auditoria mejora especificidad, pero puede reducir sensibilidad para fenotipos raros codificados con CIE-10 amplios.
- Las reglas `NARROW_DEFINITION` aun no estan implementadas en el analisis principal.
- El analisis usa `DIAGNOSTICO1`; incorporar diagnosticos secundarios puede cambiar conteos y trayectorias.
- `IR_29301_PESO` se usa como proxy de complejidad/costo, no como monto monetario.
