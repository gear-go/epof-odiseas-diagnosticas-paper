"""Fusiona decisiones clinicas en plantilla_validacion_clinica.csv.

Entrada: JSON con una lista de decisiones, formato por elemento:

  {
    "cie10_codigo": "Q53.1",
    "decision_final_clinica": "EXCLUDE",
    "confianza_final_clinica": "alta",
    "fundamento_clinico": "...",
    "requiere_definicion_estrecha": "no",
    "definicion_estrecha_sugerida": "",
    "accion_catalogo_final": "...",
    "comentario_para_metodos": "...",
    "revisor_clinico": "agente_clinico_claude",
    "fecha_revision": "2026-04-25"
  }

El script:
  - localiza cada fila por cie10_codigo (debe ser unico en la plantilla)
  - escribe un backup .bak.<timestamp> antes de modificar
  - rechaza sobrescribir filas firmadas por un humano (revisor_clinico distinto
    de "" y de "agente_clinico_claude") salvo --force
  - sanitiza strings (quita comas internas, salta de linea, comillas dobles
    sueltas) para no romper el CSV
  - reporta resumen en stdout
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import time
from pathlib import Path


COLUMNAS_VALIDACION = (
    "decision_final_clinica",
    "confianza_final_clinica",
    "fundamento_clinico",
    "requiere_definicion_estrecha",
    "definicion_estrecha_sugerida",
    "accion_catalogo_final",
    "comentario_para_metodos",
    "revisor_clinico",
    "fecha_revision",
)

DECISIONES_VALIDAS = {
    "KEEP", "EXCLUDE", "REVIEW_CLINICAL",
    "NARROW_DEFINITION", "MAP_TO_SPECIFIC_ORPHA",
}

CONFIANZAS_VALIDAS = {"alta", "media", "baja"}

REQUIERE_VALIDOS = {"si", "no", ""}


def sanitizar(texto: str) -> str:
    """Reemplazos defensivos para no romper el CSV."""
    if texto is None:
        return ""
    s = str(texto)
    s = s.replace("\r", " ").replace("\n", " ")
    # comas internas → punto y coma para preservar legibilidad
    s = s.replace(",", ";")
    # comillas dobles sueltas → comillas simples
    s = s.replace('"', "'")
    # colapsar espacios multiples
    while "  " in s:
        s = s.replace("  ", " ")
    return s.strip()


def validar_decision(item: dict) -> list[str]:
    errores: list[str] = []
    codigo = item.get("cie10_codigo", "")
    if not codigo:
        errores.append("falta cie10_codigo")
        return errores

    decision = item.get("decision_final_clinica", "")
    if decision not in DECISIONES_VALIDAS:
        errores.append(f"{codigo}: decision_final_clinica invalida '{decision}'")

    confianza = item.get("confianza_final_clinica", "")
    if confianza not in CONFIANZAS_VALIDAS:
        errores.append(f"{codigo}: confianza_final_clinica invalida '{confianza}'")

    requiere = (item.get("requiere_definicion_estrecha", "") or "").lower()
    if requiere not in REQUIERE_VALIDOS:
        errores.append(f"{codigo}: requiere_definicion_estrecha invalido '{requiere}'")

    if decision == "NARROW_DEFINITION" and requiere != "si":
        errores.append(f"{codigo}: NARROW_DEFINITION exige requiere_definicion_estrecha=si")
    if decision != "NARROW_DEFINITION" and requiere == "si":
        errores.append(f"{codigo}: requiere_definicion_estrecha=si solo aplica a NARROW_DEFINITION")

    if requiere == "si" and not (item.get("definicion_estrecha_sugerida") or "").strip():
        errores.append(f"{codigo}: requiere_definicion_estrecha=si exige definicion_estrecha_sugerida no vacia")

    if not (item.get("fundamento_clinico") or "").strip():
        errores.append(f"{codigo}: fundamento_clinico vacio")
    if not (item.get("accion_catalogo_final") or "").strip():
        errores.append(f"{codigo}: accion_catalogo_final vacia")
    if not (item.get("revisor_clinico") or "").strip():
        errores.append(f"{codigo}: revisor_clinico vacio")
    if not (item.get("fecha_revision") or "").strip():
        errores.append(f"{codigo}: fecha_revision vacia")

    return errores


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--plantilla", required=True, type=Path)
    parser.add_argument("--decisiones", required=True, type=Path,
                        help="JSON con lista de decisiones (puede ser objeto con clave 'items' o lista directa)")
    parser.add_argument("--backup", action="store_true",
                        help="Escribe backup .bak.<timestamp> antes de modificar")
    parser.add_argument("--force", action="store_true",
                        help="Sobrescribe filas con revisor humano previo")
    parser.add_argument("--dry-run", action="store_true",
                        help="No escribe; solo reporta que cambiaria")
    args = parser.parse_args()

    if not args.plantilla.exists():
        print(f"ERROR: no se encuentra {args.plantilla}", file=sys.stderr)
        return 1
    if not args.decisiones.exists():
        print(f"ERROR: no se encuentra {args.decisiones}", file=sys.stderr)
        return 1

    raw = json.loads(args.decisiones.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "items" in raw:
        decisiones = raw["items"]
    elif isinstance(raw, list):
        decisiones = raw
    else:
        print("ERROR: el JSON debe ser una lista o un objeto con clave 'items'", file=sys.stderr)
        return 1

    # Validacion previa
    errores: list[str] = []
    for item in decisiones:
        errores.extend(validar_decision(item))
    if errores:
        print("ERRORES de validacion:", file=sys.stderr)
        for e in errores:
            print(f"  - {e}", file=sys.stderr)
        return 2

    # Indexar decisiones por codigo
    por_codigo = {item["cie10_codigo"]: item for item in decisiones}

    # Leer CSV
    with args.plantilla.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames or []
        filas = list(reader)

    faltan_columnas = [c for c in COLUMNAS_VALIDACION if c not in fieldnames]
    if faltan_columnas:
        print(f"ERROR: faltan columnas en la plantilla: {faltan_columnas}", file=sys.stderr)
        return 1

    actualizados: list[str] = []
    rechazados_por_humano: list[str] = []
    no_encontrados: list[str] = list(por_codigo.keys())

    for fila in filas:
        codigo = fila.get("cie10_codigo", "")
        if codigo not in por_codigo:
            continue
        no_encontrados.remove(codigo)

        rev_existente = (fila.get("revisor_clinico", "") or "").strip()
        if rev_existente and rev_existente != "agente_clinico_claude" and not args.force:
            rechazados_por_humano.append(f"{codigo} (revisor={rev_existente})")
            continue

        nueva = por_codigo[codigo]
        for col in COLUMNAS_VALIDACION:
            fila[col] = sanitizar(nueva.get(col, ""))
        actualizados.append(codigo)

    # Reporte
    print(f"Plantilla: {args.plantilla}")
    print(f"Decisiones recibidas: {len(decisiones)}")
    print(f"Filas actualizadas: {len(actualizados)}")
    if rechazados_por_humano:
        print(f"Filas omitidas por revisor humano previo (use --force para sobrescribir): {len(rechazados_por_humano)}")
        for r in rechazados_por_humano:
            print(f"  - {r}")
    if no_encontrados:
        print(f"Codigos no encontrados en la plantilla: {len(no_encontrados)}")
        for c in no_encontrados:
            print(f"  - {c}")

    if args.dry_run:
        print("(dry-run: no se escribe el CSV)")
        return 0

    if args.backup and actualizados:
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup_path = args.plantilla.with_suffix(args.plantilla.suffix + f".bak.{ts}")
        shutil.copy2(args.plantilla, backup_path)
        print(f"Backup escrito: {backup_path}")

    if actualizados:
        with args.plantilla.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(filas)
        print(f"OK: {len(actualizados)} filas escritas en {args.plantilla}")
    else:
        print("Sin cambios para escribir.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
