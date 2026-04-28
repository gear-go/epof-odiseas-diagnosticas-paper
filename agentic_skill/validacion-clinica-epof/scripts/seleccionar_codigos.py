"""Selecciona un subconjunto de codigos de la plantilla de validacion clinica.

Filtros combinables:
  --rank-min N            : codigos con rank_priorizacion >= N
  --rank-max N            : codigos con rank_priorizacion <= N
  --decision-propuesta X  : codigos con decision_propuesta == X (repetible)
  --flag X                : codigos cuyo flags_automaticas contiene X (repetible, OR)
  --codigos C1,C2,...     : codigos explicitos por cie10_codigo
  --solo-pendientes       : excluye filas que ya tienen revisor_clinico no vacio

Salida: JSON list, una entrada por codigo, con metadata + path de la ficha.
Cada entrada incluye los campos que el agente clinico necesita para razonar
sin abrir el CSV directamente.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Iterable


CAMPOS_CONTEXTO = (
    "rank_priorizacion",
    "cie10_codigo",
    "decision_propuesta",
    "confianza_propuesta",
    "reviewer_flag",
    "flags_automaticas",
    "eventos_epof_principal_nacional",
    "casos_odisea_nacional",
    "eventos_epof_principal_h113130",
    "casos_primera_epof_tardia_h113130",
    "nombre_orphanet_original",
    "cie10_orphanet_original",
    "motivo_propuesta",
)


def codigo_a_slug(codigo: str) -> str:
    """Convierte 'Q53.1' -> 'Q53_1' para componer el nombre de archivo de la ficha."""
    return codigo.replace(".", "_")


def buscar_ficha(carpeta_fichas: Path, rank: str, codigo: str) -> str:
    """Devuelve el path relativo de la ficha si existe; '' si no."""
    if not rank:
        return ""
    try:
        rank_int = int(rank)
    except ValueError:
        return ""
    nombre = f"{rank_int:03d}_{codigo_a_slug(codigo)}.md"
    candidato = carpeta_fichas / nombre
    if candidato.exists():
        return str(candidato)
    return ""


def filtrar(
    filas: Iterable[dict],
    rank_min: int | None,
    rank_max: int | None,
    decisiones: list[str],
    flags: list[str],
    codigos: list[str],
    solo_pendientes: bool,
) -> list[dict]:
    seleccionadas: list[dict] = []
    for fila in filas:
        try:
            rank = int(fila.get("rank_priorizacion", "") or "0")
        except ValueError:
            rank = 0

        if rank_min is not None and rank < rank_min:
            continue
        if rank_max is not None and rank > rank_max:
            continue
        if decisiones and fila.get("decision_propuesta", "") not in decisiones:
            continue
        if flags:
            flags_fila = fila.get("flags_automaticas", "") or ""
            if not any(f in flags_fila for f in flags):
                continue
        if codigos and fila.get("cie10_codigo", "") not in codigos:
            continue
        if solo_pendientes and (fila.get("revisor_clinico", "") or "").strip():
            continue
        seleccionadas.append(fila)
    return seleccionadas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--plantilla", required=True, type=Path,
                        help="Path al CSV plantilla_validacion_clinica.csv")
    parser.add_argument("--carpeta-fichas", type=Path, default=None,
                        help="Carpeta con fichas_por_codigo/. Default: <dir plantilla>/fichas_por_codigo")
    parser.add_argument("--rank-min", type=int, default=None)
    parser.add_argument("--rank-max", type=int, default=None)
    parser.add_argument("--decision-propuesta", action="append", default=[],
                        help="Filtra por decision_propuesta (repetible)")
    parser.add_argument("--flag", action="append", default=[],
                        help="Filtra por flag automatica contenida en flags_automaticas (repetible, OR)")
    parser.add_argument("--codigos", default="",
                        help="Lista separada por coma de cie10_codigo a incluir")
    parser.add_argument("--solo-pendientes", action="store_true",
                        help="Excluye filas con revisor_clinico ya registrado")
    parser.add_argument("--output", type=Path, default=None,
                        help="Path de salida JSON. Si se omite, se imprime a stdout.")
    args = parser.parse_args()

    if not args.plantilla.exists():
        print(f"ERROR: no se encuentra {args.plantilla}", file=sys.stderr)
        return 1

    carpeta_fichas = args.carpeta_fichas or (args.plantilla.parent / "fichas_por_codigo")

    codigos_lista = [c.strip() for c in args.codigos.split(",") if c.strip()] if args.codigos else []

    with args.plantilla.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        filas = list(reader)

    seleccionadas = filtrar(
        filas,
        rank_min=args.rank_min,
        rank_max=args.rank_max,
        decisiones=args.decision_propuesta,
        flags=args.flag,
        codigos=codigos_lista,
        solo_pendientes=args.solo_pendientes,
    )

    salida = []
    for fila in seleccionadas:
        entry = {campo: fila.get(campo, "") for campo in CAMPOS_CONTEXTO}
        entry["ficha_path"] = buscar_ficha(carpeta_fichas, entry.get("rank_priorizacion", ""), entry["cie10_codigo"])
        salida.append(entry)

    payload = {
        "n_seleccionados": len(salida),
        "filtros": {
            "rank_min": args.rank_min,
            "rank_max": args.rank_max,
            "decision_propuesta": args.decision_propuesta,
            "flag": args.flag,
            "codigos": codigos_lista,
            "solo_pendientes": args.solo_pendientes,
        },
        "items": salida,
    }

    salida_json = json.dumps(payload, ensure_ascii=False, indent=2)

    if args.output:
        args.output.write_text(salida_json, encoding="utf-8")
        print(f"OK: {len(salida)} codigos escritos en {args.output}")
    else:
        print(salida_json)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
