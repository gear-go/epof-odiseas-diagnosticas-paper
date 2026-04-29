from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import polars as pl


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"

DEFAULT_GRD = ROOT / "grd_historico_2019_2024.csv"
DEFAULT_CATALOG = (
    ROOT
    / "Semana_I_2025"
    / "CIE_10_ER"
    / "homologacion_orphanet_final_20250702_075313_con_orpha.csv"
)
DEFAULT_DECISIONS = AUDIT_DIR / "outputs" / "decisiones_por_codigo_validado.csv"
DEFAULT_HOSPITALS = ROOT / "Hospitales.csv"
DEFAULT_OUT_DIR = ROOT / "outputs" / "grd_historico_2019_2024_canonico"
DEFAULT_START_YEAR = 2019
DEFAULT_END_YEAR = 2024

MAIN_DECISIONS = {"KEEP", "MAP_TO_SPECIFIC_ORPHA"}
EXCLUDE_DECISIONS = {"EXCLUDE"}

DIAGNOSIS_COLS = [f"DIAGNOSTICO{i}" for i in range(1, 36)]
USECOLS = [
    "COD_HOSPITAL",
    "CIP_ENCRIPTADO",
    "FECHA_INGRESO",
    "FECHAALTA",
    *DIAGNOSIS_COLS,
    "IR_29301_COD_GRD",
    "IR_29301_PESO",
    "IND",
    "TIPO_INGRESO",
    "SEXO",
    "FECHA_NACIMIENTO",
    "SERVICIO_SALUD",
    "TIPOALTA",
    "IR_29301_SEVERIDAD",
    "IR_29301_MORTALIDAD",
]

BROAD_PROXY_PATTERN = (
    r"^(?:Q|Z|D[5-8]|E[7-8]|M3[1-5]|M3[3-4]\.|G7[0-2]|G31\.8[2-9]|"
    r"G62\.9|G93\.1|E74\.0[2-9]|E75\.2[1-9]|E88\.4[1-9]|E71\.3[0-9]|"
    r"D6[1-8]|D81\.|D83\.|I77\.8[2-9]|L93\.0|H20\.9|N76\.6)"
)

INESPECIFICOS = {
    "R50.9",
    "R52",
    "M79.3",
    "G43.9",
    "F41.9",
    "R53",
    "R06.0",
    "R51",
    "R10.4",
    "K59.0",
    "M25.5",
    "R42",
    "R05",
    "R11",
    "R50",
    "F43.2",
    "G47.9",
    "R20.0",
    "R20.2",
    "M62.8",
}


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return "" if text.lower() in {"nan", "none", "null", "na", "n/a", "<na>"} else text


def clean_code(value: object) -> str:
    return clean_text(value).upper()


def clean_expr(name: str) -> pl.Expr:
    return pl.col(name).cast(pl.Utf8).str.strip_chars().str.to_uppercase()


def numeric_peso(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype(str).str.replace(",", ".", regex=False), errors="coerce")


def parse_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")


def is_inespecifico(code: str) -> bool:
    code = clean_code(code)
    return code in INESPECIFICOS or code.startswith("R")


def pct(num: float, den: float) -> float:
    return (num / den * 100.0) if den else 0.0


def load_hospital_names(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    hospitals = pd.read_csv(
        path,
        sep=r"\s*\|\s*",
        header=None,
        names=["cod_hospital", "nombre_hospital"],
        dtype=str,
        engine="python",
        encoding="utf-8",
    )
    hospitals["cod_hospital"] = hospitals["cod_hospital"].map(clean_text)
    hospitals["nombre_hospital"] = hospitals["nombre_hospital"].map(clean_text)
    return dict(zip(hospitals["cod_hospital"], hospitals["nombre_hospital"]))


def load_code_sets(catalog_path: Path, decisions_path: Path) -> tuple[dict[str, set[str]], pd.DataFrame]:
    catalog = pd.read_csv(catalog_path, dtype=str)
    original = set(catalog["CIE10_Colombia"].map(clean_code).dropna())
    original = {code for code in original if code}

    decisions = pd.read_csv(decisions_path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    decisions["decision"] = decisions["decision"].map(clean_code)

    main_codes = set(
        decisions.loc[decisions["decision"].isin(MAIN_DECISIONS), "cie10_codigo"].dropna()
    )
    sensitivity_codes = set(
        decisions.loc[~decisions["decision"].isin(EXCLUDE_DECISIONS), "cie10_codigo"].dropna()
    )

    return (
        {
            "catalogo_original": original,
            "auditado_conservador": original & main_codes,
            "sensibilidad_sin_exclude": original & sensitivity_codes,
        },
        decisions,
    )


def scan_grd(path: Path) -> pl.LazyFrame:
    return pl.scan_csv(
        path,
        separator="|",
        infer_schema_length=0,
        ignore_errors=True,
        null_values=["", "NA", "NaN", "nan", "NULL", "null"],
    )


def year_expr() -> pl.Expr:
    date_text = pl.col("FECHA_INGRESO").cast(pl.Utf8).str.strip_chars()
    return (
        pl.when(date_text.str.contains(r"^\d{4}"))
        .then(date_text.str.slice(0, 4))
        .otherwise(date_text.str.extract(r"(\d{4})$", 1))
        .cast(pl.Int32, strict=False)
    )


def any_code_expr(codes: set[str]) -> pl.Expr:
    if not codes:
        return pl.lit(False)
    return pl.any_horizontal([clean_expr(col).is_in(codes) for col in DIAGNOSIS_COLS])


def broad_proxy_expr() -> pl.Expr:
    return pl.any_horizontal(
        [clean_expr(col).str.contains(BROAD_PROXY_PATTERN) for col in DIAGNOSIS_COLS]
    )


def collect_period_denominators(
    grd_path: Path, code_sets: dict[str, set[str]], out_dir: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    base = scan_grd(grd_path).with_columns(
        patient=pl.col("CIP_ENCRIPTADO").cast(pl.Utf8).str.strip_chars(),
        hospital=pl.col("COD_HOSPITAL").cast(pl.Utf8).str.strip_chars(),
        year=year_expr(),
        diag1=clean_expr("DIAGNOSTICO1"),
        broad_proxy=broad_proxy_expr(),
    )

    period_rows: list[dict[str, object]] = []
    year_rows: list[pd.DataFrame] = []

    periods = {
        "2019_2023": (2019, 2023),
        "2019_2024": (2019, 2024),
    }

    for period, (start, end) in periods.items():
        lf_period = base.filter(pl.col("year").is_between(start, end))
        for scenario, codes in code_sets.items():
            principal = pl.col("diag1").is_in(codes)
            any_diag = any_code_expr(codes)
            result = lf_period.select(
                pl.len().alias("eventos_grd_total"),
                pl.col("patient").n_unique().alias("pacientes_grd_total"),
                pl.col("hospital").n_unique().alias("hospitales_grd_total"),
                pl.col("broad_proxy").sum().alias("eventos_proxy_capitulos"),
                pl.col("patient")
                .filter(pl.col("broad_proxy"))
                .n_unique()
                .alias("pacientes_proxy_capitulos"),
                principal.sum().alias("eventos_epof_principal"),
                pl.col("patient").filter(principal).n_unique().alias("pacientes_epof_principal"),
                any_diag.sum().alias("eventos_epof_cualquier_diagnostico"),
                pl.col("patient")
                .filter(any_diag)
                .n_unique()
                .alias("pacientes_epof_cualquier_diagnostico"),
            ).collect()
            row = result.to_dicts()[0]
            row.update(
                {
                    "periodo": period,
                    "anio_inicio": start,
                    "anio_fin": end,
                    "escenario_catalogo": scenario,
                    "codigos_catalogo": len(codes),
                }
            )
            period_rows.append(row)

            by_year = (
                lf_period.group_by("year")
                .agg(
                    pl.len().alias("eventos_grd_total"),
                    pl.col("patient").n_unique().alias("pacientes_grd_total"),
                    pl.col("hospital").n_unique().alias("hospitales_grd_total"),
                    pl.col("broad_proxy").sum().alias("eventos_proxy_capitulos"),
                    principal.sum().alias("eventos_epof_principal"),
                    pl.col("patient")
                    .filter(principal)
                    .n_unique()
                    .alias("pacientes_epof_principal"),
                    any_diag.sum().alias("eventos_epof_cualquier_diagnostico"),
                    pl.col("patient")
                    .filter(any_diag)
                    .n_unique()
                    .alias("pacientes_epof_cualquier_diagnostico"),
                )
                .sort("year")
                .collect()
                .to_pandas()
            )
            by_year.insert(0, "escenario_catalogo", scenario)
            by_year.insert(0, "periodo", period)
            year_rows.append(by_year)

            code_counts = (
                lf_period.filter(principal)
                .group_by("diag1")
                .agg(
                    pl.len().alias("eventos_epof_principal"),
                    pl.col("patient").n_unique().alias("pacientes_epof_principal"),
                )
                .sort("eventos_epof_principal", descending=True)
                .collect()
                .rename({"diag1": "epof_codigo"})
                .to_pandas()
            )
            code_counts.to_csv(
                out_dir / f"eventos_epof_principal_por_codigo_{scenario}_{period}.csv",
                index=False,
                encoding="utf-8",
            )

    period_df = pd.DataFrame(period_rows)
    year_df = pd.concat(year_rows, ignore_index=True)
    period_df.to_csv(out_dir / "resumen_nacional_periodos.csv", index=False, encoding="utf-8")
    year_df.to_csv(out_dir / "resumen_nacional_por_anio.csv", index=False, encoding="utf-8")
    return period_df, year_df


def collect_file_year_quality(grd_path: Path, start_year: int, end_year: int) -> dict[str, int]:
    result = (
        scan_grd(grd_path)
        .with_columns(year=year_expr())
        .select(
            pl.len().alias("registros_archivo_total"),
            pl.col("year").is_null().sum().alias("registros_sin_anio_parseable"),
            pl.col("year")
            .is_between(start_year, end_year)
            .sum()
            .alias("registros_en_periodo_analitico"),
        )
        .collect()
        .to_dicts()[0]
    )
    result["registros_fuera_periodo_analitico"] = (
        result["registros_archivo_total"] - result["registros_en_periodo_analitico"]
    )
    return {key: int(value) for key, value in result.items()}


def collect_candidate_patients(
    grd_path: Path, codes: set[str], start_year: int, end_year: int
) -> set[str]:
    patients = (
        scan_grd(grd_path)
        .with_columns(
            patient=pl.col("CIP_ENCRIPTADO").cast(pl.Utf8).str.strip_chars(),
            year=year_expr(),
        )
        .filter(pl.col("year").is_between(start_year, end_year))
        .filter(clean_expr("DIAGNOSTICO1").is_in(codes))
        .select("patient")
        .unique()
        .collect()
        .get_column("patient")
        .drop_nulls()
        .to_list()
    )
    return {clean_text(patient) for patient in patients if clean_text(patient)}


def read_events_for_patients(
    grd_path: Path,
    patient_ids: set[str],
    start_year: int,
    end_year: int,
    chunksize: int = 250_000,
) -> pd.DataFrame:
    rows: list[pd.DataFrame] = []
    offset = 0
    for chunk in pd.read_csv(
        grd_path,
        sep="|",
        usecols=USECOLS,
        dtype=str,
        chunksize=chunksize,
        encoding="utf-8",
    ):
        chunk.insert(0, "__row_id", np.arange(offset, offset + len(chunk), dtype=np.int64))
        offset += len(chunk)
        patients = chunk["CIP_ENCRIPTADO"].map(clean_text)
        mask = patients.isin(patient_ids)
        if mask.any():
            selected = chunk.loc[mask].copy()
            selected["PACIENTE_ID"] = patients.loc[mask].values
            selected_dates = parse_date(selected["FECHA_INGRESO"])
            selected = selected.loc[
                selected_dates.dt.year.between(start_year, end_year, inclusive="both")
            ].copy()
            rows.append(selected)
    if not rows:
        return pd.DataFrame(columns=["__row_id", *USECOLS, "PACIENTE_ID"])
    events = pd.concat(rows, ignore_index=True)
    return events


def diagnosis_list(row: pd.Series) -> list[str]:
    codes: list[str] = []
    for col in DIAGNOSIS_COLS:
        code = clean_code(row.get(col))
        if code:
            codes.append(code)
    return codes


def unique_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            out.append(value)
    return out


def reconstruct_odyssey_cases(
    events: pd.DataFrame,
    original_codes: set[str],
    hospital_names: dict[str, str],
) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame()

    events = events.copy()
    events["FECHA_INGRESO_DT"] = parse_date(events["FECHA_INGRESO"])
    events["FECHA_NACIMIENTO_DT"] = parse_date(events["FECHA_NACIMIENTO"])
    events["PESO_GRD_NUM"] = numeric_peso(events["IR_29301_PESO"])
    events["COD_HOSPITAL_CLEAN"] = events["COD_HOSPITAL"].map(clean_text)
    events["DIAG_LIST"] = events.apply(diagnosis_list, axis=1)

    records: list[dict[str, object]] = []
    sorted_events = events.sort_values(
        ["PACIENTE_ID", "FECHA_INGRESO_DT", "__row_id"], na_position="last"
    )
    for patient_id, patient_events in sorted_events.groupby("PACIENTE_ID", sort=False):
        patient_events = patient_events.reset_index(drop=True)
        if len(patient_events) < 2:
            continue
        first_date = patient_events.loc[0, "FECHA_INGRESO_DT"]
        prior_diag_lists: list[list[str]] = []
        prior_weights: list[float] = []

        for idx, row in patient_events.iterrows():
            current_epofs = unique_preserve_order(
                code for code in row["DIAG_LIST"] if code in original_codes
            )
            if idx > 0 and current_epofs:
                previous_codes = [code for prior in prior_diag_lists for code in prior]
                inespecificos = [code for code in previous_codes if is_inespecifico(code)]
                diagnosis_date = row["FECHA_INGRESO_DT"]
                birth_date = row["FECHA_NACIMIENTO_DT"]
                days = (
                    int((diagnosis_date - first_date).days)
                    if pd.notna(diagnosis_date) and pd.notna(first_date)
                    else np.nan
                )
                age = (
                    float((diagnosis_date - birth_date).days / 365.25)
                    if pd.notna(diagnosis_date) and pd.notna(birth_date)
                    else np.nan
                )
                previous_weight_sum = float(np.nansum(prior_weights)) if prior_weights else np.nan
                for epof in current_epofs:
                    records.append(
                        {
                            "epof_codigo": epof,
                            "paciente_id": patient_id,
                            "eventos_previos": idx,
                            "edad_al_diagnostico": age,
                            "tiempo_hasta_diagnostico_dias": days,
                            "tiempo_hasta_diagnostico_meses": days / 30.44
                            if pd.notna(days)
                            else np.nan,
                            "fecha_primer_evento": first_date,
                            "fecha_diagnostico_epof": diagnosis_date,
                            "num_diagnosticos_previos": len(previous_codes),
                            "num_diagnosticos_inespecificos": len(inespecificos),
                            "porcentaje_inespecificos": pct(
                                len(inespecificos), len(previous_codes)
                            ),
                            "diagnosticos_previos": "; ".join(previous_codes),
                            "diagnosticos_inespecificos_previos": "; ".join(inespecificos),
                            "sexo": clean_text(row.get("SEXO")),
                            "fecha_nacimiento": row.get("FECHA_NACIMIENTO"),
                            "cod_hospital": clean_text(row.get("COD_HOSPITAL")),
                            "nombre_hospital": hospital_names.get(
                                clean_text(row.get("COD_HOSPITAL")), ""
                            ),
                            "servicio_salud": clean_text(row.get("SERVICIO_SALUD")),
                            "peso_grd": row["PESO_GRD_NUM"],
                            "peso_grd_previos_total": previous_weight_sum,
                            "ir_29301_cod_grd": clean_text(row.get("IR_29301_COD_GRD")),
                            "tipo_ingreso": clean_text(row.get("TIPO_INGRESO")),
                            "tipoalta": clean_text(row.get("TIPOALTA")),
                            "ind": clean_text(row.get("IND")),
                            "ir_29301_severidad": clean_text(row.get("IR_29301_SEVERIDAD")),
                            "ir_29301_mortalidad": clean_text(row.get("IR_29301_MORTALIDAD")),
                        }
                    )

            prior_diag_lists.append(row["DIAG_LIST"])
            prior_weights.append(row["PESO_GRD_NUM"])

    cases = pd.DataFrame(records)
    if not cases.empty:
        cases["caso_numero"] = cases.groupby("epof_codigo").cumcount() + 1
        first_cols = ["epof_codigo", "caso_numero"]
        cases = cases[first_cols + [col for col in cases.columns if col not in first_cols]]
    return cases


def summarize_metrics(cases: pd.DataFrame) -> pd.DataFrame:
    if cases.empty:
        return pd.DataFrame()

    numeric_cols = [
        "eventos_previos",
        "edad_al_diagnostico",
        "tiempo_hasta_diagnostico_dias",
        "tiempo_hasta_diagnostico_meses",
        "num_diagnosticos_previos",
        "num_diagnosticos_inespecificos",
        "porcentaje_inespecificos",
        "peso_grd",
        "peso_grd_previos_total",
    ]
    df = cases.copy()
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    rows: list[dict[str, object]] = []
    for epof, sub in df.groupby("epof_codigo", sort=False):
        total_diag = sub["num_diagnosticos_previos"].sum(skipna=True)
        total_inesp = sub["num_diagnosticos_inespecificos"].sum(skipna=True)
        prom_eventos = sub["eventos_previos"].mean()
        prom_tiempo = sub["tiempo_hasta_diagnostico_dias"].mean()
        p_inesp = (total_inesp / total_diag) if total_diag else 0.0
        indice_eventos = min((prom_eventos or 0.0) / 10.0, 1.0)
        indice_tiempo = min((prom_tiempo or 0.0) / 1825.0, 1.0)
        indice_odisea = (0.4 * indice_eventos + 0.4 * indice_tiempo + 0.2 * p_inesp) * 100.0

        costo_total_previo = sub["peso_grd_previos_total"].sum(skipna=True)
        total_tiempo = sub["tiempo_hasta_diagnostico_dias"].sum(skipna=True)
        sexo_counts = Counter(clean_text(x) for x in sub["sexo"].tolist() if clean_text(x))
        hospital_counts = Counter(
            clean_text(x) for x in sub["nombre_hospital"].tolist() if clean_text(x)
        )
        servicio_counts = Counter(
            clean_text(x) for x in sub["servicio_salud"].tolist() if clean_text(x)
        )

        rows.append(
            {
                "epof_codigo": epof,
                "total_casos": len(sub),
                "pacientes_unicos": sub["paciente_id"].map(clean_text).nunique(),
                "eventos_previos_promedio": prom_eventos,
                "eventos_previos_mediana": sub["eventos_previos"].median(),
                "eventos_previos_minimo": sub["eventos_previos"].min(),
                "eventos_previos_maximo": sub["eventos_previos"].max(),
                "eventos_previos_desviacion": sub["eventos_previos"].std(),
                "edad_promedio_diagnostico": sub["edad_al_diagnostico"].mean(),
                "edad_mediana_diagnostico": sub["edad_al_diagnostico"].median(),
                "edad_minima_diagnostico": sub["edad_al_diagnostico"].min(),
                "edad_maxima_diagnostico": sub["edad_al_diagnostico"].max(),
                "edad_desviacion_diagnostico": sub["edad_al_diagnostico"].std(),
                "tiempo_promedio_diagnostico_dias": prom_tiempo,
                "tiempo_mediana_diagnostico_dias": sub[
                    "tiempo_hasta_diagnostico_dias"
                ].median(),
                "tiempo_minimo_diagnostico_dias": sub[
                    "tiempo_hasta_diagnostico_dias"
                ].min(),
                "tiempo_maximo_diagnostico_dias": sub[
                    "tiempo_hasta_diagnostico_dias"
                ].max(),
                "tiempo_desviacion_diagnostico_dias": sub[
                    "tiempo_hasta_diagnostico_dias"
                ].std(),
                "num_diagnosticos_previos_promedio": sub[
                    "num_diagnosticos_previos"
                ].mean(),
                "num_diagnosticos_previos_mediana": sub[
                    "num_diagnosticos_previos"
                ].median(),
                "num_diagnosticos_inespecificos_promedio": sub[
                    "num_diagnosticos_inespecificos"
                ].mean(),
                "porcentaje_diagnosticos_inespecificos": p_inesp * 100.0,
                "porcentaje_inespecificos_promedio": sub[
                    "porcentaje_inespecificos"
                ].mean(),
                "peso_grd_promedio": sub["peso_grd"].mean(),
                "peso_grd_mediana": sub["peso_grd"].median(),
                "costo_total_previo_sistema": costo_total_previo,
                "costo_promedio_previo_paciente": sub["peso_grd_previos_total"].mean(),
                "costo_total_sistema_completo": costo_total_previo
                + sub["peso_grd"].sum(skipna=True),
                "eficiencia_gasto": (costo_total_previo / total_tiempo)
                if total_tiempo
                else np.nan,
                "casos_con_3_o_mas_eventos": int((sub["eventos_previos"] >= 3).sum()),
                "casos_con_5_o_mas_eventos": int((sub["eventos_previos"] >= 5).sum()),
                "indice_eventos": indice_eventos * 100.0,
                "indice_tiempo": indice_tiempo * 100.0,
                "indice_inespecificidad": p_inesp * 100.0,
                "indice_odisea": indice_odisea,
                "distribucion_sexo": json.dumps(dict(sexo_counts), ensure_ascii=False),
                "top_hospitales": json.dumps(
                    dict(hospital_counts.most_common(3)), ensure_ascii=False
                ),
                "top_servicios_salud": json.dumps(
                    dict(servicio_counts.most_common(3)), ensure_ascii=False
                ),
            }
        )
    metrics = pd.DataFrame(rows).sort_values("indice_odisea", ascending=False)
    return metrics.round(4)


def write_scenario_cases_and_metrics(
    cases: pd.DataFrame,
    code_sets: dict[str, set[str]],
    out_dir: Path,
) -> dict[str, dict[str, int]]:
    summaries: dict[str, dict[str, int]] = {}
    for scenario, codes in code_sets.items():
        scenario_cases = cases[cases["epof_codigo"].isin(codes)].copy() if not cases.empty else cases
        scenario_cases.to_csv(
            out_dir / f"epof_casos_odisea_detallados_{scenario}.csv",
            index=False,
            encoding="utf-8",
        )
        metrics = summarize_metrics(scenario_cases)
        metrics.to_csv(
            out_dir / f"metricas_odiseas_diagnosticas_con_costos_{scenario}.csv",
            index=False,
            encoding="utf-8",
        )
        summaries[scenario] = {
            "casos_odisea": int(len(scenario_cases)),
            "pacientes_odisea": int(scenario_cases["paciente_id"].nunique())
            if not scenario_cases.empty
            else 0,
            "epof_con_odisea": int(scenario_cases["epof_codigo"].nunique())
            if not scenario_cases.empty
            else 0,
        }
    return summaries


def read_existing_case_summaries(
    code_sets: dict[str, set[str]], out_dir: Path
) -> dict[str, dict[str, int]]:
    summaries: dict[str, dict[str, int]] = {}
    for scenario in code_sets:
        path = out_dir / f"epof_casos_odisea_detallados_{scenario}.csv"
        if not path.exists():
            summaries[scenario] = {
                "casos_odisea": 0,
                "pacientes_odisea": 0,
                "epof_con_odisea": 0,
            }
            continue
        cases = pd.read_csv(path, usecols=["epof_codigo", "paciente_id"], dtype=str)
        summaries[scenario] = {
            "casos_odisea": int(len(cases)),
            "pacientes_odisea": int(cases["paciente_id"].nunique()),
            "epof_con_odisea": int(cases["epof_codigo"].nunique()),
        }
    return summaries


def write_impact_summary(
    period_df: pd.DataFrame,
    case_summaries: dict[str, dict[str, int]],
    code_sets: dict[str, set[str]],
    out_dir: Path,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    main_periods = period_df[period_df["periodo"].eq("2019_2024")]
    for _, row in main_periods.iterrows():
        scenario = str(row["escenario_catalogo"])
        case_summary = case_summaries.get(scenario, {})
        total_events = float(row["eventos_grd_total"])
        principal_events = float(row["eventos_epof_principal"])
        rows.append(
            {
                "fuente_canonica": "grd_historico_2019_2024.csv",
                "periodo": row["periodo"],
                "escenario_catalogo": scenario,
                "codigos_catalogo": len(code_sets[scenario]),
                "eventos_grd_total": int(row["eventos_grd_total"]),
                "pacientes_grd_total": int(row["pacientes_grd_total"]),
                "hospitales_grd_total": int(row["hospitales_grd_total"]),
                "eventos_epof_principal": int(row["eventos_epof_principal"]),
                "pacientes_epof_principal": int(row["pacientes_epof_principal"]),
                "eventos_epof_cualquier_diagnostico": int(
                    row["eventos_epof_cualquier_diagnostico"]
                ),
                "pacientes_epof_cualquier_diagnostico": int(
                    row["pacientes_epof_cualquier_diagnostico"]
                ),
                "casos_odisea": case_summary.get("casos_odisea", 0),
                "pacientes_odisea": case_summary.get("pacientes_odisea", 0),
                "epof_con_odisea": case_summary.get("epof_con_odisea", 0),
                "porcentaje_eventos_epof_principal_sobre_total": pct(
                    principal_events, total_events
                ),
                "casos_odisea_por_1000_eventos_grd": (case_summary.get("casos_odisea", 0) / total_events * 1000.0)
                if total_events
                else np.nan,
            }
        )
    impact = pd.DataFrame(rows)
    impact.to_csv(out_dir / "impacto_metricas_nacional_2019_2024.csv", index=False, encoding="utf-8")
    return impact


def write_readme(
    out_dir: Path,
    period_df: pd.DataFrame,
    case_summaries: dict[str, dict[str, int]],
    code_sets: dict[str, set[str]],
    year_quality: dict[str, int],
) -> None:
    p_2024 = period_df[
        (period_df["periodo"].eq("2019_2024"))
        & (period_df["escenario_catalogo"].eq("catalogo_original"))
    ].iloc[0]
    p_2023 = period_df[
        (period_df["periodo"].eq("2019_2023"))
        & (period_df["escenario_catalogo"].eq("catalogo_original"))
    ].iloc[0]
    lines = [
        "# Pipeline canonico GRD historico 2019-2024",
        "",
        "Fuente canonica: `grd_historico_2019_2024.csv`.",
        "",
        "Este directorio no reemplaza los archivos usados por el manuscrito actual. Contiene un reproceso aislado para comparar y actualizar el analisis despues de la revision metodologica.",
        "",
        "## Chequeos de denominador",
        "",
        f"- Registros totales en el archivo canonico: {year_quality['registros_archivo_total']:,}.",
        f"- Registros con fecha de ingreso dentro de 2019-2024: {year_quality['registros_en_periodo_analitico']:,}.",
        f"- Registros fuera de 2019-2024 o sin anio parseable: {year_quality['registros_fuera_periodo_analitico']:,}.",
        f"- Eventos GRD totales 2019-2023 en el archivo canonico: {int(p_2023['eventos_grd_total']):,}.",
        f"- Eventos proxy por capitulos/codigos amplios 2019-2023: {int(p_2023['eventos_proxy_capitulos']):,}.",
        f"- Eventos GRD totales 2019-2024 en el archivo canonico: {int(p_2024['eventos_grd_total']):,}.",
        f"- Eventos proxy por capitulos/codigos amplios 2019-2024: {int(p_2024['eventos_proxy_capitulos']):,}.",
        "",
        "## Escenarios de catalogo",
        "",
    ]
    for scenario, codes in code_sets.items():
        summary = case_summaries.get(scenario, {})
        lines.append(
            f"- `{scenario}`: {len(codes):,} codigos; {summary.get('casos_odisea', 0):,} casos de odisea; {summary.get('pacientes_odisea', 0):,} pacientes con odisea."
        )
    lines.extend(
        [
            "",
            "## Archivos principales",
            "",
            "- `resumen_nacional_periodos.csv`",
            "- `resumen_nacional_por_anio.csv`",
            "- `impacto_metricas_nacional_2019_2024.csv`",
            "- `epof_casos_odisea_detallados_<escenario>.csv`",
            "- `metricas_odiseas_diagnosticas_con_costos_<escenario>.csv`",
            "- `eventos_epof_principal_por_codigo_<escenario>_<periodo>.csv`",
            "",
        ]
    )
    (out_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recalcula el pipeline EPoF/GRD desde grd_historico_2019_2024.csv con Polars."
    )
    parser.add_argument("--grd", default=str(DEFAULT_GRD))
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--hospitals", default=str(DEFAULT_HOSPITALS))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    parser.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    parser.add_argument("--skip-cases", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    grd_path = Path(args.grd)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    code_sets, decisions = load_code_sets(Path(args.catalog), Path(args.decisions))
    decisions.to_csv(out_dir / "decisiones_por_codigo_usadas.csv", index=False, encoding="utf-8")

    print("Calculando denominadores nacionales...")
    period_df, _ = collect_period_denominators(grd_path, code_sets, out_dir)
    year_quality = collect_file_year_quality(grd_path, args.start_year, args.end_year)

    case_summaries = {scenario: {"casos_odisea": 0, "pacientes_odisea": 0, "epof_con_odisea": 0} for scenario in code_sets}
    if not args.skip_cases:
        print("Recolectando pacientes candidatos desde diagnostico principal del catalogo original...")
        candidate_patients = collect_candidate_patients(
            grd_path,
            code_sets["catalogo_original"],
            args.start_year,
            args.end_year,
        )
        pd.DataFrame({"paciente_id": sorted(candidate_patients)}).to_csv(
            out_dir / "pacientes_candidatos_catalogo_original.csv",
            index=False,
            encoding="utf-8",
        )
        print(f"Pacientes candidatos: {len(candidate_patients):,}")

        print("Leyendo trayectorias completas de pacientes candidatos...")
        patient_events = read_events_for_patients(
            grd_path,
            candidate_patients,
            args.start_year,
            args.end_year,
        )
        try:
            patient_events.to_parquet(
                out_dir / "eventos_pacientes_candidatos_catalogo_original.parquet"
            )
        except ImportError:
            patient_events.to_csv(
                out_dir / "eventos_pacientes_candidatos_catalogo_original.csv",
                index=False,
                encoding="utf-8",
            )
        print(f"Eventos de pacientes candidatos: {len(patient_events):,}")

        print("Reconstruyendo casos de odisea desde la fuente canonica...")
        hospital_names = load_hospital_names(Path(args.hospitals))
        cases = reconstruct_odyssey_cases(
            patient_events, code_sets["catalogo_original"], hospital_names
        )
        cases.to_csv(
            out_dir / "epof_casos_odisea_detallados_catalogo_original.csv",
            index=False,
            encoding="utf-8",
        )
        print(f"Casos de odisea catalogo original: {len(cases):,}")
        case_summaries = write_scenario_cases_and_metrics(cases, code_sets, out_dir)
    else:
        case_summaries = read_existing_case_summaries(code_sets, out_dir)

    impact = write_impact_summary(period_df, case_summaries, code_sets, out_dir)
    write_readme(out_dir, period_df, case_summaries, code_sets, year_quality)

    print(f"Resultados escritos en: {out_dir}")
    print(impact.to_string(index=False))


if __name__ == "__main__":
    main()
