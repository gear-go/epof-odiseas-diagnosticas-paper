# Plan de auditoria agentica del catalogo EPOF-Orphanet

Fecha: 2026-04-25  
Alcance inicial: catalogo `Semana_I_2025/CIE_10_ER/homologacion_orphanet_final_20250702_075313_con_orpha.csv` y su impacto en los analisis GRD de odiseas diagnosticas.

## Resumen ejecutivo

Si, una arquitectura agentica es una buena idea para esta auditoria, pero solo si se usa como mecanismo de control cruzado y no como reemplazo del criterio clinico. El problema detectado no es un bug simple: combina errores de homologacion, codigos CIE-10 demasiado amplios, etiquetas Orphanet ambiguas, codigos que no coinciden con el diagnostico real y codigos frecuentes que inflan metricas hospitalarias.

La propuesta es dividir la auditoria en agentes especializados, cada uno con una responsabilidad acotada y una salida estructurada. El producto final debe ser una tabla maestra de decision por codigo CIE-10 con estados `KEEP`, `EXCLUDE`, `REVIEW_CLINICAL`, `NARROW_DEFINITION` o `MAP_TO_SPECIFIC_ORPHA`, mas un reporte de impacto sobre las metricas actuales.

## Objetivos

1. Identificar codigos CIE-10 del catalogo que no deberian clasificar automaticamente un egreso como EPOF.
2. Separar errores evidentes de homologacion de codigos clinicamente raros pero inespecificos.
3. Cuantificar cuanto cambian los resultados nacionales y del Hospital Exequiel Gonzalez Cortes al aplicar una version auditada del catalogo.
4. Generar evidencia trazable para que un equipo clinico valide las decisiones finales.
5. Dejar una arquitectura reproducible para repetir la auditoria cuando cambie el catalogo.

## Estructura propuesta de carpeta

```text
auditoria_catalogo_epof/
  PLAN_AUDITORIA_AGENTICA.md
  README.md
  inputs/
    catalogo_original_snapshot.csv
    codigos_detectados_hospital_113130.csv
    codigos_detectados_nacional.csv
  workpacks/
    01_priorizacion_codigos.csv
    02_revision_mapeo_orphanet.csv
    03_revision_clinica_cie10.csv
    04_revision_impacto_grd.csv
  outputs/
    catalogo_epof_auditado.csv
    decisiones_por_codigo.csv
    codigos_excluidos.csv
    codigos_revision_clinica.csv
    impacto_metricas_hospital_113130.csv
    impacto_metricas_nacional.csv
    reporte_auditoria_catalogo_epof.md
  scripts/
    construir_workpacks.py
    aplicar_catalogo_auditado.py
    comparar_metricas_pre_post.py
  evidencia/
    notas_revision_clinica.md
    ejemplos_casos_trazadores.md
```

## Arquitectura agentica

### 1. Agente Coordinador

Responsabilidad:

- Define el universo de codigos a auditar.
- Asigna prioridades por impacto.
- Consolida decisiones conflictivas entre agentes.
- Mantiene la tabla maestra de decisiones.

Entradas:

- Catalogo original.
- Tabla de auditoria hospitalaria ya generada.
- Frecuencias nacionales y hospitalarias.
- Casos de primera EPOF tardia.

Salida:

- `workpacks/01_priorizacion_codigos.csv`
- Lista ordenada de codigos por riesgo e impacto.

### 2. Agente de Mapeo Orphanet-CIE10

Responsabilidad:

- Verifica si `CIE10_Colombia` coincide con `CIE10_Orphanet`.
- Detecta errores estructurales como `Q53.1 -> D53.1`.
- Identifica mapeos multiples que hacen que el codigo sea demasiado amplio.

Criterios automaticos:

- Si `CIE10_Colombia` no aparece dentro de `CIE10_Orphanet`, marcar `STRUCTURAL_MISMATCH`.
- Si el codigo tiene mas de 3 mapeos Orphanet, marcar `MULTIPLE_ORPHA_MAPPING`.
- Si `CIE10_Orphanet` esta vacio, marcar `NO_ORPHA_ICD_EVIDENCE`.

Salida:

- `workpacks/02_revision_mapeo_orphanet.csv`

### 3. Agente Clinico-CIE10

Responsabilidad:

- Interpreta el significado clinico del codigo CIE-10 usado en GRD.
- Distingue entre codigo especifico raro y codigo comun/amplio.
- Propone si el codigo puede usarse automaticamente o requiere condicion adicional.

Ejemplos de reglas:

- `Q53.1`: excluir como EPOF automatica; corresponde a testiculo no descendido unilateral.
- `Q12.0`: revisar; catarata congenita puede ser rara en algunos sindromes, pero no equivale a atrofia muscular espinal.
- `G47.3`: no excluir automaticamente; apnea del sueno es amplia, pero el mapeo a Sindrome de Ondine requiere definicion estrecha.
- `G40.4`: revisar; codigo amplio de epilepsias generalizadas, no todos los casos son sindromes raros.

Salida:

- `workpacks/03_revision_clinica_cie10.csv`

### 4. Agente de Impacto Epidemiologico-GRD

Responsabilidad:

- Calcula el peso de cada codigo sospechoso en:
  - eventos EPOF principales,
  - pacientes EPOF,
  - casos de odisea tipo notebook,
  - primera EPOF tardia estricta,
  - ranking hospitalario,
  - figura principal de preprint.

Preguntas que debe responder:

- Cuantos eventos desaparecen si se excluyen errores obvios?
- Cambia el ranking del Hospital Exequiel Gonzalez Cortes?
- Cambian los codigos dominantes?
- Cambia la mediana de dias hasta diagnostico?

Salida:

- `workpacks/04_revision_impacto_grd.csv`
- `outputs/impacto_metricas_hospital_113130.csv`
- `outputs/impacto_metricas_nacional.csv`

### 5. Agente de Casos Trazadores

Responsabilidad:

- Selecciona ejemplos concretos de pacientes/codigos para revision clinica.
- Prioriza casos con:
  - codigo sospechoso,
  - alto numero de eventos previos,
  - mas de 1 ano hasta primera EPOF,
  - alto peso GRD,
  - trayectorias puente repetidas.

Salida:

- `evidencia/ejemplos_casos_trazadores.md`

### 6. Agente Revisor Critico

Responsabilidad:

- Busca inconsistencias en las decisiones propuestas por los otros agentes.
- Revisa si se estan excluyendo codigos raros verdaderos por error.
- Marca decisiones que requieren validacion humana obligatoria.

Salida:

- Campo `reviewer_flag` en `decisiones_por_codigo.csv`.
- Seccion de discrepancias en `outputs/reporte_auditoria_catalogo_epof.md`.

## Estados de decision por codigo

La tabla final debe usar estados simples y auditables:

| Estado | Significado | Uso posterior |
|---|---|---|
| `KEEP` | Codigo aceptado como EPOF automatico | Se mantiene en analisis |
| `EXCLUDE` | Codigo no debe clasificar EPOF | Se elimina del set EPOF |
| `REVIEW_CLINICAL` | Requiere juicio clinico antes de decidir | Se excluye de analisis principal o pasa a sensibilidad |
| `NARROW_DEFINITION` | Codigo amplio; solo algunos casos son EPOF | No usar automatico sin regla adicional |
| `MAP_TO_SPECIFIC_ORPHA` | El codigo puede servir, pero asociado a ORPHA especifico | Mantener con mapeo corregido |

## Campos minimos de `decisiones_por_codigo.csv`

```text
cie10_codigo
decision
motivo_decision
confianza
nombre_cie10_operativo
nombre_orphanet_original
orpha_number_original
cie10_orphanet_original
tipo_match_original
eventos_epof_principal_h113130
pacientes_epof_principal_h113130
casos_primera_epof_tardia_h113130
eventos_epof_principal_nacional
casos_odisea_nacional
flags_automaticas
requiere_revision_clinica
comentario_clinico
comentario_metodologico
fecha_decision
revisor
```

## Priorizacion inicial

La primera ola debe auditar los codigos con mayor impacto o mayor evidencia de error:

| Prioridad | Codigo | Razon |
|---:|---|---|
| 1 | `Q53.1` | Error estructural probable; alto impacto hospitalario |
| 1 | `Q12.0` | Mapeo CIE-10 inconsistente con Orphanet |
| 1 | `G04.9` | Codigo inespecifico; mapeado a entidad rara especifica |
| 1 | `G93.4` | Codigo inespecifico; mapeado a deficiencia de GLUT1 |
| 1 | `E84.9` | Codigo amplio/no especificado frente a subcodigos Orphanet |
| 1 | `D76.1` | Mapeo y etiqueta corrupta/inconsistente |
| 2 | `G40.4` | Multiples mapeos; epilepsia amplia |
| 2 | `Q87.0` | Demasiados mapeos Orphanet |
| 2 | `D69.3` | Mezcla posible entre purpura trombocitopenica y Evans |
| 2 | `G47.3` | Codigo amplio; Sindrome de Ondine es subconjunto |
| 2 | `Q43.1` | Mapeos multiples pero clinicamente plausible |
| 2 | `Q74.0` | Mapeos multiples de malformaciones raras |

## Flujo de trabajo recomendado

1. Congelar insumos en `inputs/`.
2. Crear tabla nacional de frecuencia por codigo EPOF.
3. Crear tabla hospitalaria de frecuencia por codigo EPOF.
4. Generar flags automaticas de mapeo.
5. Priorizar codigos por impacto y riesgo.
6. Ejecutar revision por agentes especializados.
7. Consolidar decisiones en `decisiones_por_codigo.csv`.
8. Construir `catalogo_epof_auditado.csv`.
9. Recalcular analisis del hospital 113130.
10. Recalcular metricas nacionales y figura principal.
11. Emitir reporte final con resultados pre/post.

## Reglas de seguridad metodologica

- No usar nombres Orphanet como prueba suficiente si el codigo CIE-10 no coincide.
- No clasificar automaticamente codigos muy amplios como EPOF si solo un subconjunto raro corresponde.
- Separar analisis principal y analisis de sensibilidad.
- Mantener trazabilidad de cada exclusion.
- No borrar el catalogo original; crear una version auditada.
- Toda decision `EXCLUDE` de alto impacto debe tener motivo explicito.
- Toda decision dudosa debe quedar como `REVIEW_CLINICAL`, no forzarse a `KEEP`.

## Analisis principal vs sensibilidad

Se recomienda publicar o presentar tres escenarios:

| Escenario | Catalogo usado | Proposito |
|---|---|---|
| Original | Catalogo actual sin auditoria | Reproducibilidad del notebook existente |
| Conservador | Excluye errores obvios y codigos amplios no validables | Resultado principal recomendado |
| Sensibilidad | Mantiene `REVIEW_CLINICAL` como EPOF posible | Evalua rango maximo plausible |

## Entregables finales

1. `outputs/catalogo_epof_auditado.csv`
2. `outputs/decisiones_por_codigo.csv`
3. `outputs/reporte_auditoria_catalogo_epof.md`
4. `outputs/impacto_metricas_hospital_113130.csv`
5. `outputs/impacto_metricas_nacional.csv`
6. Version actualizada del briefing del hospital.
7. Version actualizada de la figura principal del preprint.
8. Nota metodologica para `EXPLICACION_GRD_Odiseas_Diagnosticas_EPOF.md`.

## Criterio de exito

La auditoria se considera completa cuando:

- Todos los codigos que explican al menos 80% de eventos EPOF nacionales estan clasificados.
- Todos los codigos que explican al menos 95% de eventos EPOF del Hospital 113130 estan clasificados.
- Todos los codigos con flags `STRUCTURAL_MISMATCH` o `NO_ORPHA_ICD_EVIDENCE` estan resueltos o marcados para revision clinica.
- Existe una comparacion pre/post de metricas clave.
- Las decisiones de exclusion tienen evidencia reproducible.

## Proxima accion

Construir el primer script `scripts/construir_workpacks.py`, que tome el catalogo original, `auditoria_mapeos_epof_hospital_113130.csv`, `epof_casos_odisea_detallados.csv` y los eventos nacionales para crear la tabla priorizada de codigos a auditar.
