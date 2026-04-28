# Reglas de decision para validacion clinica de codigos EPOF

Este archivo amplia el algoritmo del SKILL.md con ejemplos concretos por decision y una tabla de mapeo flag automatica → decision tipica. Esta pensado para ser leido la primera vez que se usa el skill, y consultado cuando un caso no calza obviamente.

## Las cinco decisiones, en detalle

### EXCLUDE — el codigo no debe clasificar EPOF

Aplica cuando el codigo CIE-10 operacional describe una entidad que no es rara, o cuando el cruce catalogo CIE10 ↔ Orphanet es estructuralmente incorrecto y la inclusion automatica esta inflando metricas. La carga de la prueba para excluir es alta porque eliminar codigos cambia los resultados del paper.

Senales que justifican `EXCLUDE`:

- `STRUCTURAL_MISMATCH` confirmado leyendo la ficha (CIE10_Colombia y CIE10_Orphanet pertenecen a capitulos distintos).
- Codigo de uso pediatrico o quirurgico comun (ej. `Q53.1` testiculo no descendido) con alto volumen hospitalario y mapeo a entidad metabolica/hematologica rara.
- Codigo de sintoma o diagnostico amplio (`R50.9`, `J20.9`) que llego al catalogo por error de homologacion.
- Patron de pacientes en la ficha donde el codigo aparece como puente unico entre eventos comunes, sin co-ocurrencia con codigos del mismo grupo clinico.

Ejemplos canonicos:

- **Q53.1** (Testiculo no descendido unilateral) mapeado a "Sindrome de anemia megaloblastica sensible a tiamina" → `EXCLUDE`, alta confianza. Mismatch estructural total + alto impacto.
- **R50.9** (Fiebre sin especificar) si apareciera mapeado a una entidad rara especifica → `EXCLUDE`. La fiebre no es un EPOF.

Ejemplos de codigos que NO deben excluirse aunque se vean amplios:

- **D69.3** (Purpura trombocitopenica idiopatica) — aunque sea relativamente frecuente como diagnostico hospitalario, ITP cronica con multiples episodios SI corresponde a una entidad de baja frecuencia y la trayectoria de pacientes lo refleja.

### NARROW_DEFINITION — el codigo es valido pero amplio

El codigo CIE-10 es coherente con la entidad rara mapeada, pero abarca tambien otras entidades comunes. La decision correcta no es excluir (perderiamos los casos raros legitimos) ni mantener (atrapariamos demasiado ruido); es proponer una regla mas estrecha que un script pueda aplicar para distinguir el subconjunto raro.

Componentes obligatorios cuando se elige `NARROW_DEFINITION`:

- `requiere_definicion_estrecha = "si"`.
- `definicion_estrecha_sugerida` con una regla EJECUTABLE: codigo asociado, edad, contexto de hospitalizacion, repeticion. No vale "considerar contexto clinico".

Plantillas de regla aceptables:

- `"Mantener solo si co-ocurre con <CODIGO> en el mismo egreso o en historia previa"`.
- `"Mantener solo si edad al diagnostico < N anos"`.
- `"Mantener solo si el paciente tiene >= 3 egresos con el mismo codigo en ventana de N anos"`.
- `"Mantener solo si codigo principal y no codigo secundario"`.

Ejemplos canonicos:

- **G47.3** (Apnea del sueno) — broad. Sindrome de Ondine es un subconjunto. Definicion estrecha sugerida: "Mantener solo si co-ocurre con G47.32, G47.33 explicitos o con codigos respiratorios congenitos en el mismo paciente".
- **G40.4** (Otras epilepsias generalizadas) — broad. Sindromes epilepticos raros son subconjunto. Definicion: "Mantener solo si paciente con >= 2 egresos por epilepsia y co-ocurrencia con codigo de retraso del desarrollo o malformacion cortical".
- **Q12.0** (Catarata congenita) — broad. Subconjunto de cataratas sindromicas raras. Definicion: "Mantener solo si co-ocurre con malformacion sistemica o cromosomopatia".
- **E84.9** (Fibrosis quistica sin especificar) — el catalogo deberia mapear a E84.0/E84.1 especificos. Aqui mejor `MAP_TO_SPECIFIC_ORPHA` o `NARROW_DEFINITION` con regla "Mantener solo si co-ocurre con E84.0/E84.1/E84.8 en historia".

### MAP_TO_SPECIFIC_ORPHA — el codigo sirve, pero hay que elegir un ORPHA (o reemplazar uno obsoleto)

El codigo CIE-10 es razonable y especifico, pero el mapeo Orphanet del catalogo no es el correcto: o el catalogo cruza el codigo con multiples ORPHA y hay que elegir, o el ORPHA del catalogo esta obsoleto/transferido en Orphanet y hay que apuntar al ORPHA vigente.

Senales:

- `MULTIPLE_ORPHA_MAPPING` o ficha con `N ORPHA unicos > 1`.
- Uno de los ORPHA mapeados es claramente el "principal" y los otros son entidades vecinas o variantes.
- El nombre Orphanet del catalogo contiene `OBSOLETO:`.
- El ORPHA del catalogo, al verificarse en orpha.net, esta marcado como reasignado/transferido a otra entidad.
- Flag `NO_ORPHA_ICD_EVIDENCE` PERO la busqueda Orphanet del termino clinico del codigo encuentra una o mas entradas vigentes con CIE-10 coincidente.

Componentes obligatorios:

- `accion_catalogo_final` debe nombrar explicitamente el(los) ORPHA elegido(s) (numero y nombre) y, si aplica, el ORPHA descartado/obsoleto.
- `fundamento_clinico` debe explicar por que se eligio ese ORPHA (incluyendo el resultado de la busqueda Orphanet si aplica).
- Si hay mas de un ORPHA vigente coherente con el codigo, mencionarlos todos en la accion (separados por punto y coma) y dejar la confianza en `media`.

Ejemplos:

- **D69.3** mapeado tanto a "Sindrome de Evans" (1959) como a "OBSOLETO: Deficiencia selectiva de IgA con TACI" (99974). El segundo esta marcado obsoleto en el catalogo y es estructuralmente menos coherente (deficiencia inmunologica vs trombocitopenia). Decision: `MAP_TO_SPECIFIC_ORPHA` con accion "Mantener solo mapeo a ORPHA 1959 (Sindrome de Evans); descartar 99974 (obsoleto)".

- **Q44.2** (atresia biliar) mapeado en el catalogo a "Sindrome de Martinez-Frias" (ORPHA 137862) sin CIE10 Orphanet (`NO_ORPHA_ICD_EVIDENCE`). La busqueda en Orphanet revela que (a) Martinez-Frias fue excluida y transferida a "Sindrome de hipoplasia del pancreas-atresia intestinal-hipoplasia de la vesicula biliar"; (b) Q44.2 corresponde a entradas vigentes "Atresia biliar aislada" (ORPHA 30391) y "Atresia biliar con sindrome de malformacion esplenica / BASM" (ORPHA 244283), ambas con CIE-10 Q44.2 explicito. Decision: `MAP_TO_SPECIFIC_ORPHA` con accion "Descartar mapeo a ORPHA 137862 (transferido en Orphanet); cambiar a ORPHA 30391 (Atresia biliar aislada) y 244283 (BASM), ambos con CIE-10 Q44.2 vigente". Confianza media. Esta es una decision concreta, no `REVIEW_CLINICAL`.

### REVIEW_CLINICAL — la evidencia local no alcanza Y Orphanet tampoco resuelve

Cuando despues de leer la ficha completa, evaluar flags y consultar Orphanet en vivo, la decision sigue siendo dudosa, hay que devolverla al revisor humano. Esta decision no es una debilidad: es la salvaguarda del agente clinico. Pero **debe ser ultimo recurso**, no atajo para evitar buscar.

Antes de elegir `REVIEW_CLINICAL`, confirmar que:

1. Se hizo una busqueda en orpha.net con el termino clinico del codigo (no solo el nombre Orphanet del catalogo).
2. La busqueda no entrega entradas vigentes con CIE-10 coincidente; o entrega varias contradictorias sin via clara para elegir.
3. Los flags estructurales y el patron de pacientes no sugieren `EXCLUDE` o `NARROW_DEFINITION`.

Si una entrada vigente de Orphanet calza con el CIE-10, la decision correcta es `MAP_TO_SPECIFIC_ORPHA` (no `REVIEW_CLINICAL`).

Senales legitimas para `REVIEW_CLINICAL`:

- `NO_ORPHA_ICD_EVIDENCE` Y busqueda Orphanet sin entradas vigentes con CIE-10 coincidente Y prevalencia ambigua.
- Etiqueta Orphanet corrupta y la busqueda externa no permite reconstruir la entidad.
- Patron de pacientes mixto sin senal dominante, codigo amplio sin regla estrecha defendible, y Orphanet sin entrada que aclare.
- Codigo cuyo significado clinico depende fuertemente del contexto local (pediatrico vs adulto, agudo vs cronico) y la guia clinica chilena difiere del estandar Orphanet.

Componentes:

- `confianza_final_clinica = baja` casi siempre.
- `fundamento_clinico` debe describir QUE evidencia falta y QUE deberia consultar el humano (ej. "Verificar con neonatologo si Q44.2 atresia biliar y Sindrome de Martinez-Frias deben considerarse equivalentes en este catalogo").
- `accion_catalogo_final = "Excluir del analisis principal hasta validacion humana; mantener en escenario de sensibilidad"`.

### KEEP — el codigo sigue como EPOF automatico

Aplica cuando el codigo es coherente con la entidad rara, los flags estructurales son benignos o ausentes, el patron de pacientes refleja uso clinico real como diagnostico cronico raro, y la prevalencia confirma rareza.

Senales positivas:

- Mapeo `nombre_exacto` o `nombre_muy_similar` con CIE10_Orphanet coincidente.
- Codigo termina en digito especifico (no `.8` ni `.9`) o el `.8/.9` esta clinicamente justificado.
- Pacientes con multiples egresos por el mismo codigo (uso real como cronico).
- Co-ocurrencia con codigos clinicamente coherentes del mismo capitulo.
- Pesos GRD altos compatibles con hospitalizacion compleja.

Componentes:

- `requiere_definicion_estrecha = "no"`.
- `definicion_estrecha_sugerida = ""`.
- `accion_catalogo_final = "Mantener en catalogo principal sin cambios"` (o variante con observacion menor si aplica).
- `comentario_para_metodos` corto: "Codigo mantenido por coherencia mapeo-uso clinico-prevalencia".

## Tabla de mapeo flag → decision tipica

Esta tabla es heuristica, no determinista. Sirve como punto de partida; la decision final depende de la lectura de la ficha completa.

| Flag dominante | Decision tipica | Excepciones |
|---|---|---|
| `STRUCTURAL_MISMATCH` + `HIGH_IMPACT_*` | `EXCLUDE` | Si el mismatch es benigno (capitulo cercano), considerar `MAP_TO_SPECIFIC_ORPHA` |
| `STRUCTURAL_MISMATCH` sin alto impacto | `REVIEW_CLINICAL` | Si claramente codigo no-raro, `EXCLUDE` |
| `NO_ORPHA_ICD_EVIDENCE` + busqueda Orphanet entrega ORPHA vigente con CIE-10 coincidente | `MAP_TO_SPECIFIC_ORPHA` | — |
| `NO_ORPHA_ICD_EVIDENCE` + Orphanet sin entrada vigente + prevalencia rara confirmada | `KEEP` o `NARROW_DEFINITION` | Depende de especificidad del codigo |
| `NO_ORPHA_ICD_EVIDENCE` + Orphanet sin entrada vigente + prevalencia ambigua | `REVIEW_CLINICAL` | — |
| `OBSOLETO:` en nombre Orphanet del catalogo + busqueda Orphanet entrega entidad reasignada | `MAP_TO_SPECIFIC_ORPHA` | — |
| `MULTIPLE_ORPHA_MAPPING` con un ORPHA claramente principal | `MAP_TO_SPECIFIC_ORPHA` | Si los multiples mapeos son todos plausibles, `KEEP` |
| Codigo `.8` o `.9` (inespecifico) sin flags | `NARROW_DEFINITION` | Si el `.8/.9` es la categoria oficial Orphanet, `KEEP` |
| Codigo especifico (`E76.x`, `E70.x`, errores innatos) sin flags | `KEEP` | — |
| `PLAN_PRIORITY_1` (codigo en lista de prioridad 1 del plan) | la del plan | El plan ya nombro la decision esperada |
| Sin flags + `KEEP` propuesto + alto impacto | `KEEP` con confianza media | Aumentar a alta solo si trayectorias confirman uso cronico |
| `OBSOLETO:` en nombre Orphanet sin alternativa Orphanet vigente | `REVIEW_CLINICAL` | Si la entidad sigue siendo rara aunque la nomenclatura cambie, `KEEP` con comentario |

## Consistencia con la pasada inicial

La pasada automatica ya propuso una decision para cada codigo. El agente clinico no debe contradecirla por defecto; debe ratificarla cuando el algoritmo converge en la misma direccion, y solo cambiarla cuando una pieza de evidencia adicional (lectura del patron de pacientes, busqueda Orphanet) lo justifica explicitamente. Cada cambio respecto a la propuesta inicial debe quedar fundamentado en `fundamento_clinico` con la frase "Cambio respecto a propuesta inicial: <razon>".

## Codigos de prioridad 1 del plan (referencia)

Estos codigos ya tienen orientacion en `PLAN_AUDITORIA_AGENTICA.md`. Si aparecen en el lote a validar, seguir esa orientacion como base:

- `Q53.1` → `EXCLUDE` (mismatch estructural)
- `Q12.0` → revisar (mapeo inconsistente)
- `G04.9` → revisar (codigo inespecifico)
- `G93.4` → revisar (codigo inespecifico → GLUT1)
- `E84.9` → revisar (amplio vs subcodigos especificos)
- `D76.1` → revisar (mapeo y etiqueta corrupta)
