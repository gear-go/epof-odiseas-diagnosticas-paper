from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"
WORKPACKS_DIR = AUDIT_DIR / "workpacks"
EVIDENCE_DIR = AUDIT_DIR / "evidencia"
REVIEW_DIR = EVIDENCE_DIR / "revision_clinica"
CARDS_DIR = REVIEW_DIR / "fichas_por_codigo"

DEFAULT_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo.csv"
DEFAULT_PRIORITY = WORKPACKS_DIR / "01_priorizacion_codigos.csv"
DEFAULT_NATIONAL_ODYSSEY = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_HOSPITAL_FIRST_LATE = (
    ROOT / "outputs" / "hospital_113130_epof" / "hospital_113130_primera_epof_tardia.csv"
)
DEFAULT_HOSPITAL_NOTEBOOK = (
    ROOT
    / "outputs"
    / "hospital_113130_epof"
    / "hospital_113130_odisea_tipo_notebook_fechas_corregidas.csv"
)
DEFAULT_TOP_N_CONSOLIDATED = 80
DEFAULT_EXAMPLES_PER_CODE = 5
DEFAULT_DATE = "2026-04-25"


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in {"nan", "none", "null", "na", "n/a", "<na>"} else text


def clean_code(value: object) -> str:
    return clean_text(value).upper()


def boolish(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return clean_text(value).lower() in {"true", "1", "yes", "si", "sí"}


def to_number(value: object) -> float:
    return float(pd.to_numeric(pd.Series([value]), errors="coerce").fillna(0).iloc[0])


def fmt_int(value: object) -> str:
    return f"{int(round(to_number(value))):,}"


def fmt_float(value: object, digits: int = 1) -> str:
    number = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(number):
        return ""
    return f"{float(number):.{digits}f}"


def safe_filename(code: str, rank: int) -> str:
    safe = re.sub(r"[^A-Z0-9]+", "_", code.upper()).strip("_")
    return f"{rank:03d}_{safe}.md"


def ensure_dirs() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    CARDS_DIR.mkdir(parents=True, exist_ok=True)


def load_review_rows(decisions_path: Path, priority_path: Path, include_keep: bool) -> pd.DataFrame:
    decisions = pd.read_csv(decisions_path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    decisions["rank_priorizacion"] = pd.to_numeric(decisions["rank_priorizacion"], errors="coerce")

    priority = pd.read_csv(priority_path, dtype=str)
    priority["cie10_codigo"] = priority["cie10_codigo"].map(clean_code)

    extra_cols = [
        "cie10_codigo",
        "tiempo_mediana_diagnostico_dias_nacional",
        "tiempo_promedio_diagnostico_dias_nacional",
        "eventos_previos_promedio_nacional",
        "casos_3mas_eventos_nacional",
        "casos_mas_1ano_nacional",
        "indice_odisea_nacional",
        "similitud_max",
        "similitud_min",
        "orpha_urls_top",
        "observaciones_colombia_top",
        "n_cie10_orphanet_presentes",
    ]
    rows = decisions.merge(
        priority[[col for col in extra_cols if col in priority.columns]],
        on="cie10_codigo",
        how="left",
    )

    if include_keep:
        review = rows.copy()
    else:
        review = rows[rows["requiere_revision_clinica"].map(boolish)].copy()

    return review.sort_values(["rank_priorizacion", "cie10_codigo"])


def load_cases(path: Path, code_col: str = "epof_codigo") -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["cie10_codigo"])
    data = pd.read_csv(path, dtype=str)
    data["cie10_codigo"] = data[code_col].map(clean_code)
    for col in ["eventos_previos", "tiempo_hasta_diagnostico_dias", "peso_grd"]:
        if col in data.columns:
            data[col] = pd.to_numeric(data[col], errors="coerce")
    return data


def select_examples(data: pd.DataFrame, code: str, limit: int) -> pd.DataFrame:
    if data.empty or "cie10_codigo" not in data.columns:
        return pd.DataFrame()
    sub = data[data["cie10_codigo"].eq(code)].copy()
    if sub.empty:
        return sub
    sort_cols = [
        col
        for col in ["eventos_previos", "tiempo_hasta_diagnostico_dias", "peso_grd"]
        if col in sub.columns
    ]
    if sort_cols:
        sub = sub.sort_values(sort_cols, ascending=[False] * len(sort_cols))
    return sub.head(limit)


def examples_to_md(examples: pd.DataFrame, title: str) -> list[str]:
    lines = [f"## {title}", ""]
    if examples.empty:
        lines.append("Sin ejemplos disponibles en los archivos usados para esta ficha.")
        lines.append("")
        return lines

    cols = [
        "paciente_id",
        "cod_hospital",
        "nombre_hospital",
        "eventos_previos",
        "tiempo_hasta_diagnostico_dias",
        "diagnostico_puente",
        "diagnosticos_previos",
        "peso_grd",
    ]
    available = [col for col in cols if col in examples.columns]
    lines.append("| " + " | ".join(available) + " |")
    lines.append("|" + "|".join(["---"] * len(available)) + "|")
    for _, row in examples.iterrows():
        values = []
        for col in available:
            value = clean_text(row.get(col))
            value = value.replace("\n", " ").replace("|", "/")
            if len(value) > 180:
                value = value[:177] + "..."
            values.append(value)
        lines.append("| " + " | ".join(values) + " |")
    lines.append("")
    return lines


def validation_block() -> list[str]:
    return [
        "## Validacion clinica",
        "",
        "- Decision final: `KEEP` / `EXCLUDE` / `REVIEW_CLINICAL` / `NARROW_DEFINITION` / `MAP_TO_SPECIFIC_ORPHA`",
        "- Confianza clinica: alta / media / baja",
        "- Fundamento clinico:",
        "- Regla de definicion estrecha, si aplica:",
        "- Comentario para metodos del paper:",
        "- Revisora/revisor:",
        "- Fecha:",
        "",
    ]


def row_to_card(
    row: pd.Series,
    national_cases: pd.DataFrame,
    hospital_first: pd.DataFrame,
    hospital_notebook: pd.DataFrame,
    examples_per_code: int,
) -> str:
    code = clean_text(row["cie10_codigo"])
    lines = [
        f"# Ficha de revision clinica: {code}",
        "",
        "## Decision inicial",
        "",
        f"- Rank priorizacion: {int(to_number(row.get('rank_priorizacion', 0)))}",
        f"- Decision propuesta: `{clean_text(row.get('decision'))}`",
        f"- Estatus: `{clean_text(row.get('estatus_decision'))}`",
        f"- Confianza propuesta: {clean_text(row.get('confianza'))}",
        f"- Reviewer flag: `{clean_text(row.get('reviewer_flag'))}`",
        f"- Flags automaticas: {clean_text(row.get('flags_automaticas'))}",
        "",
        "## Motivo de la propuesta",
        "",
        clean_text(row.get("motivo_decision")) or "Sin motivo registrado.",
        "",
        "## Mapeo catalogo",
        "",
        f"- Nombre Colombia/catalogo: {clean_text(row.get('nombres_colombia_top'))}",
        f"- Nombre Orphanet original: {clean_text(row.get('nombre_orphanet_original'))}",
        f"- ORPHA original: {clean_text(row.get('orpha_number_original'))}",
        f"- CIE10 Orphanet original: {clean_text(row.get('cie10_orphanet_original'))}",
        f"- Tipo match original: {clean_text(row.get('tipo_match_original'))}",
        f"- N mapeos catalogo: {fmt_int(row.get('n_mapeos_catalogo'))}",
        f"- N ORPHA unicos: {fmt_int(row.get('n_orpha_unicos'))}",
        f"- N match CIE10 exacto: {fmt_int(row.get('n_match_cie10_exacto'))}",
        f"- Similitud max/min: {fmt_float(row.get('similitud_max'), 2)} / {fmt_float(row.get('similitud_min'), 2)}",
        f"- URLs Orphanet: {clean_text(row.get('orpha_urls_top'))}",
        f"- Observaciones catalogo: {clean_text(row.get('observaciones_colombia_top'))}",
        "",
        "## Impacto cuantitativo",
        "",
        "| Ambito | Eventos EPOF principal | Pacientes EPOF principal | Casos odisea / primera tardia | Mediana dias |",
        "|---|---:|---:|---:|---:|",
        (
            f"| Nacional | {fmt_int(row.get('eventos_epof_principal_nacional'))} | "
            f"{fmt_int(row.get('pacientes_epof_principal_nacional'))} | "
            f"{fmt_int(row.get('casos_odisea_nacional'))} | "
            f"{fmt_float(row.get('tiempo_mediana_diagnostico_dias_nacional'), 1)} |"
        ),
        (
            f"| Hospital 113130 | {fmt_int(row.get('eventos_epof_principal_h113130'))} | "
            f"{fmt_int(row.get('pacientes_epof_principal_h113130'))} | "
            f"{fmt_int(row.get('casos_primera_epof_tardia_h113130'))} |  |"
        ),
        "",
        "## Comentarios iniciales",
        "",
        f"- Comentario clinico propuesto: {clean_text(row.get('comentario_clinico'))}",
        f"- Comentario metodologico propuesto: {clean_text(row.get('comentario_metodologico'))}",
        "",
    ]

    lines.extend(
        examples_to_md(
            select_examples(hospital_first, code, examples_per_code),
            "Ejemplos Hospital 113130: primera EPOF tardia",
        )
    )
    lines.extend(
        examples_to_md(
            select_examples(hospital_notebook, code, examples_per_code),
            "Ejemplos Hospital 113130: odisea tipo notebook",
        )
    )
    lines.extend(
        examples_to_md(
            select_examples(national_cases, code, examples_per_code),
            "Ejemplos nacionales de odisea",
        )
    )
    lines.extend(validation_block())
    return "\n".join(lines).rstrip() + "\n"


def build_validation_template(review: pd.DataFrame, output_path: Path) -> None:
    cols = [
        "rank_priorizacion",
        "cie10_codigo",
        "decision",
        "confianza",
        "reviewer_flag",
        "flags_automaticas",
        "eventos_epof_principal_nacional",
        "casos_odisea_nacional",
        "eventos_epof_principal_h113130",
        "casos_primera_epof_tardia_h113130",
        "nombre_orphanet_original",
        "cie10_orphanet_original",
        "motivo_decision",
    ]
    template = review[[col for col in cols if col in review.columns]].copy()
    template = template.rename(
        columns={
            "decision": "decision_propuesta",
            "confianza": "confianza_propuesta",
            "motivo_decision": "motivo_propuesta",
        }
    )
    template.insert(3, "decision_final_clinica", "")
    template.insert(4, "confianza_final_clinica", "")
    template["fundamento_clinico"] = ""
    template["requiere_definicion_estrecha"] = ""
    template["definicion_estrecha_sugerida"] = ""
    template["accion_catalogo_final"] = ""
    template["comentario_para_metodos"] = ""
    template["revisor_clinico"] = ""
    template["fecha_revision"] = ""
    template.to_csv(output_path, index=False, encoding="utf-8")


def build_index(review: pd.DataFrame, generated_files: dict[str, str], output_path: Path) -> None:
    counts = review["decision"].value_counts().sort_index()
    lines = [
        "# Indice de revision clinica por codigo",
        "",
        "Este paquete convierte la pasada inicial automatica en material revisable por clinicos humanos.",
        "Las decisiones propuestas no son finales; deben ser validadas por especialista.",
        "",
        "## Resumen",
        "",
        f"- Codigos incluidos en revision: {len(review):,}",
    ]
    for decision, count in counts.items():
        lines.append(f"- `{decision}`: {int(count):,}")
    lines.extend(
        [
            "",
            "## Archivos",
            "",
            "- `plantilla_validacion_clinica.csv`: matriz editable para decisiones finales.",
            "- `fichas_revision_clinica_top.md`: fichas consolidadas de la primera ola priorizada.",
            "- `fichas_por_codigo/`: una ficha Markdown por codigo.",
            "",
            "## Codigos priorizados",
            "",
            "| rank | codigo | propuesta | confianza | eventos nacional | odiseas nacional | eventos H113130 | ficha |",
            "|---:|---|---|---|---:|---:|---:|---|",
        ]
    )
    for _, row in review.iterrows():
        code = clean_text(row["cie10_codigo"])
        rel = generated_files.get(code, "")
        lines.append(
            "| {rank} | `{code}` | `{decision}` | {confidence} | {nat_events} | {nat_odyssey} | {h_events} | {file} |".format(
                rank=int(to_number(row.get("rank_priorizacion"))),
                code=code,
                decision=clean_text(row.get("decision")),
                confidence=clean_text(row.get("confianza")),
                nat_events=fmt_int(row.get("eventos_epof_principal_nacional")),
                nat_odyssey=fmt_int(row.get("casos_odisea_nacional")),
                h_events=fmt_int(row.get("eventos_epof_principal_h113130")),
                file=rel,
            )
        )
    output_path.write_text("\n".join(lines), encoding="utf-8")


def build_status_doc(review: pd.DataFrame, output_path: Path) -> None:
    lines = [
        "# Estado de la pasada inicial y transicion a auditoria clinica",
        "",
        "## Donde estamos",
        "",
        "La infraestructura automatica ya completo la pasada inicial: priorizacion, decisiones propuestas, catalogo conservador e impacto pre/post.",
        "Este paquete inicia la etapa de auditoria clinica humana.",
        "",
        "## Completado",
        "",
        "- Insumos congelados en `inputs/`.",
        "- Frecuencia nacional y hospitalaria por codigo.",
        "- Flags automaticas de mapeo.",
        "- Priorizacion de codigos.",
        "- Decisiones iniciales con estatus `PROPUESTA_INICIAL`.",
        "- Catalogo auditado conservador y escenario de sensibilidad.",
        "- Impacto pre/post nacional y Hospital 113130.",
        "- Fichas de revision clinica por codigo.",
        "",
        "## Pendiente",
        "",
        "- Revision clinica humana de los codigos incluidos en `plantilla_validacion_clinica.csv`.",
        "- Consolidacion de decisiones finales en `decisiones_por_codigo.csv` o una version final equivalente.",
        "- Regeneracion del catalogo auditado definitivo.",
        "- Recalculo final de metricas y figura principal.",
        "- Redaccion de nota metodologica para paper/preprint.",
        "",
        "## Volumen de revision humana",
        "",
        f"- Codigos a revisar: {len(review):,}",
        "",
    ]
    for decision, count in review["decision"].value_counts().sort_index().items():
        lines.append(f"- `{decision}`: {int(count):,}")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def build(args: argparse.Namespace) -> None:
    ensure_dirs()
    review = load_review_rows(Path(args.decisions), Path(args.priority), args.include_keep)
    if args.top_n and args.top_n > 0:
        review_for_cards = review.head(args.top_n).copy()
    else:
        review_for_cards = review.copy()

    national_cases = load_cases(Path(args.national_odyssey))
    hospital_first = load_cases(Path(args.hospital_first_late))
    hospital_notebook = load_cases(Path(args.hospital_notebook))

    generated_files: dict[str, str] = {}
    consolidated_parts = [
        "# Fichas de revision clinica: primera ola priorizada",
        "",
        f"Fecha paquete: {args.package_date}",
        "",
        "Estas fichas estan destinadas a validacion humana. No reemplazan juicio clinico.",
        "",
    ]

    for _, row in review_for_cards.iterrows():
        rank = int(to_number(row.get("rank_priorizacion")))
        code = clean_text(row["cie10_codigo"])
        card = row_to_card(
            row,
            national_cases=national_cases,
            hospital_first=hospital_first,
            hospital_notebook=hospital_notebook,
            examples_per_code=args.examples_per_code,
        )
        filename = safe_filename(code, rank)
        path = CARDS_DIR / filename
        path.write_text(card, encoding="utf-8")
        generated_files[code] = f"fichas_por_codigo/{filename}"
        consolidated_parts.append(card)
        consolidated_parts.append("\n---\n")

    (REVIEW_DIR / "fichas_revision_clinica_top.md").write_text(
        "\n".join(consolidated_parts).rstrip() + "\n", encoding="utf-8"
    )
    build_validation_template(review, REVIEW_DIR / "plantilla_validacion_clinica.csv")
    build_index(review, generated_files, REVIEW_DIR / "indice_revision_clinica.md")
    build_status_doc(review, REVIEW_DIR / "estado_pasada_inicial.md")

    print(f"Paquete de revision clinica escrito en {REVIEW_DIR}")
    print(f"Codigos en plantilla: {len(review):,}")
    print(f"Fichas Markdown generadas: {len(review_for_cards):,}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera fichas y plantilla para auditoria clinica humana por codigo."
    )
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--priority", default=str(DEFAULT_PRIORITY))
    parser.add_argument("--national-odyssey", default=str(DEFAULT_NATIONAL_ODYSSEY))
    parser.add_argument("--hospital-first-late", default=str(DEFAULT_HOSPITAL_FIRST_LATE))
    parser.add_argument("--hospital-notebook", default=str(DEFAULT_HOSPITAL_NOTEBOOK))
    parser.add_argument(
        "--include-keep",
        action="store_true",
        help="Incluye tambien KEEP de baja prioridad en la plantilla.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=DEFAULT_TOP_N_CONSOLIDATED,
        help="Numero de fichas Markdown a generar. Use 0 para todas.",
    )
    parser.add_argument("--examples-per-code", type=int, default=DEFAULT_EXAMPLES_PER_CODE)
    parser.add_argument("--package-date", default=DEFAULT_DATE)
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())
