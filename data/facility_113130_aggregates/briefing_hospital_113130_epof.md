# Análisis de enfermedades raras y trayectorias diagnósticas

**Hospital:** 113130 | Hospital Dr. Exequiel González Cortés (Santiago, San Miguel)
**Escenario:** auditado_conservador

## Lectura ejecutiva

- El hospital concentra **524 eventos con código RD como diagnóstico principal** en **395 pacientes**. Esto equivale a **2.8%** de sus egresos registrados y lo ubica en el **ranking 5/68 por proporción RD** y **35/68 por volumen absoluto**.
- En el corte auditado equivalente al notebook hay **231 casos de odisea** asociados al hospital, **ranking 27/68** por volumen. Normalizado por tamaño, son **12.3 casos por 1.000 egresos**, **ranking 5/68**.
- Al reconstruir el corte del hospital con fechas corregidas, aparecen **232 episodios tipo notebook** y **101 episodios estrictos de primera RD tardía** en **97 pacientes**. Esta segunda cifra es mejor para hablar de odisea diagnóstica propiamente tal; la primera mide carga de trayectorias/reingresos posteriores.
- En los episodios estrictos, la mediana hasta primera RD tardía es **216 días** y **26 casos** superan un año. La mediana nacional filtrada por este catálogo es **129 días**.
- La posición del hospital es distinta según la pregunta: no es el mayor volumen nacional, pero sí es un **centro de alta concentración relativa de RD y odiseas por egreso**, comparable con otros hospitales pediátricos de Santiago.

## Figuras

**Dashboard: audited rare-disease burden and diagnostic odysseys.** Four-panel summary of the target hospital position, annual activity, leading audited RD diagnoses and time-to-diagnosis distribution.

**Hospital position among national centers.** Each point is a hospital; axes compare audited RD-coded primary-diagnosis events and audited diagnostic-odyssey cases, while marker area is scaled by total discharges.

**Bridge diagnosis immediately before strict late-first RD.** Rows show the last diagnosis before the audited rare-disease code; columns show audited RD diagnoses; cells count strict late-first RD cases.

![Dashboard: audited rare-disease burden and diagnostic odysseys](dashboard_posicion_epof_113130.png)

![Hospital position among national centers](scatter_posicion_hospitales_113130.png)

![Bridge diagnosis immediately before strict late-first RD](heatmap_trayectorias_puente_113130.png)


## Métricas principales

| Métrica | Valor |
|---|---:|
| Egresos/eventos totales del hospital | 18,839 |
| Pacientes totales en eventos del hospital | 12,337 |
| Eventos RD en diagnóstico principal | 524 |
| Pacientes con RD en diagnóstico principal | 395 |
| Proporción RD en egresos | 2.8% |
| Casos odisea exportados por notebook | 231 |
| Casos odisea por 1.000 egresos | 12.3 |
| Reconstrucción tipo notebook, fechas corregidas | 232 |
| Primera RD tardía, estricta | 101 |
| Mediana días, primera RD tardía | 216 |
| Promedio eventos previos, primera RD tardía | 2.5 |
| Primera RD tardía con 3+ eventos previos | 29 |
| Primera RD tardía con más de 1 año | 26 |

## Comparación pediátrica Santiago

|   cod_hospital | nombre_hospital                                                         |   epof_eventos_principal |   epof_pacientes_principal |   odisea_casos |   odisea_por_1000_eventos |   tiempo_mediana_dias |
|---------------:|:------------------------------------------------------------------------|-------------------------:|---------------------------:|---------------:|--------------------------:|----------------------:|
|         112102 | Hospital de Niños Dr. Luis Calvo Mackenna (Santiago, Providencia)       |                     1393 |                       1090 |            797 |                   32.9216 |                   138 |
|         109101 | Hospital Clínico de Niños Dr. Roberto del Río (Santiago, Independencia) |                      956 |                        738 |            476 |                   23.6522 |                    95 |
|         113130 | Hospital Dr. Exequiel González Cortés (Santiago, San Miguel)            |                      524 |                        395 |            231 |                   12.2618 |                   153 |

## Códigos RD principales del hospital

| epof_codigo   |   eventos |   pacientes |
|:--------------|----------:|------------:|
| Q17.2         |        60 |          39 |
| D69.3         |        43 |          35 |
| D69.0         |        41 |          35 |
| D57.0         |        41 |          20 |
| D76.1         |        16 |           9 |
| E84.9         |        14 |          10 |
| Q44.2         |        13 |          10 |
| E74.3         |        11 |           1 |
| P27.1         |        11 |          11 |
| I15.1         |         8 |           6 |
| D58.0         |         8 |           7 |
| Q74.1         |         8 |           8 |

## Primera RD tardía: códigos más frecuentes

| epof_codigo   |   casos |   pacientes |   tiempo_mediana_dias |   eventos_previos_promedio |
|:--------------|--------:|------------:|----------------------:|---------------------------:|
| D57.0         |      11 |          11 |                 336   |                    2.63636 |
| E84.9         |       6 |           6 |                 270   |                    1.83333 |
| I15.1         |       6 |           6 |                 160   |                    2.83333 |
| D76.1         |       4 |           4 |                   9.5 |                    2.25    |
| D69.0         |       3 |           3 |                  41   |                    1.33333 |
| Q17.2         |       3 |           3 |                 349   |                    1.33333 |
| D82.3         |       3 |           3 |                  52   |                    2.66667 |
| D61.0         |       2 |           2 |                 219.5 |                    1       |
| E23.2         |       2 |           2 |                 221   |                    1.5     |
| D58.0         |       2 |           2 |                 307   |                    2       |
| Q79.0         |       2 |           2 |                 269   |                    3       |
| E16.1         |       2 |           2 |                 250.5 |                    2.5     |

## Episodios tipo notebook: códigos más frecuentes

| epof_codigo   |   casos |   pacientes |   tiempo_mediana_dias |   eventos_previos_promedio |
|:--------------|--------:|------------:|----------------------:|---------------------------:|
| D57.0         |      33 |          16 |                 458   |                    5.42424 |
| Q17.2         |      24 |          20 |                 478   |                    1.375   |
| D69.0         |      12 |          12 |                  11   |                    1.25    |
| D76.1         |      12 |           7 |                 177.5 |                    4.33333 |
| D69.3         |      11 |           6 |                  94   |                    2.45455 |
| E84.9         |      10 |           7 |                 327   |                    3.5     |
| E74.3         |      10 |           1 |                  41.5 |                    6       |
| I15.1         |       8 |           6 |                 160   |                    2.75    |
| Q44.2         |       6 |           4 |                  25.5 |                    2.83333 |
| K52.8         |       5 |           2 |                 720   |                   17       |

## Diagnósticos previos frecuentes antes de primera RD tardía

| diagnostico_previo   |   casos |
|:---------------------|--------:|
| Z51.1                |      13 |
| E74.3                |      11 |
| D57.1                |       9 |
| E84.0                |       8 |
| D70                  |       8 |
| J20.9                |       8 |
| N18.5                |       7 |
| Z29.2                |       5 |
| P07.1                |       4 |
| R50.9                |       4 |
| Z51.4                |       4 |
| C92.0                |       4 |
| G72.4                |       4 |
| T85.7                |       3 |
| D64.9                |       3 |

## Trayectorias puente frecuentes

| trayectoria_puente_epof   |   casos |
|:--------------------------|--------:|
| E84.0 -> E84.9            |       4 |
| N18.5 -> I15.1            |       3 |
| D61.9 -> D76.1            |       2 |
| D57.1 -> D57.0            |       2 |
| P07.1 -> D18.1            |       1 |
| P22.0 -> Q78.0            |       1 |
| G93.2 -> P27.1            |       1 |
| T82.7 -> K52.8            |       1 |
| M33.2 -> D82.3            |       1 |
| G40.8 -> E76.2            |       1 |
| D50.9 -> I77.8            |       1 |
| Q38.1 -> D69.0            |       1 |
| P07.3 -> Q43.8            |       1 |
| R45.1 -> F80.1            |       1 |
| T21.2 -> D57.1            |       1 |

## Interpretación para reunión con dirección

1. **Alta concentración relativa:** aunque el hospital ocupa una posición media-alta por volumen absoluto, está entre los primeros lugares al ajustar por tamaño. Esto sostiene una conversación de hospital pediátrico con rol trazador en RD.
2. **Brecha de oportunidad:** la mediana de 216 días en primera RD tardía indica que el problema no es solo volumen, sino tiempo de convergencia diagnóstica. Los casos de más de un año son un grupo acotado y auditable.
3. **Códigos dominantes auditados:** tras excluir códigos no validados para el análisis principal, los códigos dominantes cambian y deben interpretarse como familias de ruta clínica/codificación bajo catálogo auditado. En el briefing se muestran códigos, no nombres diagnósticos, porque algunos CIE-10 mantienen mapeos Orphanet múltiples o reglas específicas.
4. **Trayectorias repetidas:** la diferencia entre episodios tipo notebook y primera RD tardía muestra que parte de la carga corresponde a reingresos/seguimiento posterior al diagnóstico. Para gestión hospitalaria eso sigue siendo carga RD; para odisea diagnóstica estricta conviene usar la segunda métrica.
5. **Acción concreta sugerida:** construir una lista de pacientes con primera RD tardía, 3+ eventos previos o más de un año hasta diagnóstico, y revisar si existieron puntos de derivación, genética, comités o codificación DRG/GRD-IR que puedan protocolizarse.

## Notas metodológicas

- La definición base replica el notebook: código RD en `DIAGNOSTICO1` posterior a al menos un evento previo.
- La reconstrucción local corrige fechas mixtas del archivo crudo con `format="mixed"` y `dayfirst=True`; por eso aparecen eventos 2023 que en el CSV exportado quedan con tiempo faltante.
- `IR_29301_PESO` se interpreta como proxy GRD de complejidad/costo, no como monto monetario.
- El análisis usa diagnóstico principal para mantener compatibilidad con el notebook. Si se incorporan diagnósticos secundarios, los conteos pueden cambiar.
- Nacional filtrado por el catálogo usado en este escenario: 16,300 casos, 11,566 pacientes, mediana 129 días y promedio de 5.8 eventos previos.
