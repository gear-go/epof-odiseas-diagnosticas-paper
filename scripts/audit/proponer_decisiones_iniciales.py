from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
WORKPACKS_DIR = AUDIT_DIR / "workpacks"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_PRIORITY = WORKPACKS_DIR / "01_priorizacion_codigos.csv"
DEFAULT_OUTPUT = OUTPUTS_DIR / "decisiones_por_codigo.csv"
DEFAULT_DATE = "2026-04-25"


MANUAL_RULES = {
    "Q53.1": {
        "decision": "EXCLUDE",
        "confianza": "alta",
        "motivo": (
            "Exclusion inicial por discrepancia estructural de alto impacto: "
            "el catalogo cruza Q53.1 con CIE10 Orphanet D53.1 y la etiqueta usada "
            "no corresponde al codigo operacional observado en GRD."
        ),
        "comentario_clinico": (
            "No usar Q53.1 como EPOF automatica. Debe excluirse del analisis "
            "principal salvo que exista evidencia clinica externa caso a caso."
        ),
        "comentario_metodologico": (
            "Codigo dominante en Hospital 113130 y nacional; su inclusion infla "
            "eventos EPOF y odiseas."
        ),
    },
    "Q12.0": {
        "decision": "NARROW_DEFINITION",
        "confianza": "media",
        "motivo": (
            "Codigo amplio con discrepancia estructural: el mapeo principal apunta "
            "a G12.0/G12.1, no a Q12.0. Puede contener entidades raras o sindromicas, "
            "pero no debe usarse automatico sin regla adicional."
        ),
        "comentario_clinico": (
            "Requiere definicion estrecha o revision clinica para distinguir catarata "
            "congenita aislada de una entidad rara sindromica."
        ),
        "comentario_metodologico": "Mover a escenario de sensibilidad hasta validacion.",
    },
    "G04.9": {
        "decision": "NARROW_DEFINITION",
        "confianza": "media",
        "motivo": (
            "Codigo inespecifico con discrepancia estructural frente al CIE10 Orphanet "
            "registrado. La entidad rara especifica no puede inferirse solo desde G04.9."
        ),
        "comentario_clinico": (
            "Puede representar casos raros en algunos contextos, pero necesita evidencia "
            "adicional antes de clasificar como EPOF automatica."
        ),
        "comentario_metodologico": "No usar en analisis principal sin subcriterio.",
    },
    "G93.4": {
        "decision": "NARROW_DEFINITION",
        "confianza": "media",
        "motivo": (
            "Codigo inespecifico con mapeo estructuralmente discordante. El diagnostico "
            "raro propuesto por el catalogo no queda identificado por el codigo GRD solo."
        ),
        "comentario_clinico": (
            "Requiere confirmacion diagnostica especifica; no basta con encefalopatia "
            "no especificada."
        ),
        "comentario_metodologico": "Mover a revision clinica por alto impacto nacional.",
    },
    "E84.9": {
        "decision": "MAP_TO_SPECIFIC_ORPHA",
        "confianza": "media",
        "motivo": (
            "Discrepancia tecnica porque Orphanet lista subcodigos E84.0/E84.1/E84.8, "
            "pero el codigo no especificado puede pertenecer a la misma familia clinica."
        ),
        "comentario_clinico": (
            "No excluir automaticamente; revisar si E84.9 debe mapearse a fibrosis "
            "quistica como entidad padre o quedar solo en sensibilidad."
        ),
        "comentario_metodologico": "Requiere regla de mapeo jerarquico, no exclusion simple.",
    },
    "D76.1": {
        "decision": "REVIEW_CLINICAL",
        "confianza": "media",
        "motivo": (
            "Codigo de alto interes clinico, pero el catalogo muestra etiqueta corrupta "
            "y CIE10 Orphanet discordante."
        ),
        "comentario_clinico": "Priorizar revision por especialista antes de excluir o mantener.",
        "comentario_metodologico": "No resolver automaticamente por posible rareza verdadera.",
    },
    "G40.4": {
        "decision": "NARROW_DEFINITION",
        "confianza": "media",
        "motivo": (
            "Codigo neurologico amplio con multiples mapeos Orphanet. No todos los casos "
            "del codigo operacional representan sindromes epilepticos raros."
        ),
        "comentario_clinico": "Requiere subdefinicion o evidencia diagnostica especifica.",
        "comentario_metodologico": "Mantener fuera del analisis principal hasta estrechar.",
    },
    "G47.3": {
        "decision": "NARROW_DEFINITION",
        "confianza": "media",
        "motivo": (
            "Aunque el mapeo CIE10 coincide, el codigo operacional es amplio y el "
            "Sindrome de Ondine es un subconjunto especifico."
        ),
        "comentario_clinico": "Requiere regla para separar apnea/hipoventilacion general de Ondine.",
        "comentario_metodologico": "Alto impacto en Hospital 113130; revisar antes de mantener automatico.",
    },
}


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    text = clean_text(value).lower()
    return text in {"true", "1", "yes", "si", "sí"}


def as_number(value: object) -> float:
    return float(pd.to_numeric(pd.Series([value]), errors="coerce").fillna(0).iloc[0])


def base_decision(row: pd.Series) -> dict[str, str | bool]:
    code = clean_text(row["cie10_codigo"]).upper()
    if code in MANUAL_RULES:
        rule = MANUAL_RULES[code]
        return {
            "decision": rule["decision"],
            "confianza": rule["confianza"],
            "motivo_decision": rule["motivo"],
            "comentario_clinico": rule["comentario_clinico"],
            "comentario_metodologico": rule["comentario_metodologico"],
            "reviewer_flag": "MANUAL_RULE_FROM_INITIAL_AUDIT",
        }

    structural = as_bool(row.get("flag_sin_match_cie_orphanet", False))
    no_orpha_icd = as_bool(row.get("flag_sin_evidencia_cie_orphanet", False))
    multiple = as_bool(row.get("flag_multiples_mapeos", False))
    high_hospital = as_bool(row.get("flag_alto_impacto_h113130", False))
    high_national = as_bool(row.get("flag_alto_impacto_nacional", False))
    high_impact = high_hospital or high_national

    if structural and high_impact:
        return {
            "decision": "REVIEW_CLINICAL",
            "confianza": "media",
            "motivo_decision": (
                "Discrepancia estructural entre CIE10_Colombia y CIE10_Orphanet "
                "con alto impacto epidemiologico."
            ),
            "comentario_clinico": "Revisar antes de mantener en catalogo EPOF automatico.",
            "comentario_metodologico": "Prioridad alta por potencial inflacion de metricas.",
            "reviewer_flag": "HIGH_IMPACT_STRUCTURAL_MISMATCH",
        }

    if no_orpha_icd and high_impact:
        return {
            "decision": "REVIEW_CLINICAL",
            "confianza": "media",
            "motivo_decision": (
                "No hay evidencia CIE10 Orphanet en el catalogo y el codigo tiene alto impacto."
            ),
            "comentario_clinico": "Requiere validacion clinica o documental.",
            "comentario_metodologico": "No resolver automaticamente como KEEP.",
            "reviewer_flag": "HIGH_IMPACT_NO_ORPHA_ICD",
        }

    if multiple and high_impact:
        return {
            "decision": "NARROW_DEFINITION",
            "confianza": "media",
            "motivo_decision": (
                "Multiples mapeos Orphanet para un codigo de alto impacto; el codigo "
                "puede ser demasiado amplio para clasificacion automatica."
            ),
            "comentario_clinico": "Definir subcriterios o revisar casos trazadores.",
            "comentario_metodologico": "Mantener como sensibilidad hasta estrechar definicion.",
            "reviewer_flag": "HIGH_IMPACT_MULTIPLE_MAPPING",
        }

    if structural:
        return {
            "decision": "REVIEW_CLINICAL",
            "confianza": "media",
            "motivo_decision": (
                "Discrepancia estructural entre codigo operativo y CIE10 Orphanet."
            ),
            "comentario_clinico": "Revisar si corresponde exclusion o remapeo.",
            "comentario_metodologico": "Impacto menor que primera ola, pero requiere trazabilidad.",
            "reviewer_flag": "STRUCTURAL_MISMATCH",
        }

    if no_orpha_icd:
        return {
            "decision": "REVIEW_CLINICAL",
            "confianza": "baja",
            "motivo_decision": "Sin CIE10 Orphanet registrado en el catalogo.",
            "comentario_clinico": "Revisar evidencia externa antes de mantener.",
            "comentario_metodologico": "No clasificar como KEEP solo por nombre.",
            "reviewer_flag": "NO_ORPHA_ICD_EVIDENCE",
        }

    if multiple:
        return {
            "decision": "NARROW_DEFINITION",
            "confianza": "media",
            "motivo_decision": "Multiples mapeos Orphanet sugieren codigo amplio o ambiguo.",
            "comentario_clinico": "Evaluar si todos los mapeos son clinicamente equivalentes.",
            "comentario_metodologico": "Revisar amplitud antes de usar automaticamente.",
            "reviewer_flag": "MULTIPLE_ORPHA_MAPPING",
        }

    if high_impact:
        return {
            "decision": "KEEP",
            "confianza": "media",
            "motivo_decision": (
                "Sin flags estructurales automaticas, pero con alto impacto; queda como "
                "KEEP inicial sujeto a validacion por volumen."
            ),
            "comentario_clinico": "Validar por ser codigo de alto impacto.",
            "comentario_metodologico": "No hay alerta automatica de mapeo.",
            "reviewer_flag": "VALIDATE_HIGH_IMPACT_KEEP",
        }

    return {
        "decision": "KEEP",
        "confianza": "baja",
        "motivo_decision": "Sin flags automaticas de mapeo en esta etapa.",
        "comentario_clinico": "Revision de baja prioridad.",
        "comentario_metodologico": "Mantener provisionalmente hasta auditoria completa.",
        "reviewer_flag": "LOW_PRIORITY_KEEP",
    }


def requires_clinical_review(decision: str, reviewer_flag: str) -> bool:
    if decision in {"EXCLUDE", "REVIEW_CLINICAL", "NARROW_DEFINITION", "MAP_TO_SPECIFIC_ORPHA"}:
        return True
    return reviewer_flag == "VALIDATE_HIGH_IMPACT_KEEP"


def build_decisions(priority: pd.DataFrame, decision_date: str) -> pd.DataFrame:
    rows = []
    for _, row in priority.iterrows():
        decision = base_decision(row)
        reviewer_flag = clean_text(decision["reviewer_flag"])
        decision_value = clean_text(decision["decision"])

        out = {
            "cie10_codigo": clean_text(row.get("cie10_codigo")).upper(),
            "decision": decision_value,
            "estatus_decision": "PROPUESTA_INICIAL",
            "motivo_decision": decision["motivo_decision"],
            "confianza": decision["confianza"],
            "nombre_cie10_operativo": "",
            "nombre_orphanet_original": row.get("nombres_orphanet_top", ""),
            "orpha_number_original": row.get("orpha_numbers_top", ""),
            "cie10_orphanet_original": row.get("cie10_orphanet_top", ""),
            "tipo_match_original": row.get("tipo_match_top", ""),
            "eventos_epof_principal_h113130": int(as_number(row.get("eventos_epof_principal_h113130", 0))),
            "pacientes_epof_principal_h113130": int(as_number(row.get("pacientes_epof_principal_h113130", 0))),
            "casos_primera_epof_tardia_h113130": int(as_number(row.get("casos_primera_epof_tardia_h113130", 0))),
            "eventos_epof_principal_nacional": int(as_number(row.get("eventos_epof_principal_nacional", 0))),
            "pacientes_epof_principal_nacional": int(as_number(row.get("pacientes_epof_principal_nacional", 0))),
            "casos_odisea_nacional": int(as_number(row.get("casos_odisea_nacional", 0))),
            "pacientes_odisea_nacional": int(as_number(row.get("pacientes_odisea_nacional", 0))),
            "flags_automaticas": row.get("flags_automaticas", ""),
            "requiere_revision_clinica": requires_clinical_review(decision_value, reviewer_flag),
            "comentario_clinico": decision["comentario_clinico"],
            "comentario_metodologico": decision["comentario_metodologico"],
            "fecha_decision": decision_date,
            "revisor": "reglas_automaticas_codex",
            "reviewer_flag": reviewer_flag,
            "rank_priorizacion": int(as_number(row.get("rank_priorizacion", 0))),
            "puntaje_priorizacion": as_number(row.get("puntaje_priorizacion", 0)),
            "accion_sugerida_inicial_workpack": row.get("accion_sugerida_inicial", ""),
            "nombres_colombia_top": row.get("nombres_colombia_top", ""),
            "n_mapeos_catalogo": int(as_number(row.get("n_mapeos_catalogo", 0))),
            "n_orpha_unicos": int(as_number(row.get("n_orpha_unicos", 0))),
            "n_match_cie10_exacto": int(as_number(row.get("n_match_cie10_exacto", 0))),
        }
        rows.append(out)

    return pd.DataFrame(rows).sort_values("rank_priorizacion")


def write_report(decisions: pd.DataFrame, top_n: int) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = OUTPUTS_DIR / "reporte_primera_ola_auditoria.md"
    counts = decisions["decision"].value_counts().sort_index()
    review_count = int(decisions["requiere_revision_clinica"].sum())
    top = decisions.head(top_n)

    lines = [
        "# Reporte primera ola de auditoria",
        "",
        "Este reporte resume las decisiones iniciales propuestas por reglas automaticas.",
        "Las decisiones tienen estatus `PROPUESTA_INICIAL` y deben validarse antes de reemplazar el catalogo original.",
        "",
        "## Resumen de decisiones",
        "",
    ]
    for decision, count in counts.items():
        lines.append(f"- `{decision}`: {int(count):,}")
    lines.extend(
        [
            f"- Requieren revision clinica/metodologica: {review_count:,}",
            "",
            f"## Top {top_n} por priorizacion",
            "",
            "| rank | codigo | decision | confianza | reviewer_flag | eventos nacional | odiseas nacional | eventos H113130 | primera tardia H113130 |",
            "|---:|---|---|---|---|---:|---:|---:|---:|",
        ]
    )

    for _, row in top.iterrows():
        lines.append(
            "| {rank} | `{code}` | `{decision}` | {confidence} | {flag} | {nat_events:,} | {nat_odyssey:,} | {h_events:,} | {h_first:,} |".format(
                rank=int(row["rank_priorizacion"]),
                code=row["cie10_codigo"],
                decision=row["decision"],
                confidence=row["confianza"],
                flag=row["reviewer_flag"],
                nat_events=int(row["eventos_epof_principal_nacional"]),
                nat_odyssey=int(row["casos_odisea_nacional"]),
                h_events=int(row["eventos_epof_principal_h113130"]),
                h_first=int(row["casos_primera_epof_tardia_h113130"]),
            )
        )

    excluded = decisions[decisions["decision"].eq("EXCLUDE")]
    lines.extend(["", "## Exclusiones iniciales propuestas", ""])
    if excluded.empty:
        lines.append("No hay exclusiones automaticas iniciales.")
    else:
        lines.append("| codigo | motivo | eventos nacional | eventos H113130 |")
        lines.append("|---|---|---:|---:|")
        for _, row in excluded.iterrows():
            motivo = clean_text(row["motivo_decision"]).replace("|", "/")
            lines.append(
                f"| `{row['cie10_codigo']}` | {motivo} | {int(row['eventos_epof_principal_nacional']):,} | {int(row['eventos_epof_principal_h113130']):,} |"
            )

    report_path.write_text("\n".join(lines), encoding="utf-8")


def write_outputs(decisions: pd.DataFrame, output_path: Path, top_n: int) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    decisions.to_csv(output_path, index=False, encoding="utf-8")

    decisions[decisions["decision"].eq("EXCLUDE")].to_csv(
        OUTPUTS_DIR / "codigos_excluidos.csv", index=False, encoding="utf-8"
    )
    decisions[
        decisions["decision"].isin(
            ["REVIEW_CLINICAL", "NARROW_DEFINITION", "MAP_TO_SPECIFIC_ORPHA"]
        )
    ].to_csv(OUTPUTS_DIR / "codigos_revision_clinica.csv", index=False, encoding="utf-8")
    decisions[decisions["decision"].eq("KEEP")].to_csv(
        OUTPUTS_DIR / "codigos_keep_inicial.csv", index=False, encoding="utf-8"
    )
    write_report(decisions, top_n)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Propone decisiones iniciales para la auditoria del catalogo EPOF."
    )
    parser.add_argument("--priority", default=str(DEFAULT_PRIORITY))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--decision-date", default=DEFAULT_DATE)
    parser.add_argument("--top-n-report", type=int, default=50)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    priority_path = Path(args.priority)
    output_path = Path(args.output)
    priority = pd.read_csv(priority_path)
    decisions = build_decisions(priority, args.decision_date)
    write_outputs(decisions, output_path, args.top_n_report)
    print(f"Decisiones escritas en {output_path}")
    print(f"Total codigos: {len(decisions):,}")
    print(decisions["decision"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
