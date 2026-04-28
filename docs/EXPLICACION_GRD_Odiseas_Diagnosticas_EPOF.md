# Explicación del notebook `GRD_Odiseas_Diagnosticas_EPOF.ipynb`

Este notebook analiza trayectorias clínicas para detectar **odiseas diagnósticas** en enfermedades raras (EPOF): casos donde el diagnóstico correcto aparece tarde, después de múltiples diagnósticos previos y tiempo acumulado de atención.

## Qué hace, en orden

1. **Carga y prepara datos**
- Importa librerías de análisis (`pandas`, `numpy`, `matplotlib`, `seaborn`).
- Carga:
  - `Hospitales.csv` (mapeo de código a nombre de hospital).
  - Catálogo EPOF desde `Semana_I_2025/CIE_10_ER/homologacion_orphanet_final_...csv`.
  - Eventos clínicos (`events_with_rare_disease_chapters3.csv` / `...chapters4.csv`).
- Limpia y completa datos faltantes por paciente (sexo, fecha de nacimiento, hospital, servicio de salud).

2. **Define funciones de trayectoria**
- Extrae diagnósticos por paciente y por evento.
- Calcula edad al diagnóstico y tiempo hasta el diagnóstico EPOF.
- Identifica diagnósticos inespecíficos previos.

3. **Identifica EPOF como diagnóstico tardío**
- Recorre pacientes con al menos un EPOF.
- Marca casos donde el EPOF **no** es el primer evento (`idx > 0`).
- Construye casos de odisea con:
  - número de eventos previos,
  - diagnósticos previos,
  - días hasta diagnóstico,
  - edad,
  - hospital/servicio,
  - peso GRD del evento.

4. **Analiza patrones previos al diagnóstico**
- Frecuencia de diagnósticos previos por EPOF.
- Diagnósticos “señuelo”/confusores.
- Diagnósticos “puente” (el inmediatamente anterior al EPOF).
- Secuencias pre-EPOF (2 diagnósticos antes).

5. **Calcula métricas de odisea (con costos)**
- Para EPOF con al menos 3 casos calcula:
  - eventos previos promedio,
  - tiempo promedio hasta diagnóstico,
  - porcentaje de diagnósticos inespecíficos,
  - costos (usando `IR_29301_PESO` como proxy económico),
  - **índice de odisea** compuesto (0–100).
- Genera ranking de EPOF con mayor odisea diagnóstica.

6. **Genera datos sintéticos**
- Crea trayectorias sintéticas para EPOF prioritarios.
- Genera historias clínicas sintéticas estructuradas (JSON) y narrativas humanas (paciente/cuidador).

7. **Hace análisis demográfico y geográfico**
- Distribución por sexo y edad.
- Análisis por hospital y servicio de salud.
- Exporta resúmenes agregados.

## Archivos de salida principales

- `epof_casos_odisea_detallados.csv`
- `epof_resumen_estadistico.csv`
- `epof_top_diagnosticos_previos.csv`
- `epof_casos_odisea_completo.json`
- `metricas_odiseas_diagnosticas_con_costos.csv`
- `analisis_costos_odiseas_epof.csv`
- `diagnosticos_previos_costosos.csv`
- `patrones_diagnosticos_puente.csv`
- `trayectorias_odiseas_sinteticas.csv`
- `trayectorias_odiseas_sinteticas_mejoradas.csv`
- `historias_clinicas_sinteticas_completas.json`
- `historias_humanas_odiseas_diagnosticas.json`
- `analisis_hospitales_odisea.csv`
- `analisis_servicios_salud_odisea.csv`

## Nota importante

El notebook mezcla bloques iterativos y hay celdas con estado intermedio; por eso, para reproducibilidad conviene ejecutarlo de principio a fin en orden.

## Actualizacion metodologica: catalogo EPOF auditado

Despues del analisis inicial se detecto que el catalogo original de homologacion Orphanet-CIE10 contenia codigos de alto impacto que no debian clasificar automaticamente todos los egresos como EPOF. La auditoria completa esta documentada en `auditoria_catalogo_epof/`.

Para resultados principales actualizados se recomienda usar:

- Catalogo principal: `auditoria_catalogo_epof/outputs/catalogo_epof_auditado.csv`
- Decisiones finales: `auditoria_catalogo_epof/outputs/decisiones_por_codigo_validado.csv`
- Nota metodologica: `NOTA_METODOLOGICA_CATALOGO_EPOF_AUDITADO.md`

La regla principal auditada incluye solo codigos con decision final `KEEP` o `MAP_TO_SPECIFIC_ORPHA`. Los codigos `NARROW_DEFINITION`, `REVIEW_CLINICAL` y `EXCLUDE` quedan fuera del analisis principal hasta implementar reglas estrechas o revision clinica adicional.

Outputs regenerados:

- `outputs/hospital_113130_epof_auditado/`
- `figura_principal_preprint_auditada.png`
- `figura_principal_preprint_auditada.pdf`
