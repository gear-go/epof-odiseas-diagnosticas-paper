from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"
REVIEW_DIR = AUDIT_DIR / "evidencia" / "revision_clinica"

DEFAULT_INITIAL_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo.csv"
DEFAULT_VALIDATION_TEMPLATE = REVIEW_DIR / "plantilla_validacion_clinica.csv"
DEFAULT_FINAL_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo_validado.csv"
DEFAULT_DATE = "2026-04-25"

VALID_DECISIONS = {
    "KEEP",
    "EXCLUDE",
    "REVIEW_CLINICAL",
    "NARROW_DEFINITION",
    "MAP_TO_SPECIFIC_ORPHA",
}


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in {"nan", "none", "null", "na", "n/a", "<na>"} else text


def clean_code(value: object) -> str:
    return clean_text(value).upper()


def clean_decision(value: object) -> str:
    return clean_code(value)


def bool_for_final_review(decision: str) -> bool:
    return decision == "REVIEW_CLINICAL"


def load_inputs(decisions_path: Path, validation_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    decisions = pd.read_csv(decisions_path, dtype=str)
    validation = pd.read_csv(validation_path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    validation["cie10_codigo"] = validation["cie10_codigo"].map(clean_code)
    validation["decision_final_clinica"] = validation["decision_final_clinica"].map(
        clean_decision
    )
    return decisions, validation


def validate_inputs(decisions: pd.DataFrame, validation: pd.DataFrame) -> None:
    duplicated = validation["cie10_codigo"][validation["cie10_codigo"].duplicated()].unique()
    if len(duplicated):
        raise ValueError(f"Codigos duplicados en plantilla clinica: {', '.join(duplicated[:10])}")

    missing_decisions = validation.loc[
        validation["decision_final_clinica"].eq(""), "cie10_codigo"
    ].tolist()
    if missing_decisions:
        raise ValueError(
            "Hay codigos sin decision_final_clinica: "
            + ", ".join(missing_decisions[:20])
        )

    invalid_decisions = sorted(
        set(validation["decision_final_clinica"].unique()) - VALID_DECISIONS
    )
    if invalid_decisions:
        raise ValueError(
            "Decisiones finales no permitidas: " + ", ".join(invalid_decisions)
        )

    decision_codes = set(decisions["cie10_codigo"].unique())
    missing_codes = sorted(set(validation["cie10_codigo"].unique()) - decision_codes)
    if missing_codes:
        raise ValueError(
            "Codigos de plantilla no presentes en decisiones iniciales: "
            + ", ".join(missing_codes[:20])
        )

    required_cols = [
        "confianza_final_clinica",
        "fundamento_clinico",
        "requiere_definicion_estrecha",
        "definicion_estrecha_sugerida",
        "accion_catalogo_final",
        "comentario_para_metodos",
        "revisor_clinico",
        "fecha_revision",
    ]
    missing_cols = [col for col in required_cols if col not in validation.columns]
    if missing_cols:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(missing_cols))


def consolidate(
    decisions: pd.DataFrame,
    validation: pd.DataFrame,
    default_date: str,
) -> pd.DataFrame:
    validation_cols = [
        "cie10_codigo",
        "decision_propuesta",
        "decision_final_clinica",
        "confianza_final_clinica",
        "fundamento_clinico",
        "requiere_definicion_estrecha",
        "definicion_estrecha_sugerida",
        "accion_catalogo_final",
        "comentario_para_metodos",
        "revisor_clinico",
        "fecha_revision",
    ]
    validation = validation[validation_cols].copy()
    validation = validation.rename(
        columns={
            "decision_propuesta": "decision_propuesta_validacion",
            "decision_final_clinica": "decision_final_clinica_validada",
            "confianza_final_clinica": "confianza_final_clinica_validada",
        }
    )

    out = decisions.copy()
    out = out.rename(
        columns={
            "decision": "decision_propuesta_inicial",
            "confianza": "confianza_propuesta_inicial",
            "motivo_decision": "motivo_decision_propuesta_inicial",
            "comentario_clinico": "comentario_clinico_propuesta_inicial",
            "comentario_metodologico": "comentario_metodologico_propuesta_inicial",
            "fecha_decision": "fecha_decision_propuesta_inicial",
            "revisor": "revisor_propuesta_inicial",
        }
    )
    out = out.merge(validation, on="cie10_codigo", how="left")

    validated = out["decision_final_clinica_validada"].notna()
    out["decision"] = out["decision_propuesta_inicial"]
    out.loc[validated, "decision"] = out.loc[validated, "decision_final_clinica_validada"]

    out["confianza"] = out["confianza_propuesta_inicial"]
    out.loc[validated, "confianza"] = out.loc[
        validated, "confianza_final_clinica_validada"
    ].map(clean_text)

    out["motivo_decision"] = out["motivo_decision_propuesta_inicial"]
    out.loc[validated, "motivo_decision"] = out.loc[
        validated, "fundamento_clinico"
    ].map(clean_text)

    out["comentario_clinico"] = out.get("comentario_clinico_propuesta_inicial", "")
    out.loc[validated, "comentario_clinico"] = out.loc[
        validated, "fundamento_clinico"
    ].map(clean_text)

    out["comentario_metodologico"] = out.get(
        "comentario_metodologico_propuesta_inicial", ""
    )
    out.loc[validated, "comentario_metodologico"] = out.loc[
        validated, "comentario_para_metodos"
    ].map(clean_text)

    out["fecha_decision"] = out.get("fecha_decision_propuesta_inicial", default_date)
    out.loc[validated, "fecha_decision"] = out.loc[
        validated, "fecha_revision"
    ].map(lambda x: clean_text(x) or default_date)

    out["revisor"] = out.get("revisor_propuesta_inicial", "")
    out.loc[validated, "revisor"] = out.loc[
        validated, "revisor_clinico"
    ].map(lambda x: clean_text(x) or "validacion_clinica")

    out["estatus_decision"] = out.get("estatus_decision", "PROPUESTA_INICIAL")
    out.loc[validated, "estatus_decision"] = "VALIDADA_CLINICAMENTE"
    out["requiere_revision_clinica"] = out["decision"].map(bool_for_final_review)
    out["decision_cambio_vs_propuesta"] = (
        out["decision"].map(clean_decision)
        != out["decision_propuesta_inicial"].map(clean_decision)
    )
    out["validacion_clinica_aplicada"] = validated

    first_cols = [
        "cie10_codigo",
        "decision",
        "estatus_decision",
        "motivo_decision",
        "confianza",
        "requiere_revision_clinica",
        "comentario_clinico",
        "comentario_metodologico",
        "fecha_decision",
        "revisor",
        "decision_cambio_vs_propuesta",
        "validacion_clinica_aplicada",
        "decision_propuesta_inicial",
        "confianza_propuesta_inicial",
        "motivo_decision_propuesta_inicial",
        "decision_final_clinica_validada",
        "confianza_final_clinica_validada",
        "fundamento_clinico",
        "requiere_definicion_estrecha",
        "definicion_estrecha_sugerida",
        "accion_catalogo_final",
        "comentario_para_metodos",
        "revisor_clinico",
        "fecha_revision",
    ]
    remaining = [col for col in out.columns if col not in first_cols]
    return out[[col for col in first_cols if col in out.columns] + remaining]


def write_summaries(final: pd.DataFrame, validation: pd.DataFrame) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    cross = pd.crosstab(
        validation["decision_propuesta"].map(clean_decision),
        validation["decision_final_clinica"].map(clean_decision),
        margins=True,
    )
    cross.to_csv(OUTPUTS_DIR / "matriz_cambios_validacion_clinica.csv", encoding="utf-8")

    summary_rows = []
    for decision, count in final["decision"].value_counts().sort_index().items():
        summary_rows.append({"decision_final": decision, "codigos": int(count)})
    pd.DataFrame(summary_rows).to_csv(
        OUTPUTS_DIR / "resumen_decisiones_finales.csv", index=False, encoding="utf-8"
    )

    validated = final[final["validacion_clinica_aplicada"] == True].copy()
    change_count = int(validated["decision_cambio_vs_propuesta"].sum())
    confidence_counts = (
        validated["confianza"].map(clean_text).value_counts(dropna=False).sort_index()
    )
    final_counts = final["decision"].value_counts().sort_index()
    remaining_review = int(final["decision"].eq("REVIEW_CLINICAL").sum())

    lines = [
        "# Consolidacion de validacion clinica",
        "",
        "La plantilla clinica validada fue integrada a `decisiones_por_codigo_validado.csv`.",
        "",
        "## Cobertura",
        "",
        f"- Codigos en decisiones totales: {len(final):,}",
        f"- Codigos validados clinicamente: {len(validated):,}",
        f"- Codigos con cambio respecto a propuesta inicial: {change_count:,}",
        f"- Codigos que permanecen en `REVIEW_CLINICAL`: {remaining_review:,}",
        "",
        "## Decisiones finales",
        "",
    ]
    for decision, count in final_counts.items():
        lines.append(f"- `{decision}`: {int(count):,}")

    lines.extend(["", "## Confianza en codigos validados", ""])
    for confidence, count in confidence_counts.items():
        lines.append(f"- `{confidence}`: {int(count):,}")

    lines.extend(
        [
            "",
            "## Trazabilidad",
            "",
            "- La propuesta automatica inicial queda preservada en columnas `*_propuesta_inicial`.",
            "- La decision validada queda en `decision`, `motivo_decision`, `confianza`, `revisor` y `fecha_decision`.",
            "- El detalle de cambios queda en `matriz_cambios_validacion_clinica.csv`.",
            "",
        ]
    )
    (OUTPUTS_DIR / "reporte_consolidacion_validacion_clinica.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def backup_if_requested(path: Path, backup: bool) -> None:
    if not backup or not path.exists():
        return
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_name(f"{path.name}.bak.{timestamp}")
    shutil.copy2(path, backup_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Consolida plantilla de validacion clinica en decisiones finales."
    )
    parser.add_argument("--initial-decisions", default=str(DEFAULT_INITIAL_DECISIONS))
    parser.add_argument("--validation-template", default=str(DEFAULT_VALIDATION_TEMPLATE))
    parser.add_argument("--output", default=str(DEFAULT_FINAL_DECISIONS))
    parser.add_argument("--default-date", default=DEFAULT_DATE)
    parser.add_argument(
        "--update-canonical",
        action="store_true",
        help="Tambien reemplaza outputs/decisiones_por_codigo.csv tras crear backup.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    initial_path = Path(args.initial_decisions)
    validation_path = Path(args.validation_template)
    output_path = Path(args.output)

    decisions, validation = load_inputs(initial_path, validation_path)
    validate_inputs(decisions, validation)
    final = consolidate(decisions, validation, args.default_date)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(output_path, index=False, encoding="utf-8")
    write_summaries(final, validation)

    if args.update_canonical:
        canonical = DEFAULT_INITIAL_DECISIONS
        backup_if_requested(canonical, backup=True)
        final.to_csv(canonical, index=False, encoding="utf-8")

    print(f"Decisiones validadas escritas en {output_path}")
    print(f"Codigos totales: {len(final):,}")
    print(final["decision"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
