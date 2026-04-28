# Formato exacto de salida — columnas clinicas de la plantilla

La plantilla `evidencia/revision_clinica/plantilla_validacion_clinica.csv` tiene columnas precargadas por la pasada inicial y columnas vacias que este skill llena. Aqui se detalla el formato y las convenciones de cada columna que el skill escribe.

## Columnas que llena el skill

| Columna | Tipo | Vocabulario / formato |
|---|---|---|
| `decision_final_clinica` | enum | `KEEP`, `EXCLUDE`, `REVIEW_CLINICAL`, `NARROW_DEFINITION`, `MAP_TO_SPECIFIC_ORPHA` |
| `confianza_final_clinica` | enum | `alta`, `media`, `baja` |
| `fundamento_clinico` | texto libre | 2-4 oraciones, en espanol, sin saltos de linea ni comas internas que rompan CSV |
| `requiere_definicion_estrecha` | enum | `si`, `no` |
| `definicion_estrecha_sugerida` | texto libre o vacio | regla ejecutable; vacio si `requiere_definicion_estrecha = "no"` |
| `accion_catalogo_final` | texto libre | accion concreta sobre el catalogo, una oracion |
| `comentario_para_metodos` | texto libre | 1 oracion neutra, citable en paper |
| `revisor_clinico` | string | siempre `agente_clinico_claude` |
| `fecha_revision` | fecha | `YYYY-MM-DD` ISO; usar la fecha del dia de ejecucion |

## Columnas que el skill NO debe modificar

Estas vienen de la pasada automatica y no deben tocarse:

`rank_priorizacion`, `cie10_codigo`, `decision_propuesta`, `confianza_propuesta`, `reviewer_flag`, `flags_automaticas`, `eventos_epof_principal_nacional`, `casos_odisea_nacional`, `eventos_epof_principal_h113130`, `casos_primera_epof_tardia_h113130`, `nombre_orphanet_original`, `cie10_orphanet_original`, `motivo_propuesta`.

## Convenciones de escritura

### `fundamento_clinico`

Estructura recomendada (no rigida pero util):

1. Que es el codigo CIE-10 en la practica (1 frase).
2. Coherencia/incoherencia con la entidad Orphanet mapeada (1 frase).
3. Senal clave que define la decision (patron de pacientes, flag estructural, prevalencia) (1 frase).
4. Si se cambio respecto a la propuesta inicial, explicitar el cambio (1 frase opcional).

Ejemplo `EXCLUDE`:

> Q53.1 corresponde a testiculo no descendido unilateral, una malformacion comun pediatrica de uso quirurgico frecuente. El catalogo lo cruza con anemia megaloblastica sensible a tiamina (D53.1 en Orphanet), un mismatch estructural completo. El alto volumen nacional (5703 eventos) y hospitalario (425 en H113130) refleja uso codificacional ginecourologico, no la entidad rara mapeada.

Ejemplo `NARROW_DEFINITION`:

> G47.3 (apnea del sueno) es un codigo amplio que cubre tanto apnea obstructiva comun en adultos y ninos como hipoventilacion central congenita (Sindrome de Ondine). El mapeo CIE10-Orphanet coincide pero solo el subconjunto Ondine corresponde a EPOF. El patron de pacientes muestra trayectorias mixtas con predominio de apnea pediatrica no rara.

Ejemplo `KEEP`:

> D69.3 (purpura trombocitopenica idiopatica) tiene mapeo coherente a Sindrome de Evans (ORPHA 1959). Los pacientes ejemplo muestran multiples egresos por D69.3 y co-ocurrencia con codigos hematologicos (D69.0, D61.x), patron consistente con uso clinico real como entidad cronica rara. La prevalencia de Evans cumple criterio EPOF.

Ejemplo `MAP_TO_SPECIFIC_ORPHA` con mapeo Orphanet obsoleto (caso Q44.2):

> Q44.2 (atresia de conductos biliares) esta mapeado en el catalogo a Sindrome de Martinez-Frias (ORPHA 137862) sin CIE-10 Orphanet (NO_ORPHA_ICD_EVIDENCE). La verificacion en orpha.net muestra que Martinez-Frias fue retirada y transferida a otra entidad; ademas Q44.2 tiene dos entradas vigentes: Atresia biliar aislada (ORPHA 30391) y BASM (ORPHA 244283), ambas con CIE-10 Q44.2 explicito. El patron de pacientes (multiples egresos por Q44.2 con co-ocurrencia de codigos hepatobiliares K71.0 / K83.1 / Q44.1) confirma uso clinico real como entidad cronica. Cambio respecto a propuesta inicial: el agente clinico cambia de REVIEW_CLINICAL a MAP_TO_SPECIFIC_ORPHA tras confirmar la entrada vigente en Orphanet.

Ejemplo `REVIEW_CLINICAL` (cuando Orphanet no resuelve):

> J98.4 (otros trastornos pulmonares) tiene mapeo Orphanet incoherente y la busqueda en orpha.net no entrega una entrada rara univoca con CIE-10 J98.4 vigente. El patron de pacientes mezcla casos cronicos con eventos puente sin senal dominante. Se requiere revision por neumologo pediatrico para decidir si J98.4 debe mantenerse como puente o excluirse.

### `definicion_estrecha_sugerida`

Reglas ejecutables. Buenos:

- "Mantener solo si co-ocurre con G47.32 o G47.33 en el mismo egreso o en historia previa del paciente"
- "Mantener solo si edad al primer egreso < 18 anos"
- "Mantener solo si paciente tiene >= 2 egresos con el mismo codigo en ventana de 5 anos"

Malos (vagos, no ejecutables):

- "Considerar contexto clinico"
- "Validar caso a caso"
- "Solo si es sindromico"

### `accion_catalogo_final`

Acciones tipicas, en orden de severidad:

- `"Mantener en catalogo principal sin cambios"` (KEEP)
- `"Mantener en catalogo principal con observacion: <breve>"` (KEEP con caveat)
- `"Mantener mapeo solo a ORPHA <numero> (<nombre>); descartar otros mapeos"` (MAP_TO_SPECIFIC_ORPHA, multiples mapeos)
- `"Descartar mapeo a ORPHA <obsoleto> (transferido en Orphanet); cambiar a ORPHA <vigente> (<nombre>) con CIE-10 <codigo>"` (MAP_TO_SPECIFIC_ORPHA, mapeo obsoleto)
- `"Descartar mapeo a ORPHA <obsoleto>; cambiar a ORPHA <vigente1> (<nombre1>) y ORPHA <vigente2> (<nombre2>) ambos con CIE-10 <codigo>"` (MAP_TO_SPECIFIC_ORPHA, multiples vigentes)
- `"Mantener solo bajo regla estrecha; ver definicion_estrecha_sugerida"` (NARROW_DEFINITION)
- `"Excluir del analisis principal; mantener en escenario de sensibilidad"` (REVIEW_CLINICAL)
- `"Excluir del catalogo principal y del catalogo de sensibilidad"` (EXCLUDE)

### `comentario_para_metodos`

Una oracion en espanol neutro, sin jerga interna:

Bueno: "Codigo excluido del analisis EPOF principal por discordancia entre etiqueta diagnostica y uso codificacional observado."
Bueno: "Codigo retenido bajo definicion estrecha que requiere co-ocurrencia con codigo respiratorio congenito."

Malo: "Excluido por flag STRUCTURAL_MISMATCH y workpack 03."
Malo: "Sale del catalogo porque la trayectoria del paciente 97033241 no calza."

## Caracteres prohibidos

El CSV usa coma como separador. Los campos de texto libre del skill NO deben contener:

- Comas literales (usar punto y coma `;` si es necesario separar items).
- Saltos de linea (usar oraciones en una sola linea).
- Comillas dobles sin escapar (preferir comillas simples si hay que citar).

El script `escribir_validacion.py` aplica un saneamiento adicional pero el skill debe producir texto ya conforme.

## Ejemplo completo de fila validada (formato JSON intermedio)

```json
{
  "cie10_codigo": "G47.3",
  "decision_final_clinica": "NARROW_DEFINITION",
  "confianza_final_clinica": "media",
  "fundamento_clinico": "G47.3 (apnea del sueno) es un codigo amplio que cubre tanto apnea obstructiva comun como hipoventilacion central congenita (Sindrome de Ondine). El mapeo CIE10-Orphanet coincide pero solo el subconjunto Ondine corresponde a EPOF. El patron de pacientes muestra trayectorias mixtas con predominio de apnea pediatrica no rara.",
  "requiere_definicion_estrecha": "si",
  "definicion_estrecha_sugerida": "Mantener solo si co-ocurre con G47.32 o G47.33 en el mismo egreso o en historia previa del paciente; alternativamente si paciente tiene codigo respiratorio congenito (P28.x) en historia.",
  "accion_catalogo_final": "Mantener solo bajo regla estrecha; ver definicion_estrecha_sugerida.",
  "comentario_para_metodos": "Codigo retenido bajo definicion estrecha; sin la regla genera alta proporcion de falsos positivos por apnea no rara.",
  "revisor_clinico": "agente_clinico_claude",
  "fecha_revision": "2026-04-25"
}
```
