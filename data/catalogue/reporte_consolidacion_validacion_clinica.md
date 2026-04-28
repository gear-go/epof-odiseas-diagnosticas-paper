# Consolidacion de validacion clinica

La plantilla clinica validada fue integrada a `decisiones_por_codigo_validado.csv`.

## Cobertura

- Codigos en decisiones totales: 642
- Codigos validados clinicamente: 357
- Codigos con cambio respecto a propuesta inicial: 201
- Codigos que permanecen en `REVIEW_CLINICAL`: 44

## Decisiones finales

- `EXCLUDE`: 46
- `KEEP`: 341
- `MAP_TO_SPECIFIC_ORPHA`: 93
- `NARROW_DEFINITION`: 118
- `REVIEW_CLINICAL`: 44

## Confianza en codigos validados

- `alta`: 96
- `baja`: 44
- `media`: 217

## Trazabilidad

- La propuesta automatica inicial queda preservada en columnas `*_propuesta_inicial`.
- La decision validada queda en `decision`, `motivo_decision`, `confianza`, `revisor` y `fecha_decision`.
- El detalle de cambios queda en `matriz_cambios_validacion_clinica.csv`.
