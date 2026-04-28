# Auditoria del catalogo EPOF-Orphanet

Esta carpeta separa la auditoria del catalogo EPOF-Orphanet del analisis hospitalario y del notebook principal.

Documento central:

- `PLAN_AUDITORIA_AGENTICA.md`: propuesta de arquitectura agentica, roles, fases, criterios de decision y entregables.

Script inicial:

- `scripts/construir_workpacks.py`: construye la primera priorizacion de codigos a auditar desde el catalogo, el Hospital Exequiel Gonzalez Cortes y las metricas nacionales.
- `scripts/proponer_decisiones_iniciales.py`: toma `workpacks/01_priorizacion_codigos.csv` y genera una matriz inicial de decisiones auditables.
- `scripts/aplicar_catalogo_auditado.py`: crea catalogos auditados y recalcula impacto pre/post nacional y para el Hospital 113130.
- `scripts/generar_paquetes_revision_clinica.py`: genera fichas y plantilla para revision clinica humana por codigo.
- `scripts/consolidar_validacion_clinica.py`: integra la plantilla clinica validada en decisiones finales trazables.
- `scripts/regenerar_figura_principal_auditada.py`: regenera la figura principal usando decisiones clinicas validadas.
- `scripts/calcular_asociaciones_bridge_codes.py`: cierra la tabla completa de asociaciones EPOF-bridge con OR, IC95%, Fisher exact y q-valores BH para pares con soporte >=10 pacientes.

Uso:

```powershell
python auditoria_catalogo_epof\scripts\construir_workpacks.py
```

Para reutilizar el conteo nacional ya generado:

```powershell
python auditoria_catalogo_epof\scripts\construir_workpacks.py --reuse-cache
```

Luego generar decisiones iniciales:

```powershell
python auditoria_catalogo_epof\scripts\proponer_decisiones_iniciales.py
```

Finalmente aplicar el catalogo auditado conservador y recalcular impacto:

```powershell
python auditoria_catalogo_epof\scripts\aplicar_catalogo_auditado.py
```

Generar el paquete para revision clinica humana:

```powershell
python auditoria_catalogo_epof\scripts\generar_paquetes_revision_clinica.py
```

Por defecto genera fichas Markdown para los primeros 80 codigos priorizados y deja los 357 codigos que requieren revision en la plantilla CSV. Para generar fichas para todos:

```powershell
python auditoria_catalogo_epof\scripts\generar_paquetes_revision_clinica.py --top-n 0
```

Cuando la plantilla clinica este completa, consolidar decisiones finales:

```powershell
python auditoria_catalogo_epof\scripts\consolidar_validacion_clinica.py --update-canonical
```

Luego recalcular catalogo e impacto con decisiones validadas:

```powershell
python auditoria_catalogo_epof\scripts\aplicar_catalogo_auditado.py --decisions auditoria_catalogo_epof\outputs\decisiones_por_codigo_validado.csv
```

Regenerar figura principal auditada:

```powershell
python auditoria_catalogo_epof\scripts\regenerar_figura_principal_auditada.py
```

Calcular asociaciones bridge-code auditadas:

```powershell
python auditoria_catalogo_epof\scripts\calcular_asociaciones_bridge_codes.py
```

Escenarios generados:

- `original`: catalogo EPOF-Orphanet original.
- `auditado_conservador`: solo codigos con decision `KEEP` o `MAP_TO_SPECIFIC_ORPHA`.
- `sensibilidad_sin_exclude`: excluye solo codigos `EXCLUDE`.

Salidas principales de decisiones:

- `outputs/decisiones_por_codigo.csv`
- `outputs/codigos_excluidos.csv`
- `outputs/codigos_revision_clinica.csv`
- `outputs/codigos_keep_inicial.csv`
- `outputs/reporte_primera_ola_auditoria.md`
- `outputs/catalogo_epof_auditado.csv`
- `outputs/catalogo_epof_sensibilidad.csv`
- `outputs/codigos_fuera_analisis_principal.csv`
- `outputs/impacto_metricas_nacional.csv`
- `outputs/impacto_metricas_hospital_113130.csv`
- `outputs/reporte_impacto_pre_post.md`
- `outputs/decisiones_por_codigo_validado.csv`
- `outputs/matriz_cambios_validacion_clinica.csv`
- `outputs/resumen_decisiones_finales.csv`
- `outputs/reporte_consolidacion_validacion_clinica.md`
- `outputs/bridge_code_associations/bridge_code_associations_auditadas_soporte10.csv`
- `outputs/bridge_code_associations/bridge_code_associations_auditadas_paciente_q005.csv`
- `outputs/bridge_code_associations/bridge_code_associations_auditadas_no_same_q005.csv`
- `outputs/bridge_code_associations/bridge_code_associations_auditadas_evento_soporte10.csv`
- `outputs/bridge_code_associations/bridge_code_associations_resumen.md`
- `evidencia/revision_clinica/plantilla_validacion_clinica.csv`
- `evidencia/revision_clinica/indice_revision_clinica.md`
- `evidencia/revision_clinica/fichas_revision_clinica_top.md`
- `evidencia/revision_clinica/fichas_por_codigo/`
- `../../figura_principal_preprint_auditada.png`
- `../../figura_principal_preprint_auditada.pdf`

Subcarpetas:

- `inputs/`: snapshots de insumos usados para auditar.
- `workpacks/`: tablas intermedias asignables a agentes o revisores.
- `outputs/`: catalogo auditado, decisiones finales e impacto pre/post.
- `scripts/`: codigo reproducible para construir workpacks y recalcular metricas.
- `evidencia/`: notas clinicas, trazabilidad y casos trazadores.

La regla metodologica principal es no modificar el catalogo original. Toda correccion debe producir una version auditada y una tabla de decisiones por codigo.
