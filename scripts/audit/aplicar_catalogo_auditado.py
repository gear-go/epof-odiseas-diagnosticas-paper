from __future__ import annotations

import argparse
import math
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_CATALOG = (
    ROOT
    / "Semana_I_2025"
    / "CIE_10_ER"
    / "homologacion_orphanet_final_20250702_075313_con_orpha.csv"
)
DEFAULT_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo.csv"
DEFAULT_EVENTS = ROOT / "events_with_rare_disease_chapters3.csv"
DEFAULT_ODYSSEY = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_HOSPITAL_FIRST_LATE = (
    ROOT / "outputs" / "hospital_113130_epof" / "hospital_113130_primera_epof_tardia.csv"
)
DEFAULT_HOSPITAL_NOTEBOOK = (
    ROOT
    / "outputs"
    / "hospital_113130_epof"
    / "hospital_113130_odisea_tipo_notebook_fechas_corregidas.csv"
)

TARGET_HOSPITAL = "113130"
MAIN_DECISIONS = {"KEEP", "MAP_TO_SPECIFIC_ORPHA"}


def clean_code(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip().upper()
    if text.lower() in {"", "nan", "none", "null", "na", "n/a", "<na>"}:
        return ""
    return text


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if text.lower() in {"", "nan", "none", "null", "na", "n/a", "<na>"}:
        return ""
    return text


def numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def load_catalog(path: Path) -> pd.DataFrame:
    catalog = pd.read_csv(path, dtype=str)
    catalog["cie10_codigo"] = catalog["CIE10_Colombia"].map(clean_code)
    return catalog[catalog["cie10_codigo"] != ""].copy()


def load_decisions(path: Path) -> pd.DataFrame:
    decisions = pd.read_csv(path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    decisions["decision"] = decisions["decision"].map(clean_code)
    return decisions[decisions["cie10_codigo"] != ""].copy()


def scenario_code_sets(
    catalog: pd.DataFrame,
    decisions: pd.DataFrame,
) -> dict[str, set[str]]:
    original = set(catalog["cie10_codigo"].unique())
    main = set(
        decisions.loc[decisions["decision"].isin(MAIN_DECISIONS), "cie10_codigo"].unique()
    )
    sensitivity = set(
        decisions.loc[~decisions["decision"].eq("EXCLUDE"), "cie10_codigo"].unique()
    )
    return {
        "original": original,
        "auditado_conservador": original & main,
        "sensibilidad_sin_exclude": original & sensitivity,
    }


def write_catalogs(catalog: pd.DataFrame, decisions: pd.DataFrame, code_sets: dict[str, set[str]]) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    decision_cols = [
        "cie10_codigo",
        "decision",
        "estatus_decision",
        "motivo_decision",
        "confianza",
        "reviewer_flag",
        "requiere_revision_clinica",
    ]
    decision_meta = decisions[[col for col in decision_cols if col in decisions.columns]].drop_duplicates(
        "cie10_codigo"
    )
    enriched = catalog.merge(decision_meta, on="cie10_codigo", how="left")

    main = enriched[enriched["cie10_codigo"].isin(code_sets["auditado_conservador"])].copy()
    sensitivity = enriched[enriched["cie10_codigo"].isin(code_sets["sensibilidad_sin_exclude"])].copy()
    outside_main = enriched[~enriched["cie10_codigo"].isin(code_sets["auditado_conservador"])].copy()

    main.to_csv(OUTPUTS_DIR / "catalogo_epof_auditado.csv", index=False, encoding="utf-8")
    sensitivity.to_csv(
        OUTPUTS_DIR / "catalogo_epof_sensibilidad.csv", index=False, encoding="utf-8"
    )
    outside_main.to_csv(
        OUTPUTS_DIR / "codigos_fuera_analisis_principal.csv", index=False, encoding="utf-8"
    )

    rows = []
    for scenario, codes in code_sets.items():
        rows.append(
            {
                "escenario": scenario,
                "codigos_unicos": len(codes),
                "filas_catalogo": int(catalog["cie10_codigo"].isin(codes).sum()),
            }
        )
    pd.DataFrame(rows).to_csv(
        OUTPUTS_DIR / "resumen_catalogos_generados.csv", index=False, encoding="utf-8"
    )


def scan_event_impact(
    events_path: Path,
    code_sets: dict[str, set[str]],
    chunksize: int,
    target_hospital: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    scenario_names = list(code_sets)
    national_events = Counter({name: 0 for name in scenario_names})
    national_patients: dict[str, set[str]] = {name: set() for name in scenario_names}
    hospital_events = Counter({name: 0 for name in scenario_names})
    hospital_patients: dict[str, set[str]] = {name: set() for name in scenario_names}
    total_events_national = 0
    total_events_hospital = 0
    target_total_patients: set[str] = set()
    hospital_total_events_by_code = Counter()
    hospital_epof_events_by_scenario: dict[str, Counter[str]] = {
        name: Counter() for name in scenario_names
    }

    usecols = ["COD_HOSPITAL", "CIP_ENCRIPTADO", "DIAGNOSTICO1"]
    for chunk_number, chunk in enumerate(
        pd.read_csv(
            events_path,
            sep="|",
            usecols=usecols,
            dtype=str,
            chunksize=chunksize,
            encoding="utf-8",
        ),
        start=1,
    ):
        chunk["cod_hospital"] = chunk["COD_HOSPITAL"].map(clean_text)
        chunk["paciente"] = chunk["CIP_ENCRIPTADO"].map(clean_text)
        chunk["cie10_codigo"] = chunk["DIAGNOSTICO1"].map(clean_code)

        total_events_national += len(chunk)
        hospital_counts = chunk["cod_hospital"].value_counts(dropna=True)
        hospital_total_events_by_code.update(hospital_counts.to_dict())

        target_mask = chunk["cod_hospital"].eq(target_hospital)
        total_events_hospital += int(target_mask.sum())
        target_total_patients.update(
            patient for patient in chunk.loc[target_mask, "paciente"] if patient
        )

        for scenario, codes in code_sets.items():
            mask = chunk["cie10_codigo"].isin(codes)
            national_events[scenario] += int(mask.sum())
            national_patients[scenario].update(
                patient for patient in chunk.loc[mask, "paciente"] if patient
            )

            target_epof_mask = target_mask & mask
            hospital_events[scenario] += int(target_epof_mask.sum())
            hospital_patients[scenario].update(
                patient for patient in chunk.loc[target_epof_mask, "paciente"] if patient
            )

            scenario_hospital_counts = chunk.loc[mask, "cod_hospital"].value_counts(dropna=True)
            hospital_epof_events_by_scenario[scenario].update(
                scenario_hospital_counts.to_dict()
            )

        if chunk_number % 10 == 0:
            print(f"  chunks procesados: {chunk_number:,}")

    national_rows = []
    hospital_rows = []
    for scenario in scenario_names:
        national_rows.append(
            {
                "escenario": scenario,
                "eventos_totales_nacional": total_events_national,
                "eventos_epof_principal": national_events[scenario],
                "pacientes_epof_principal": len(national_patients[scenario]),
                "pct_eventos_epof": (
                    national_events[scenario] / total_events_national * 100
                    if total_events_national
                    else math.nan
                ),
            }
        )

        target_epof_events = hospital_events[scenario]
        target_total_events = hospital_total_events_by_code.get(target_hospital, 0)
        target_pct = (
            target_epof_events / target_total_events * 100 if target_total_events else 0.0
        )
        epof_counts = hospital_epof_events_by_scenario[scenario]
        pct_values = []
        for hospital_code, total in hospital_total_events_by_code.items():
            epof_events = epof_counts.get(hospital_code, 0)
            pct_values.append((hospital_code, epof_events / total * 100 if total else 0.0))

        rank_eventos = 1 + sum(
            1 for value in epof_counts.values() if value > target_epof_events
        )
        rank_pct = 1 + sum(1 for _, pct in pct_values if pct > target_pct)

        hospital_rows.append(
            {
                "escenario": scenario,
                "cod_hospital": target_hospital,
                "eventos_totales_hospital": total_events_hospital,
                "pacientes_totales_hospital": len(target_total_patients),
                "eventos_epof_principal": target_epof_events,
                "pacientes_epof_principal": len(hospital_patients[scenario]),
                "pct_eventos_epof": target_pct,
                "rank_eventos_epof_principal": rank_eventos,
                "rank_pct_eventos_epof": rank_pct,
            }
        )

    return pd.DataFrame(national_rows), pd.DataFrame(hospital_rows)


def summarize_case_file(
    path: Path,
    code_sets: dict[str, set[str]],
    code_column: str = "epof_codigo",
    prefix: str = "",
) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame({"escenario": list(code_sets)})

    data = pd.read_csv(path, dtype=str)
    data["cie10_codigo"] = data[code_column].map(clean_code)
    if "paciente_id" in data.columns:
        data["paciente_id"] = data["paciente_id"].map(clean_text)
    for col in ["tiempo_hasta_diagnostico_dias", "eventos_previos", "peso_grd"]:
        if col in data.columns:
            data[col] = numeric(data[col])

    rows = []
    for scenario, codes in code_sets.items():
        sub = data[data["cie10_codigo"].isin(codes)].copy()
        tiempos = sub.get("tiempo_hasta_diagnostico_dias", pd.Series(dtype=float))
        eventos_previos = sub.get("eventos_previos", pd.Series(dtype=float))
        peso = sub.get("peso_grd", pd.Series(dtype=float))
        rows.append(
            {
                "escenario": scenario,
                f"{prefix}casos": int(len(sub)),
                f"{prefix}pacientes": int(sub["paciente_id"].nunique()) if "paciente_id" in sub.columns else 0,
                f"{prefix}epof_unicos": int(sub["cie10_codigo"].nunique()),
                f"{prefix}tiempo_mediana_dias": float(tiempos.median(skipna=True))
                if len(sub) and tiempos.notna().any()
                else math.nan,
                f"{prefix}tiempo_promedio_dias": float(tiempos.mean(skipna=True))
                if len(sub) and tiempos.notna().any()
                else math.nan,
                f"{prefix}eventos_previos_promedio": float(eventos_previos.mean(skipna=True))
                if len(sub) and eventos_previos.notna().any()
                else math.nan,
                f"{prefix}casos_3mas_eventos": int((eventos_previos >= 3).sum())
                if len(sub)
                else 0,
                f"{prefix}casos_mas_1ano": int((tiempos > 365).sum()) if len(sub) else 0,
                f"{prefix}peso_grd_promedio": float(peso.mean(skipna=True))
                if len(sub) and peso.notna().any()
                else math.nan,
            }
        )
    return pd.DataFrame(rows)


def add_delta_columns(df: pd.DataFrame, metric_cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    original = out[out["escenario"].eq("original")]
    if original.empty:
        return out
    base = original.iloc[0]
    for col in metric_cols:
        if col not in out.columns:
            continue
        base_value = pd.to_numeric(pd.Series([base[col]]), errors="coerce").iloc[0]
        values = pd.to_numeric(out[col], errors="coerce")
        out[f"{col}_delta_vs_original"] = values - base_value
        out[f"{col}_reduccion_pct_vs_original"] = (
            (base_value - values) / base_value * 100 if base_value else math.nan
        )
    return out


def write_impact_reports(national: pd.DataFrame, hospital: pd.DataFrame) -> None:
    report_path = OUTPUTS_DIR / "reporte_impacto_pre_post.md"
    main_nat = national[national["escenario"].eq("auditado_conservador")].iloc[0]
    orig_nat = national[national["escenario"].eq("original")].iloc[0]
    main_hosp = hospital[hospital["escenario"].eq("auditado_conservador")].iloc[0]
    orig_hosp = hospital[hospital["escenario"].eq("original")].iloc[0]

    def reduction(original: float, new: float) -> float:
        return (original - new) / original * 100 if original else math.nan

    lines = [
        "# Impacto pre/post del catalogo auditado",
        "",
        "Escenarios:",
        "",
        "- `original`: catalogo EPOF-Orphanet original.",
        "- `auditado_conservador`: solo `KEEP` y `MAP_TO_SPECIFIC_ORPHA`.",
        "- `sensibilidad_sin_exclude`: excluye solo codigos `EXCLUDE`.",
        "",
        "## Nacional",
        "",
        (
            f"- Eventos EPOF principales: {int(orig_nat['eventos_epof_principal']):,} -> "
            f"{int(main_nat['eventos_epof_principal']):,} "
            f"({reduction(orig_nat['eventos_epof_principal'], main_nat['eventos_epof_principal']):.1f}% menos)."
        ),
        (
            f"- Casos de odisea exportados: {int(orig_nat['odisea_casos']):,} -> "
            f"{int(main_nat['odisea_casos']):,} "
            f"({reduction(orig_nat['odisea_casos'], main_nat['odisea_casos']):.1f}% menos)."
        ),
        "",
        "## Hospital 113130",
        "",
        (
            f"- Eventos EPOF principales: {int(orig_hosp['eventos_epof_principal']):,} -> "
            f"{int(main_hosp['eventos_epof_principal']):,} "
            f"({reduction(orig_hosp['eventos_epof_principal'], main_hosp['eventos_epof_principal']):.1f}% menos)."
        ),
        (
            f"- Proporcion de eventos EPOF: {orig_hosp['pct_eventos_epof']:.2f}% -> "
            f"{main_hosp['pct_eventos_epof']:.2f}%."
        ),
        (
            f"- Primera EPOF tardia estricta: {int(orig_hosp['primera_epof_tardia_casos']):,} -> "
            f"{int(main_hosp['primera_epof_tardia_casos']):,} "
            f"({reduction(orig_hosp['primera_epof_tardia_casos'], main_hosp['primera_epof_tardia_casos']):.1f}% menos)."
        ),
        (
            f"- Ranking por proporcion EPOF: {int(orig_hosp['rank_pct_eventos_epof'])} -> "
            f"{int(main_hosp['rank_pct_eventos_epof'])}."
        ),
        "",
        "Las tablas completas quedan en `impacto_metricas_nacional.csv` e `impacto_metricas_hospital_113130.csv`.",
        "",
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")


def build(args: argparse.Namespace) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    catalog = load_catalog(Path(args.catalog))
    decisions = load_decisions(Path(args.decisions))
    code_sets = scenario_code_sets(catalog, decisions)

    write_catalogs(catalog, decisions, code_sets)

    print("Escaneando eventos para impacto pre/post...")
    national_events, hospital_events = scan_event_impact(
        events_path=Path(args.events),
        code_sets=code_sets,
        chunksize=args.chunksize,
        target_hospital=args.target_hospital,
    )

    national_odyssey = summarize_case_file(
        Path(args.odyssey_cases), code_sets, prefix="odisea_"
    )
    hospital_first = summarize_case_file(
        Path(args.hospital_first_late), code_sets, prefix="primera_epof_tardia_"
    )
    hospital_notebook = summarize_case_file(
        Path(args.hospital_notebook), code_sets, prefix="odisea_tipo_notebook_"
    )

    catalog_summary = pd.read_csv(OUTPUTS_DIR / "resumen_catalogos_generados.csv")
    national = national_events.merge(national_odyssey, on="escenario", how="left").merge(
        catalog_summary, on="escenario", how="left"
    )
    hospital = (
        hospital_events.merge(hospital_notebook, on="escenario", how="left")
        .merge(hospital_first, on="escenario", how="left")
        .merge(catalog_summary, on="escenario", how="left")
    )

    national_metric_cols = [
        "eventos_epof_principal",
        "pacientes_epof_principal",
        "odisea_casos",
        "odisea_pacientes",
        "codigos_unicos",
        "filas_catalogo",
    ]
    hospital_metric_cols = [
        "eventos_epof_principal",
        "pacientes_epof_principal",
        "odisea_tipo_notebook_casos",
        "primera_epof_tardia_casos",
        "codigos_unicos",
        "filas_catalogo",
    ]
    national = add_delta_columns(national, national_metric_cols)
    hospital = add_delta_columns(hospital, hospital_metric_cols)

    national.to_csv(OUTPUTS_DIR / "impacto_metricas_nacional.csv", index=False, encoding="utf-8")
    hospital.to_csv(
        OUTPUTS_DIR / "impacto_metricas_hospital_113130.csv",
        index=False,
        encoding="utf-8",
    )
    write_impact_reports(national, hospital)
    print("Catalogos e impacto escritos en auditoria_catalogo_epof/outputs")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aplica decisiones de auditoria y recalcula impacto pre/post."
    )
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--events", default=str(DEFAULT_EVENTS))
    parser.add_argument("--odyssey-cases", default=str(DEFAULT_ODYSSEY))
    parser.add_argument("--hospital-first-late", default=str(DEFAULT_HOSPITAL_FIRST_LATE))
    parser.add_argument("--hospital-notebook", default=str(DEFAULT_HOSPITAL_NOTEBOOK))
    parser.add_argument("--target-hospital", default=TARGET_HOSPITAL)
    parser.add_argument("--chunksize", type=int, default=250_000)
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())
