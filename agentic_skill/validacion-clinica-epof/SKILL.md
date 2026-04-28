---
name: validacion-clinica-epof
description: Replica el razonamiento de un clinico que valida codigos CIE-10 del catalogo EPOF-Orphanet llenando `plantilla_validacion_clinica.csv`. Usa este skill cuando el usuario pida validar, completar, auditar clinicamente o llenar la plantilla de revision clinica del catalogo EPOF, o cuando hable de revisar codigos CIE-10 propuestos como EPOF, completar las columnas `decision_final_clinica` / `fundamento_clinico` / `accion_catalogo_final`, o procesar fichas de `evidencia/revision_clinica/fichas_por_codigo/`. Tambien se aplica cuando el usuario menciona ejecutar la pasada agentica del Agente Clinico-CIE10 descrito en `PLAN_AUDITORIA_AGENTICA.md`. El skill toma un subconjunto de codigos (por rango, flag o lista), lee la ficha de cada uno, aplica las reglas metodologicas del plan y produce filas validadas con decision, confianza, fundamento y accion concreta para el catalogo final.
---

# Validacion clinica de codigos EPOF (catalogo Orphanet)

Este skill convierte la pasada inicial automatica del catalogo EPOF en decisiones clinicas trazables, replicando lo que haria un especialista humano al revisar `auditoria_catalogo_epof/evidencia/revision_clinica/plantilla_validacion_clinica.csv`. La auditoria completa esta descrita en `auditoria_catalogo_epof/PLAN_AUDITORIA_AGENTICA.md`; este skill implementa el "Agente Clinico-CIE10" de ese plan.

El producto del skill es un set de filas con las columnas clinicas completadas (decision_final_clinica, confianza_final_clinica, fundamento_clinico, requiere_definicion_estrecha, definicion_estrecha_sugerida, accion_catalogo_final, comentario_para_metodos, revisor_clinico, fecha_revision), listas para fusionarse en la plantilla maestra.

## Cuando usar este skill

Triggers tipicos:

- "Valida estos codigos de la plantilla clinica"
- "Completa decision_final_clinica para los primeros 30 codigos"
- "Corre el agente clinico para los codigos con flag NO_ORPHA_ICD_EVIDENCE"
- "Audita clinicamente Q53.1, G47.3 y D69.3"
- "Revision clinica de codigos EPOF de alto impacto"

No usar para:

- Calcular impacto cuantitativo (eso lo hace `aplicar_catalogo_auditado.py`).
- Generar nuevas fichas (eso lo hace `generar_paquetes_revision_clinica.py`).
- Modificar decisiones ya validadas por un revisor humano (`fecha_revision` no vacia).

## Flujo de trabajo

1. **Seleccionar codigos a validar.** Usar `scripts/seleccionar_codigos.py` para filtrar la plantilla por rango de rank, decision propuesta, flag o lista explicita. La salida es un JSON con una entrada por codigo, incluyendo el path de la ficha.
2. **Para cada codigo, leer evidencia disponible.** Leer la ficha en `evidencia/revision_clinica/fichas_por_codigo/<NNN>_<CODIGO>.md`. Si no existe ficha, usar solo la fila CSV.
3. **Razonar la decision.** Aplicar el algoritmo descrito en "Algoritmo clinico" mas abajo. Para casos ambiguos o con flag `NO_ORPHA_ICD_EVIDENCE`, usar WebSearch a Orphanet o MedlinePlus para confirmar prevalencia y especificidad CIE-10.
4. **Producir la fila validada.** Llenar todas las columnas clinicas siguiendo el formato exacto descrito en `references/output_format.md`. La firma siempre es `revisor_clinico=agente_clinico_claude` y `fecha_revision` en formato ISO `YYYY-MM-DD`.
5. **Escribir el resultado.** Usar `scripts/escribir_validacion.py` para fusionar las filas validadas de vuelta en la plantilla. El script preserva orden, no toca filas con revisor humano previo, y escribe un backup automatico.

## Decisiones posibles

Las cinco decisiones del plan, por orden de "agresividad" para limpiar el catalogo:

| Decision | Cuando aplicarla |
|---|---|
| `EXCLUDE` | El codigo CIE-10 tiene un significado clinico distinto del raro mapeado y es de alto impacto. La inclusion automatica infla eventos EPOF sin sustento. Requiere flag estructural o evidencia clinica explicita. |
| `NARROW_DEFINITION` | El codigo es clinicamente correcto pero amplio: solo un subconjunto cumple criterio de EPOF. Requiere proponer una regla concreta (codigo + condicion adicional, edad, contexto, codigo asociado). |
| `MAP_TO_SPECIFIC_ORPHA` | El codigo es valido y especifico, pero el catalogo lo cruza con varios ORPHA y hay que elegir uno (el clinicamente coherente con el codigo). |
| `REVIEW_CLINICAL` | La evidencia local es insuficiente para una decision defendible. Suele asignarse cuando falta CIE10_Orphanet, hay etiqueta corrupta, o el patron de pacientes no permite inferir si el codigo se usa como raro o como entidad comun. |
| `KEEP` | El mapeo es coherente, el codigo es razonablemente especifico para la entidad rara, y los patrones de uso (eventos repetidos del mismo codigo, odiseas con codigos relacionados, peso GRD plausible) son consistentes con uso clinico real como EPOF. |

Detalles, ejemplos y tablas de decision por flag estan en `references/decision_rules.md`. Es muy importante leer ese archivo antes de validar el primer lote: contiene la logica que diferencia codigos que se ven similares pero merecen decisiones distintas.

## Algoritmo clinico (que hace el revisor por cada codigo)

El razonamiento clinico del skill no debe ser una checklist mecanica; debe imitar como un especialista mira el codigo. La secuencia razonable es:

**Paso 1 — Entender que es el codigo CIE-10 en la practica chilena/latina.** Evaluar si el codigo es un descriptor especifico (ej. `Q70.4` polidactilia) o uno amplio/inespecifico (ej. `G40.4` epilepsia generalizada otra, `J98.4` otros trastornos pulmonares). Los codigos terminados en `.8` u `.9` casi siempre son inespecificos y merecen escrutinio adicional.

**Paso 2 — Evaluar la coherencia codigo ↔ etiqueta Orphanet.** Comparar `nombre_orphanet_original` con el codigo. Si la etiqueta Orphanet describe una entidad clinica completamente distinta del codigo CIE-10 operacional (ej. Q53.1 testiculo no descendido vs. anemia megaloblastica sensible a tiamina), eso es un mismatch estructural que justifica `EXCLUDE` cuando el codigo tiene impacto significativo.

**Paso 3 — Mirar las flags automaticas.** Combinar las pistas:

- `STRUCTURAL_MISMATCH`: el CIE10_Colombia no esta en CIE10_Orphanet. Senal fuerte hacia `EXCLUDE` o `MAP_TO_SPECIFIC_ORPHA`.
- `NO_ORPHA_ICD_EVIDENCE`: Orphanet no registra CIE-10 para esa entidad. Senal hacia `REVIEW_CLINICAL` salvo que la prevalencia sea claramente <1/2000 y el codigo especifico.
- `MULTIPLE_ORPHA_MAPPING`: varias entidades raras comparten el codigo. Considerar `MAP_TO_SPECIFIC_ORPHA` (elegir el ORPHA mas coherente) o `NARROW_DEFINITION` si ninguna calza.
- `HIGH_IMPACT_*`: ojo, las decisiones de exclusion pesan mas; exigir mas evidencia antes de excluir si la senal clinica es debil.

**Paso 4 — Mirar el patron de pacientes en las tablas de ejemplo.** Las trayectorias del Hospital 113130 y nacionales contienen pistas potentes:

- Si el codigo a validar aparece repetidamente en el mismo paciente (varios egresos), es senal de uso real como diagnostico cronico → favorece `KEEP`.
- Si solo aparece como codigo puente aislado entre codigos comunes (`A09.0`, `J20.9`, `Z76.2`, `R50.9`), es senal de uso codificacional incidental → favorece `NARROW_DEFINITION` o `EXCLUDE`.
- Si los diagnosticos co-ocurrentes son del mismo grupo clinico (ej. anemia + transfusion + esplenomegalia para D58.x), refuerza coherencia clinica → favorece `KEEP`.
- Pesos GRD altos (>2.5) sugieren hospitalizacion compleja consistente con enfermedad grave/rara.

**Paso 5 — Verificar Orphanet vigente.** Esta verificacion es OBLIGATORIA en cualquiera de estos casos:

- Flag `NO_ORPHA_ICD_EVIDENCE` presente.
- El nombre Orphanet del catalogo contiene la marca `OBSOLETO:`.
- El ORPHA del catalogo es de un digito o dos digitos (numeros muy bajos suelen ser entidades reasignadas en Orphanet).
- La etiqueta Orphanet del catalogo describe una entidad polisindromica o sindromica rara que parece no calzar con el codigo CIE-10 simple (ej. Q44.2 atresia biliar mapeado a "Sindrome de Martinez-Frias").

En estos casos, hacer WebSearch acotada a `orpha.net` con el termino clinico del codigo CIE-10 (ej. "biliary atresia site:orpha.net" o "atresia biliar site:orpha.net") y leer la entrada actual. Esto es importante porque Orphanet retira y reasigna entidades con frecuencia: una entidad obsoleta no significa que el codigo CIE-10 no tenga una entidad rara vigente que lo reemplace. Lo mas probable es que SI exista una o varias entradas vigentes con el mismo CIE-10.

Si despues de la busqueda la decision sigue siendo dudosa o la confianza es baja para un caso sin esos triggers, hacer una busqueda web complementaria (MedlinePlus, ClinicalKey) y usar la prevalencia y la lista de CIE-10 reportada para confirmar. Si la prevalencia es claramente >1/2000 y no es ultra-rara, considerar `EXCLUDE` o `NARROW_DEFINITION`.

**No usar `REVIEW_CLINICAL` cuando la busqueda Orphanet ya entrega una entrada vigente con CIE-10 coincidente.** Ese caso es `MAP_TO_SPECIFIC_ORPHA` apuntando al ORPHA correcto.

**Paso 6 — Asignar confianza honesta.** `alta` solo cuando hay flag estructural inequivoca o la evidencia local converge en una direccion. `baja` cuando el caso depende de juicio clinico fino que un revisor humano deberia ratificar. `media` para todo lo demas.

**Paso 7 — Redactar `fundamento_clinico` y `accion_catalogo_final`.** El fundamento debe explicar el razonamiento en 2-4 oraciones, citando el codigo, la entidad Orphanet y la senal clinica clave (mismatch estructural, especificidad, patron de pacientes, prevalencia). La accion debe ser concreta: "Excluir del catalogo principal", "Mantener solo si co-ocurre con G93.1", "Cambiar mapeo a ORPHA 661", "Mantener para sensibilidad, no para principal".

## Reglas no negociables

Estas reglas no son rigidas para hacer perder espacio mental al modelo, sino porque la auditoria depende de su consistencia. Romperlas invalida la trazabilidad metodologica del paper:

- **Nunca usar el nombre Orphanet como prueba suficiente.** Si la etiqueta Orphanet dice "X" pero el codigo CIE-10 cubre tambien "Y, Z, W" en la practica, el codigo es amplio y debe tratarse como tal, sin importar lo elegante del nombre.
- **Nunca forzar `KEEP` para casos dudosos** solo porque el codigo aparezca con alto impacto. Alto impacto + duda = razon para mas escrutinio, no menos.
- **Nunca proponer `EXCLUDE` para codigos especificos raros** (ej. los que empiezan con `E7x`, `E8x` para errores innatos del metabolismo) sin evidencia explicita de mismatch.
- **Si la decision propuesta inicial es coherente con el algoritmo, ratificarla**, no inventar una distinta solo por mostrar trabajo. La pasada inicial ya tiene reglas razonables; el agente clinico anade juicio donde la regla automatica no alcanza.
- **`requiere_definicion_estrecha = "si"` solo cuando la decision final es `NARROW_DEFINITION`**. En otros casos dejar `"no"`. Esto incluye `EXCLUDE`, `KEEP`, `MAP_TO_SPECIFIC_ORPHA` y `REVIEW_CLINICAL`: ninguna de esas requiere definicion estrecha.
- **`definicion_estrecha_sugerida` debe ser ejecutable**: una regla que un script pueda aplicar (codigos co-ocurrentes, condicion etaria, contexto), no una descripcion narrativa.
- **`comentario_para_metodos` debe poder citarse en el paper**: 1 oracion neutra que justifique la decision en lenguaje epidemiologico, sin jerga interna como "flag" o "workpack".
- **No devolver `REVIEW_CLINICAL` por flojera de buscar en Orphanet.** Si la busqueda Orphanet entrega una o mas entradas vigentes con CIE-10 coincidente, la decision es `MAP_TO_SPECIFIC_ORPHA` (apuntando a la(s) ORPHA correcta(s)), no `REVIEW_CLINICAL`. `REVIEW_CLINICAL` queda reservado para casos donde la busqueda Orphanet tampoco resuelve el ambigue.
- **Tipo de salida estricto.** Todos los campos del JSON son strings. `requiere_definicion_estrecha` es `"si"` o `"no"` (string), nunca `true`/`false` (booleano). `definicion_estrecha_sugerida` es string vacio `""` cuando no aplica, nunca `null`. Esto importa porque el script `escribir_validacion.py` rechaza el JSON si los tipos no calzan.

## Salida estructurada

Cada codigo validado produce un objeto JSON con esta forma exacta (luego se fusiona en el CSV):

```json
{
  "cie10_codigo": "Q53.1",
  "decision_final_clinica": "EXCLUDE",
  "confianza_final_clinica": "alta",
  "fundamento_clinico": "Q53.1 corresponde a testiculo no descendido unilateral...",
  "requiere_definicion_estrecha": "no",
  "definicion_estrecha_sugerida": "",
  "accion_catalogo_final": "Excluir del catalogo principal y del catalogo de sensibilidad.",
  "comentario_para_metodos": "Codigo excluido por mismatch estructural con la entidad rara mapeada y alto volumen no atribuible a la enfermedad rara propuesta.",
  "revisor_clinico": "agente_clinico_claude",
  "fecha_revision": "2026-04-25"
}
```

Detalles columna por columna y ejemplos de prosa aceptable para cada decision en `references/output_format.md`.

## Modo de invocacion

El uso esperado de extremo a extremo es:

```bash
# 1. Seleccionar codigos a validar (por rango de rank, decision propuesta, flag o lista)
python auditoria_catalogo_epof/skills/validacion-clinica-epof/scripts/seleccionar_codigos.py \
    --plantilla auditoria_catalogo_epof/evidencia/revision_clinica/plantilla_validacion_clinica.csv \
    --rank-max 10 \
    --output /tmp/lote_validacion.json

# 2. Leer cada ficha y producir decisiones (esta parte la hace el agente siguiendo SKILL.md)

# 3. Fusionar las decisiones en la plantilla
python auditoria_catalogo_epof/skills/validacion-clinica-epof/scripts/escribir_validacion.py \
    --plantilla auditoria_catalogo_epof/evidencia/revision_clinica/plantilla_validacion_clinica.csv \
    --decisiones /tmp/decisiones_lote.json \
    --backup
```

Filtros disponibles del selector (combinables): `--rank-max N`, `--rank-min N`, `--decision-propuesta KEEP`, `--flag STRUCTURAL_MISMATCH`, `--codigos Q53.1,G47.3,D69.3`, `--solo-pendientes` (omitir filas ya validadas por humano).

El script de escritura nunca sobrescribe filas con `revisor_clinico` ya distinto de vacio o de `agente_clinico_claude`, salvo `--force`. Esto protege las decisiones que un humano ya firmo.

## Cuando rendirse y devolver REVIEW_CLINICAL

A veces la decision honesta es no decidir. Si despues de leer la ficha completa, evaluar flags y consultar Orphanet la evidencia sigue siendo contradictoria (ej. codigo amplio + mapeo plausible + patron de pacientes mixto + prevalencia ambigua), la decision correcta es `REVIEW_CLINICAL` con `confianza_final_clinica = baja`. Esto le ahorra al revisor humano tener que desarmar una decision sobre-confiada.

## Recursos

- `references/decision_rules.md` — explicacion ampliada de las 5 decisiones, ejemplos comparativos, tabla de mapeo flag → decision tipica.
- `references/output_format.md` — formato exacto de cada columna, ejemplos de prosa, errores tipicos a evitar.
- `scripts/seleccionar_codigos.py` — filtra la plantilla y produce un JSON de trabajo.
- `scripts/escribir_validacion.py` — fusiona decisiones en el CSV con backup automatico.

## Notas de contexto

El catalogo bajo auditoria es `Semana_I_2025/CIE_10_ER/homologacion_orphanet_final_20250702_075313_con_orpha.csv` y los analisis afectados son las metricas de odiseas diagnosticas EPOF a nivel nacional y del Hospital Exequiel Gonzalez Cortes (codigo 113130). El proposito ultimo de las decisiones que produce este skill es generar un catalogo auditado conservador y un escenario de sensibilidad, no reemplazar el catalogo original.
