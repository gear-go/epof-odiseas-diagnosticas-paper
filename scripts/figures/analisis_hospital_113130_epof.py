from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from textwrap import dedent, shorten, wrap

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
TARGET_HOSPITAL = "113130"
TARGET_NAME = "Hospital Dr. Exequiel González Cortés (Santiago, San Miguel)"
EVENTS_FILE = ROOT / "events_with_rare_disease_chapters3.csv"
ODYSSEY_FILE = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_CATALOG_FILE = (
    ROOT
    / "Semana_I_2025"
    / "CIE_10_ER"
    / "homologacion_orphanet_final_20250702_075313_con_orpha.csv"
)
CATALOG_FILE = DEFAULT_CATALOG_FILE
HOSPITALS_FILE = ROOT / "Hospitales.csv"
OUT = ROOT / "outputs" / "hospital_113130_epof"
ANALYSIS_LABEL = "catalogo_original"


DISPLAY_NAME_OVERRIDES = {
    "D69.0": "Púrpura de Henoch-Schönlein / vasculitis IgA",
    "D69.3": "Síndrome de Evans (+1 mapeo)",
    "D76.1": "Linfohistiocitosis hemofagocítica",
    "E84.9": "Fibrosis quística",
}


EVENT_USECOLS = [
    "COD_HOSPITAL",
    "CIP_ENCRIPTADO",
    "FECHA_INGRESO",
    "FECHAALTA",
    "DIAGNOSTICO1",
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


def pct(num: float, den: float) -> float:
    return (num / den * 100) if den else 0.0


def per_1000(num: float, den: float) -> float:
    return (num / den * 1000) if den else 0.0


def parse_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")


def is_inespecifico(code: str) -> bool:
    code = str(code)
    return code in INESPECIFICOS or code.startswith("R")


def load_catalog() -> tuple[set[str], pd.DataFrame, dict[str, str]]:
    catalog = pd.read_csv(CATALOG_FILE)
    catalog["CIE10_Colombia"] = catalog["CIE10_Colombia"].astype(str).str.strip()
    epof_codes = set(catalog["CIE10_Colombia"].dropna())

    labels = {}
    for code, sub in catalog.groupby("CIE10_Colombia"):
        if code in DISPLAY_NAME_OVERRIDES:
            labels[code] = DISPLAY_NAME_OVERRIDES[code]
            continue
        names = [
            str(x).strip()
            for x in sub["Nombre_Colombia"].dropna().unique().tolist()
            if str(x).strip() and not str(x).strip().upper().startswith("OBSOLETO")
        ]
        if not names:
            labels[code] = code
        elif len(names) == 1:
            labels[code] = names[0]
        else:
            labels[code] = f"{names[0]} (+{len(names) - 1} mapeos)"
    return epof_codes, catalog, labels


def load_hospital_names() -> dict[str, str]:
    hospitals = pd.read_csv(
        HOSPITALS_FILE,
        sep=r"\s*\|\s*",
        header=None,
        names=["cod_hospital", "nombre_hospital"],
        dtype=str,
        engine="python",
        encoding="utf-8",
    )
    hospitals["cod_hospital"] = hospitals["cod_hospital"].str.strip()
    hospitals["nombre_hospital"] = hospitals["nombre_hospital"].str.strip()
    return dict(zip(hospitals["cod_hospital"], hospitals["nombre_hospital"]))


def scan_raw_events(epof_codes: set[str], hospital_names: dict[str, str]):
    stats = defaultdict(
        lambda: {
            "total_eventos": 0,
            "pacientes": set(),
            "epof_eventos": 0,
            "epof_pacientes": set(),
            "peso_total": 0.0,
            "peso_n": 0,
            "epof_peso_total": 0.0,
            "epof_peso_n": 0,
        }
    )
    target_epof_patients: set[str] = set()
    target_total_year = Counter()
    target_epof_year = Counter()
    target_epof_codes = Counter()
    target_epof_rows = []

    for chunk in pd.read_csv(
        EVENTS_FILE,
        sep="|",
        usecols=EVENT_USECOLS,
        dtype=str,
        chunksize=250_000,
        encoding="utf-8",
    ):
        chunk["COD_HOSPITAL"] = chunk["COD_HOSPITAL"].astype(str).str.strip()
        chunk["DIAGNOSTICO1"] = chunk["DIAGNOSTICO1"].astype(str).str.strip()
        is_epof = chunk["DIAGNOSTICO1"].isin(epof_codes)
        dates = parse_date(chunk["FECHA_INGRESO"])
        years = dates.dt.year
        peso = pd.to_numeric(
            chunk["IR_29301_PESO"].str.replace(",", ".", regex=False),
            errors="coerce",
        )

        for hospital_code, idx in chunk.groupby("COD_HOSPITAL").groups.items():
            st = stats[hospital_code]
            idx = list(idx)
            st["total_eventos"] += len(idx)
            st["pacientes"].update(chunk.loc[idx, "CIP_ENCRIPTADO"].dropna().astype(str))
            p = peso.loc[idx]
            st["peso_total"] += float(p.sum(skipna=True))
            st["peso_n"] += int(p.notna().sum())

            ep_idx = is_epof.loc[idx]
            if ep_idx.any():
                ep_rows = ep_idx[ep_idx].index.tolist()
                st["epof_eventos"] += len(ep_rows)
                st["epof_pacientes"].update(
                    chunk.loc[ep_rows, "CIP_ENCRIPTADO"].dropna().astype(str)
                )
                ep = peso.loc[ep_rows]
                st["epof_peso_total"] += float(ep.sum(skipna=True))
                st["epof_peso_n"] += int(ep.notna().sum())

        is_target = chunk["COD_HOSPITAL"].eq(TARGET_HOSPITAL)
        if is_target.any():
            target_total_year.update(years.loc[is_target].dropna().astype(int).tolist())
            target_epof = is_target & is_epof
            target_epof_year.update(years.loc[target_epof].dropna().astype(int).tolist())
            target_epof_codes.update(chunk.loc[target_epof, "DIAGNOSTICO1"].dropna())
            target_epof_patients.update(
                chunk.loc[target_epof, "CIP_ENCRIPTADO"].dropna().astype(str)
            )
            if target_epof.any():
                rows = chunk.loc[target_epof].copy()
                rows["FECHA_INGRESO_DT"] = dates.loc[target_epof].values
                rows["IR_29301_PESO_NUM"] = peso.loc[target_epof].values
                target_epof_rows.append(rows)

    hospital_stats = []
    for code, st in stats.items():
        hospital_stats.append(
            {
                "cod_hospital": code,
                "nombre_hospital": hospital_names.get(code, ""),
                "total_eventos": st["total_eventos"],
                "pacientes_total": len(st["pacientes"]),
                "epof_eventos_principal": st["epof_eventos"],
                "epof_pacientes_principal": len(st["epof_pacientes"]),
                "pct_eventos_epof": pct(st["epof_eventos"], st["total_eventos"]),
                "peso_promedio_total": st["peso_total"] / st["peso_n"] if st["peso_n"] else np.nan,
                "peso_promedio_epof": (
                    st["epof_peso_total"] / st["epof_peso_n"] if st["epof_peso_n"] else np.nan
                ),
            }
        )

    hospital_stats_df = pd.DataFrame(hospital_stats)
    for col in [
        "total_eventos",
        "pacientes_total",
        "epof_eventos_principal",
        "epof_pacientes_principal",
        "pct_eventos_epof",
        "peso_promedio_epof",
    ]:
        hospital_stats_df[f"rank_{col}"] = hospital_stats_df[col].rank(
            ascending=False, method="min"
        )

    target_epof_events = (
        pd.concat(target_epof_rows, ignore_index=True) if target_epof_rows else pd.DataFrame()
    )
    return (
        hospital_stats_df,
        target_epof_patients,
        target_epof_events,
        target_total_year,
        target_epof_year,
        target_epof_codes,
    )


def load_patient_events(patient_ids: set[str]) -> pd.DataFrame:
    rows = []
    for chunk in pd.read_csv(
        EVENTS_FILE,
        sep="|",
        usecols=EVENT_USECOLS,
        dtype=str,
        chunksize=250_000,
        encoding="utf-8",
    ):
        mask = chunk["CIP_ENCRIPTADO"].astype(str).isin(patient_ids)
        if mask.any():
            rows.append(chunk.loc[mask].copy())
    if not rows:
        return pd.DataFrame(columns=EVENT_USECOLS)

    events = pd.concat(rows, ignore_index=True)
    events["COD_HOSPITAL"] = events["COD_HOSPITAL"].astype(str).str.strip()
    events["PACIENTE_ID"] = events["CIP_ENCRIPTADO"].astype(str)
    events["DIAGNOSTICO_PRINCIPAL"] = events["DIAGNOSTICO1"].astype(str).str.strip()
    events["FECHA_INGRESO_DT"] = parse_date(events["FECHA_INGRESO"])
    events["FECHAALTA_DT"] = parse_date(events["FECHAALTA"])
    events["PESO_NUM"] = pd.to_numeric(
        events["IR_29301_PESO"].str.replace(",", ".", regex=False),
        errors="coerce",
    )
    return events


def reconstruct_target_odyssey(
    patient_events: pd.DataFrame, epof_codes: set[str], hospital_names: dict[str, str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    broad_records = []
    first_records = []

    for patient_id, events in patient_events.sort_values(
        ["PACIENTE_ID", "FECHA_INGRESO_DT"]
    ).groupby("PACIENTE_ID", sort=False):
        events = events.sort_values("FECHA_INGRESO_DT", na_position="last").reset_index(drop=True)
        if len(events) < 2:
            continue

        seen_epof = set()
        for idx, row in events.iterrows():
            epof = row["DIAGNOSTICO_PRINCIPAL"]
            if epof in epof_codes and idx > 0 and row["COD_HOSPITAL"] == TARGET_HOSPITAL:
                previous = events.iloc[:idx]
                previous_codes = (
                    previous["DIAGNOSTICO_PRINCIPAL"].dropna().astype(str).str.strip().tolist()
                )
                inespecificos = [code for code in previous_codes if is_inespecifico(code)]
                diagnosis_date = row["FECHA_INGRESO_DT"]
                first_date = events.iloc[0]["FECHA_INGRESO_DT"]
                days = (
                    int((diagnosis_date - first_date).days)
                    if pd.notna(diagnosis_date) and pd.notna(first_date)
                    else np.nan
                )
                record = {
                    "epof_codigo": epof,
                    "paciente_id": patient_id,
                    "eventos_previos": idx,
                    "fecha_primer_evento": first_date,
                    "fecha_diagnostico_epof": diagnosis_date,
                    "tiempo_hasta_diagnostico_dias": days,
                    "diagnosticos_previos": "; ".join(previous_codes),
                    "diagnostico_puente": previous_codes[-1] if previous_codes else "",
                    "num_diagnosticos_previos": len(previous_codes),
                    "num_diagnosticos_inespecificos": len(inespecificos),
                    "porcentaje_inespecificos": pct(len(inespecificos), len(previous_codes)),
                    "cod_hospital": int(TARGET_HOSPITAL),
                    "nombre_hospital": hospital_names.get(TARGET_HOSPITAL, TARGET_NAME),
                    "peso_grd": row["PESO_NUM"],
                    "sexo": row.get("SEXO"),
                    "servicio_salud": row.get("SERVICIO_SALUD"),
                    "ind": row.get("IND"),
                }
                broad_records.append(record)
                if epof not in seen_epof:
                    first_records.append(record.copy())

            if epof in epof_codes:
                seen_epof.add(epof)

    broad = pd.DataFrame(broad_records)
    first = pd.DataFrame(first_records)
    return broad, first


def load_exported_odyssey(
    hospital_stats: pd.DataFrame, epof_codes: set[str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cases = pd.read_csv(ODYSSEY_FILE)
    cases["cod_hospital"] = cases["cod_hospital"].astype(str)
    cases["epof_codigo"] = cases["epof_codigo"].astype(str).str.strip()
    cases = cases[cases["epof_codigo"].isin(epof_codes)].copy()
    hospital_stats = hospital_stats.copy()
    hospital_stats["cod_hospital"] = hospital_stats["cod_hospital"].astype(str)
    cases["fecha_diagnostico_epof"] = pd.to_datetime(
        cases["fecha_diagnostico_epof"], errors="coerce"
    )
    cases["fecha_primer_evento"] = pd.to_datetime(cases["fecha_primer_evento"], errors="coerce")

    hospital = (
        cases.groupby(["cod_hospital", "nombre_hospital"], dropna=False)
        .agg(
            odisea_casos=("caso_numero", "count"),
            odisea_pacientes=("paciente_id", "nunique"),
            epof_unicos_odisea=("epof_codigo", "nunique"),
            eventos_previos_promedio=("eventos_previos", "mean"),
            eventos_previos_mediana=("eventos_previos", "median"),
            tiempo_promedio_dias=("tiempo_hasta_diagnostico_dias", "mean"),
            tiempo_mediana_dias=("tiempo_hasta_diagnostico_dias", "median"),
            peso_promedio_evento_epof=("peso_grd", "mean"),
            pct_inespecificos_promedio=("porcentaje_inespecificos", "mean"),
            casos_3mas_eventos=("eventos_previos", lambda s: int((s >= 3).sum())),
            casos_5mas_eventos=("eventos_previos", lambda s: int((s >= 5).sum())),
            casos_mas_1ano=("tiempo_hasta_diagnostico_dias", lambda s: int((s > 365).sum())),
        )
        .reset_index()
    )

    for col in [
        "odisea_casos",
        "odisea_pacientes",
        "epof_unicos_odisea",
        "eventos_previos_promedio",
        "tiempo_promedio_dias",
        "tiempo_mediana_dias",
        "casos_mas_1ano",
        "peso_promedio_evento_epof",
        "pct_inespecificos_promedio",
    ]:
        hospital[f"rank_{col}"] = hospital[col].rank(ascending=False, method="min")

    merged = hospital.merge(
        hospital_stats[["cod_hospital", "total_eventos"]],
        left_on="cod_hospital",
        right_on="cod_hospital",
        how="left",
    )
    merged["odisea_por_1000_eventos"] = merged["odisea_casos"] / merged["total_eventos"] * 1000
    merged["rank_odisea_por_1000_eventos"] = merged["odisea_por_1000_eventos"].rank(
        ascending=False, method="min"
    )
    return cases, merged


def summarize_codes(df: pd.DataFrame, labels: dict[str, str], top_n: int = 20) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    summary = (
        df.groupby("epof_codigo")
        .agg(
            casos=("epof_codigo", "count"),
            pacientes=("paciente_id", "nunique"),
            eventos_previos_promedio=("eventos_previos", "mean"),
            eventos_previos_mediana=("eventos_previos", "median"),
            tiempo_mediana_dias=("tiempo_hasta_diagnostico_dias", "median"),
            tiempo_promedio_dias=("tiempo_hasta_diagnostico_dias", "mean"),
            casos_mas_1ano=("tiempo_hasta_diagnostico_dias", lambda s: int((s > 365).sum())),
            peso_promedio=("peso_grd", "mean"),
        )
        .sort_values("casos", ascending=False)
        .head(top_n)
        .reset_index()
    )
    summary["nombre_catalogo"] = summary["epof_codigo"].map(labels).fillna(summary["epof_codigo"])
    return summary


def trajectory_tables(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    previous_counter = Counter()
    bridge_counter = Counter()
    pair_counter = Counter()
    sequence_counter = Counter()

    for _, row in df.iterrows():
        previous = [
            code.strip()
            for code in str(row.get("diagnosticos_previos", "")).split(";")
            if code.strip() and code.strip().lower() != "nan"
        ]
        previous_counter.update(previous)
        bridge = row.get("diagnostico_puente", "")
        if bridge:
            bridge_counter.update([bridge])
            pair_counter.update([f"{bridge} -> {row['epof_codigo']}"])
        if len(previous) >= 2:
            sequence_counter.update([f"{previous[-2]} -> {previous[-1]} -> {row['epof_codigo']}"])

    prev_df = pd.DataFrame(previous_counter.most_common(30), columns=["diagnostico_previo", "casos"])
    bridge_df = pd.DataFrame(pair_counter.most_common(30), columns=["trayectoria_puente_epof", "casos"])
    sequence_df = pd.DataFrame(sequence_counter.most_common(30), columns=["secuencia_2_pasos_epof", "casos"])
    return prev_df, bridge_df, sequence_df


def compact_label(text: object, width: int = 44, wrap_width: int | None = None) -> str:
    value = str(text).replace("\n", " ").strip()
    value = " ".join(value.split())
    if not value:
        return ""
    value = shorten(value, width=width, placeholder="...")
    if wrap_width:
        return "\n".join(wrap(value, width=wrap_width, break_long_words=False))
    return value


def disease_label(code: object, labels: dict[str, str], width: int = 58) -> str:
    code_text = str(code).strip()
    name = labels.get(code_text, code_text)
    return f"{code_text} - {compact_label(name, width=width)}"


def make_dashboard(
    hospital_position: pd.DataFrame,
    hospital_stats: pd.DataFrame,
    target_total_year: Counter,
    target_epof_year: Counter,
    broad: pd.DataFrame,
    first: pd.DataFrame,
    total_epof_codes: Counter,
    strict_top_codes: pd.DataFrame,
    labels: dict[str, str],
):
    plt.style.use("default")
    fig, axes = plt.subplots(
        2,
        2,
        figsize=(17, 11),
        gridspec_kw={"width_ratios": [1.18, 1.0], "height_ratios": [1.0, 1.05]},
    )
    fig.suptitle(
        "Hospital Dr. Exequiel González Cortés: carga de enfermedades raras y odiseas diagnósticas",
        fontsize=15,
        fontweight="bold",
    )

    fig.suptitle(
        "Hospital Dr. Exequiel Gonzalez Cortes: audited rare-disease burden and diagnostic odysseys",
        fontsize=16,
        fontweight="bold",
        x=0.01,
        ha="left",
        y=0.985,
    )
    fig.text(
        0.01,
        0.952,
        "Main analysis: audited RD catalogue (KEEP + MAP_TO_SPECIFIC_ORPHA); target hospital highlighted in orange.",
        ha="left",
        va="top",
        fontsize=10,
        color="#4d4d4d",
    )

    top = (
        hospital_position.sort_values("odisea_por_1000_eventos", ascending=False)
        .head(10)
        .sort_values("odisea_por_1000_eventos")
    )
    colors = ["#d95f02" if int(x) == int(TARGET_HOSPITAL) else "#4c78a8" for x in top["cod_hospital"]]
    hospital_labels = [
        f"{int(row.cod_hospital)} - {compact_label(str(row.nombre_hospital).split('(')[0], 36)}"
        for _, row in top.iterrows()
    ]
    y_top = np.arange(len(top))
    axes[0, 0].barh(y_top, top["odisea_por_1000_eventos"], color=colors)
    axes[0, 0].set_title(
        "A. Diagnostic-odyssey rate across hospitals\nTop 10 by cases per 1,000 discharges",
        loc="left",
        fontweight="bold",
        fontsize=11,
    )
    axes[0, 0].set_xlabel("Odyssey cases per 1,000 discharges")
    axes[0, 0].set_yticks(y_top)
    axes[0, 0].set_yticklabels(hospital_labels, fontsize=8)
    axes[0, 0].set_xlim(0, max(top["odisea_por_1000_eventos"]) * 1.15 if len(top) else 1)
    for i, value in enumerate(top["odisea_por_1000_eventos"]):
        axes[0, 0].text(value, i, f" {value:.1f}", va="center", fontsize=8)

    years = sorted(set(target_total_year) | set(target_epof_year) | set(broad["fecha_diagnostico_epof"].dt.year.dropna().astype(int).tolist()))
    total_series = [target_total_year.get(y, 0) for y in years]
    epof_series = [target_epof_year.get(y, 0) for y in years]
    odyssey_series = broad["fecha_diagnostico_epof"].dt.year.value_counts().reindex(years, fill_value=0).tolist()
    x = np.arange(len(years))
    axes[0, 1].bar(x - 0.25, epof_series, width=0.25, color="#59a14f", label="RD-coded primary dx")
    axes[0, 1].bar(x, odyssey_series, width=0.25, color="#e15759", label="Odisea amplia")
    axes[0, 1].plot(x + 0.25, total_series, color="#7f7f7f", marker="o", label="Egresos totales")
    axes[0, 1].set_title("Actividad del hospital por año")
    axes[0, 1].set_xticks(x)
    axes[0, 1].set_xticklabels(years)
    axes[0, 1].legend(fontsize=8)
    axes[0, 1].cla()
    ax_year = axes[0, 1]
    ax_total = ax_year.twinx()
    ax_total.plot(x, total_series, color="#6b6b6b", marker="o", linewidth=1.8, label="Total discharges")
    ax_year.bar(x - 0.18, epof_series, width=0.34, color="#59a14f", label="RD-coded primary dx")
    ax_year.bar(x + 0.18, odyssey_series, width=0.34, color="#e15759", label="Diagnostic odyssey")
    ax_year.set_title(
        "B. Annual activity at the target hospital\nRare-disease and odyssey counts use left axis; discharges use right axis",
        loc="left",
        fontweight="bold",
        fontsize=11,
    )
    ax_year.set_ylabel("Cases / events")
    ax_total.set_ylabel("Total discharges")
    ax_year.set_ylim(0, max(max(epof_series, default=0), max(odyssey_series, default=0)) * 1.25 or 1)
    ax_total.set_ylim(0, max(total_series) * 1.18 if total_series else 1)
    ax_year.set_xticks(x)
    ax_year.set_xticklabels(years)
    handles_1, labels_1 = ax_year.get_legend_handles_labels()
    handles_2, labels_2 = ax_total.get_legend_handles_labels()
    ax_year.legend(handles_1 + handles_2, labels_1 + labels_2, fontsize=8, loc="upper left")

    top_events = pd.DataFrame(total_epof_codes.most_common(10), columns=["epof_codigo", "eventos"])
    strict_counts = strict_top_codes[["epof_codigo", "casos"]].rename(columns={"casos": "primera_epof"})
    comparison = top_events.merge(strict_counts, on="epof_codigo", how="left").fillna(0)
    y = np.arange(len(comparison))
    axes[1, 0].barh(y + 0.18, comparison["eventos"], height=0.35, color="#76b7b2", label="Eventos con código RD")
    axes[1, 0].barh(y - 0.18, comparison["primera_epof"], height=0.35, color="#f28e2b", label="Primera RD tardía")
    axes[1, 0].set_yticks(y)
    axes[1, 0].set_yticklabels(comparison["epof_codigo"])
    axes[1, 0].invert_yaxis()
    axes[1, 0].set_title("Códigos RD principales del hospital")
    axes[1, 0].legend(fontsize=8)

    axes[1, 0].cla()
    axes[1, 0].barh(y + 0.18, comparison["eventos"], height=0.35, color="#76b7b2", label="Primary-diagnosis events")
    axes[1, 0].barh(y - 0.18, comparison["primera_epof"], height=0.35, color="#f28e2b", label="Strict late-first RD")
    axes[1, 0].set_yticks(y)
    axes[1, 0].set_yticklabels(
        [disease_label(code, labels, width=48) for code in comparison["epof_codigo"]],
        fontsize=8,
    )
    axes[1, 0].invert_yaxis()
    axes[1, 0].set_title(
        "C. Leading audited rare-disease diagnoses\nICD-10 and Spanish catalogue names shown",
        loc="left",
        fontweight="bold",
        fontsize=11,
    )
    axes[1, 0].set_xlabel("Events / cases")
    axes[1, 0].legend(fontsize=8)

    buckets = pd.cut(
        first["tiempo_hasta_diagnostico_dias"],
        bins=[-1, 30, 90, 180, 365, 730, 2000],
        labels=["<=30d", "31-90d", "91-180d", "181-365d", "1-2y", ">2y"],
    )
    bucket_counts = buckets.value_counts().reindex(buckets.cat.categories, fill_value=0)
    axes[1, 1].bar(bucket_counts.index.astype(str), bucket_counts.values, color="#b07aa1")
    axes[1, 1].set_title("Tiempo hasta primera RD tardía")
    axes[1, 1].set_ylabel("Casos")
    axes[1, 1].tick_params(axis="x", rotation=30)

    axes[1, 1].cla()
    axes[1, 1].bar(bucket_counts.index.astype(str), bucket_counts.values, color="#b07aa1")
    axes[1, 1].set_title(
        "D. Time to first late RD coding\nInterval from first prior admission to rare-disease coding",
        loc="left",
        fontweight="bold",
        fontsize=11,
    )
    axes[1, 1].set_ylabel("Cases")
    axes[1, 1].tick_params(axis="x", rotation=30)

    for ax in axes.flat:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", alpha=0.25)
    ax_total.spines["top"].set_visible(False)
    ax_total.grid(False)

    fig.tight_layout(rect=[0, 0, 1, 0.91], h_pad=3.0, w_pad=2.6)
    path = OUT / "dashboard_posicion_epof_113130.png"
    pdf_path = OUT / "dashboard_posicion_epof_113130.pdf"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    return path


def make_scatter(hospital_position: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10, 7))
    x = hospital_position["epof_eventos_principal"]
    y = hospital_position["odisea_casos"]
    sizes = np.clip(hospital_position["odisea_por_1000_eventos"] * 8, 25, 450)
    ax.scatter(x, y, s=sizes, color="#4c78a8", alpha=0.55, edgecolor="white", linewidth=0.6)
    target = hospital_position[hospital_position["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]
    ax.scatter(
        [target["epof_eventos_principal"]],
        [target["odisea_casos"]],
        s=500,
        color="#d95f02",
        edgecolor="black",
        linewidth=1.0,
        label=TARGET_HOSPITAL,
    )
    ax.annotate(
        "113130 Exequiel",
        (target["epof_eventos_principal"], target["odisea_casos"]),
        xytext=(12, 12),
        textcoords="offset points",
        fontsize=10,
        fontweight="bold",
    )
    ax.set_title("Posición frente a otros hospitales")
    ax.set_xlabel("RD-coded primary-diagnosis events")
    ax.set_ylabel("Casos de odisea tipo notebook")
    ax.grid(alpha=0.25)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    path = OUT / "scatter_posicion_hospitales_113130.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path


def make_heatmap(first: pd.DataFrame):
    if first.empty:
        return None
    top_epof = first["epof_codigo"].value_counts().head(12).index
    top_bridge = first["diagnostico_puente"].value_counts().head(12).index
    filtered = first[first["epof_codigo"].isin(top_epof) & first["diagnostico_puente"].isin(top_bridge)]
    table = pd.crosstab(filtered["diagnostico_puente"], filtered["epof_codigo"])
    if table.empty:
        return None

    fig, ax = plt.subplots(figsize=(11, 7))
    im = ax.imshow(table.values, cmap="YlGnBu")
    ax.set_xticks(np.arange(table.shape[1]))
    ax.set_xticklabels(table.columns, rotation=45, ha="right")
    ax.set_yticks(np.arange(table.shape[0]))
    ax.set_yticklabels(table.index)
    ax.set_title("Diagnóstico puente antes de primera RD tardía")
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            value = table.values[i, j]
            if value:
                ax.text(j, i, str(value), ha="center", va="center", color="black", fontsize=8)
    fig.colorbar(im, ax=ax, label="Casos")
    fig.tight_layout()
    path = OUT / "heatmap_trayectorias_puente_113130.png"
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return path


def make_scatter(hospital_position: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(11.5, 8))
    x = hospital_position["epof_eventos_principal"].astype(float)
    y = hospital_position["odisea_casos"].astype(float)
    plot_x = x + 1
    plot_y = y + 1
    discharges = hospital_position["total_eventos"].fillna(0).astype(float)
    max_discharges = float(discharges.max()) if len(discharges) else 1.0
    sizes = np.clip(discharges / max_discharges * 850, 45, 850)

    ax.scatter(
        plot_x,
        plot_y,
        s=sizes,
        color="#4c78a8",
        alpha=0.58,
        edgecolor="white",
        linewidth=0.7,
        label="Other hospitals",
    )
    target = hospital_position[hospital_position["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]
    ax.scatter(
        [target["epof_eventos_principal"] + 1],
        [target["odisea_casos"] + 1],
        s=float(sizes.loc[target.name]),
        color="#d95f02",
        edgecolor="black",
        linewidth=1.1,
        label="Hospital 113130",
        zorder=4,
    )
    ax.annotate(
        "113130 Exequiel",
        (target["epof_eventos_principal"] + 1, target["odisea_casos"] + 1),
        xytext=(14, 14),
        textcoords="offset points",
        fontsize=10,
        fontweight="bold",
        zorder=5,
    )

    median_x = float(x.median() + 1)
    median_y = float(y.median() + 1)
    ax.axvline(median_x, color="#8f8f8f", linestyle="--", linewidth=1.0, alpha=0.8)
    ax.axhline(median_y, color="#8f8f8f", linestyle="--", linewidth=1.0, alpha=0.8)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title(
        "Hospital position among national centers",
        loc="left",
        fontweight="bold",
        fontsize=15,
        pad=24,
    )
    ax.text(
        0,
        1.015,
        "Each point is a hospital. X-axis shows audited RD-coded primary-diagnosis events; Y-axis shows audited diagnostic-odyssey cases. Marker area is scaled by total discharges.",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=9,
        color="#4d4d4d",
    )
    ax.set_xlabel("Audited RD-coded primary-diagnosis events + 1 (log scale)")
    ax.set_ylabel("Audited diagnostic-odyssey cases + 1 (log scale)")
    ax.legend(loc="upper left", fontsize=9, frameon=True)
    ax.grid(alpha=0.25, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    path = OUT / "scatter_posicion_hospitales_113130.png"
    pdf_path = OUT / "scatter_posicion_hospitales_113130.pdf"
    fig.savefig(path, dpi=240, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    return path


def make_heatmap(first: pd.DataFrame, labels: dict[str, str] | None = None):
    if first.empty:
        return None
    label_map = labels or {}
    top_epof = first["epof_codigo"].value_counts().head(10).index
    top_bridge = first["diagnostico_puente"].value_counts().head(10).index
    filtered = first[first["epof_codigo"].isin(top_epof) & first["diagnostico_puente"].isin(top_bridge)]
    table = pd.crosstab(filtered["diagnostico_puente"], filtered["epof_codigo"])
    if table.empty:
        return None

    fig, ax = plt.subplots(figsize=(12.5, 8))
    im = ax.imshow(table.values, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(np.arange(table.shape[1]))
    ax.set_xticklabels(
        [disease_label(code, label_map, width=34) for code in table.columns],
        rotation=35,
        ha="right",
        fontsize=8,
    )
    ax.set_yticks(np.arange(table.shape[0]))
    ax.set_yticklabels(table.index, fontsize=9)
    ax.set_title(
        "Bridge diagnosis immediately before strict late-first RD coding",
        loc="left",
        fontweight="bold",
        fontsize=15,
        pad=24,
    )
    ax.text(
        0,
        1.015,
        "Rows are the last non-RD diagnosis before the audited RD-coded diagnosis; columns are audited rare-disease codes. Cells show strict late-first RD cases at Hospital 113130.",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=9,
        color="#4d4d4d",
    )
    ax.set_xlabel("Audited RD-coded diagnosis")
    ax.set_ylabel("Bridge diagnosis code")
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            value = int(table.values[i, j])
            if value:
                text_color = "white" if value >= max(3, table.values.max() * 0.45) else "black"
                ax.text(j, i, str(value), ha="center", va="center", color=text_color, fontsize=8)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    cbar.set_label("Strict late-first RD cases")
    fig.tight_layout()
    path = OUT / "heatmap_trayectorias_puente_113130.png"
    pdf_path = OUT / "heatmap_trayectorias_puente_113130.pdf"
    fig.savefig(path, dpi=240, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    return path


def write_report(
    summary: dict,
    hospital_position: pd.DataFrame,
    hospital_stats: pd.DataFrame,
    target_total_epof: pd.DataFrame,
    broad: pd.DataFrame,
    first: pd.DataFrame,
    top_total_codes: pd.DataFrame,
    top_broad_codes: pd.DataFrame,
    top_first_codes: pd.DataFrame,
    previous_df: pd.DataFrame,
    bridge_df: pd.DataFrame,
    pediatric_compare: pd.DataFrame,
    dashboard_path: Path,
    scatter_path: Path,
    heatmap_path: Path | None,
):
    target_pos = hospital_position[hospital_position["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]
    target_raw = hospital_stats[hospital_stats["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]

    national_cases = summary["national_cases"]
    national_patients = summary["national_patients"]
    national_median_time = summary["national_median_time"]
    national_mean_events = summary["national_mean_events"]

    def table_md(df: pd.DataFrame, cols: list[str], n: int = 10) -> str:
        if df.empty:
            return "_Sin datos._"
        return df[cols].head(n).to_markdown(index=False)

    top_total = table_md(
        top_total_codes,
        ["epof_codigo", "eventos", "pacientes"],
        12,
    )
    top_first = table_md(
        top_first_codes,
        [
            "epof_codigo",
            "casos",
            "pacientes",
            "tiempo_mediana_dias",
            "eventos_previos_promedio",
        ],
        12,
    )
    top_broad = table_md(
        top_broad_codes,
        ["epof_codigo", "casos", "pacientes", "tiempo_mediana_dias", "eventos_previos_promedio"],
        10,
    )
    pediatric = table_md(
        pediatric_compare,
        [
            "cod_hospital",
            "nombre_hospital",
            "epof_eventos_principal",
            "epof_pacientes_principal",
            "odisea_casos",
            "odisea_por_1000_eventos",
            "tiempo_mediana_dias",
        ],
        10,
    )
    previous = table_md(previous_df, ["diagnostico_previo", "casos"], 15)
    bridge = table_md(bridge_df, ["trayectoria_puente_epof", "casos"], 15)

    report = dedent(
        f"""
        # Análisis de enfermedades raras y trayectorias diagnósticas

        **Hospital:** {TARGET_HOSPITAL} | {TARGET_NAME}
        **Escenario:** {ANALYSIS_LABEL}

        ## Lectura ejecutiva

        - El hospital concentra **{int(target_raw.epof_eventos_principal):,} eventos con código RD como diagnóstico principal** en **{int(target_raw.epof_pacientes_principal):,} pacientes**. Esto equivale a **{target_raw.pct_eventos_epof:.1f}%** de sus egresos registrados y lo ubica en el **ranking {int(target_raw.rank_pct_eventos_epof)}/68 por proporción RD** y **{int(target_raw.rank_epof_eventos_principal)}/68 por volumen absoluto**.
        - En el corte auditado equivalente al notebook hay **{int(target_pos.odisea_casos):,} casos de odisea** asociados al hospital, **ranking {int(target_pos.rank_odisea_casos)}/68** por volumen. Normalizado por tamaño, son **{target_pos.odisea_por_1000_eventos:.1f} casos por 1.000 egresos**, **ranking {int(target_pos.rank_odisea_por_1000_eventos)}/68**.
        - Al reconstruir el corte del hospital con fechas corregidas, aparecen **{len(broad):,} episodios tipo notebook** y **{len(first):,} episodios estrictos de primera RD tardía** en **{first.paciente_id.nunique():,} pacientes**. Esta segunda cifra es mejor para hablar de odisea diagnóstica propiamente tal; la primera mide carga de trayectorias/reingresos posteriores.
        - En los episodios estrictos, la mediana hasta primera RD tardía es **{first.tiempo_hasta_diagnostico_dias.median():.0f} días** y **{int((first.tiempo_hasta_diagnostico_dias > 365).sum()):,} casos** superan un año. La mediana nacional filtrada por este catálogo es **{national_median_time:.0f} días**.
        - La posición del hospital es distinta según la pregunta: no es el mayor volumen nacional, pero sí es un **centro de alta concentración relativa de RD y odiseas por egreso**, comparable con otros hospitales pediátricos de Santiago.

        ## Figuras

        **Dashboard: audited rare-disease burden and diagnostic odysseys.** Four-panel summary of the target hospital position, annual activity, leading audited RD diagnoses and time-to-diagnosis distribution.

        **Hospital position among national centers.** Each point is a hospital; axes compare audited RD-coded primary-diagnosis events and audited diagnostic-odyssey cases, while marker area is scaled by total discharges.

        **Bridge diagnosis immediately before strict late-first RD.** Rows show the last diagnosis before the audited rare-disease code; columns show audited RD diagnoses; cells count strict late-first RD cases.

        ![Dashboard: audited rare-disease burden and diagnostic odysseys](dashboard_posicion_epof_113130.png)

        ![Hospital position among national centers](scatter_posicion_hospitales_113130.png)
        """
    ).strip()

    if heatmap_path:
        report += "\n\n![Bridge diagnosis immediately before strict late-first RD](heatmap_trayectorias_puente_113130.png)\n"

    report += dedent(
        f"""

        ## Métricas principales

        | Métrica | Valor |
        |---|---:|
        | Egresos/eventos totales del hospital | {int(target_raw.total_eventos):,} |
        | Pacientes totales en eventos del hospital | {int(target_raw.pacientes_total):,} |
        | Eventos RD en diagnóstico principal | {int(target_raw.epof_eventos_principal):,} |
        | Pacientes con RD en diagnóstico principal | {int(target_raw.epof_pacientes_principal):,} |
        | Proporción RD en egresos | {target_raw.pct_eventos_epof:.1f}% |
        | Casos odisea exportados por notebook | {int(target_pos.odisea_casos):,} |
        | Casos odisea por 1.000 egresos | {target_pos.odisea_por_1000_eventos:.1f} |
        | Reconstrucción tipo notebook, fechas corregidas | {len(broad):,} |
        | Primera RD tardía, estricta | {len(first):,} |
        | Mediana días, primera RD tardía | {first.tiempo_hasta_diagnostico_dias.median():.0f} |
        | Promedio eventos previos, primera RD tardía | {first.eventos_previos.mean():.1f} |
        | Primera RD tardía con 3+ eventos previos | {int((first.eventos_previos >= 3).sum()):,} |
        | Primera RD tardía con más de 1 año | {int((first.tiempo_hasta_diagnostico_dias > 365).sum()):,} |

        ## Comparación pediátrica Santiago

        {pediatric}

        ## Códigos RD principales del hospital

        {top_total}

        ## Primera RD tardía: códigos más frecuentes

        {top_first}

        ## Episodios tipo notebook: códigos más frecuentes

        {top_broad}

        ## Diagnósticos previos frecuentes antes de primera RD tardía

        {previous}

        ## Trayectorias puente frecuentes

        {bridge}

        ## Interpretación para reunión con dirección

        1. **Alta concentración relativa:** aunque el hospital ocupa una posición media-alta por volumen absoluto, está entre los primeros lugares al ajustar por tamaño. Esto sostiene una conversación de hospital pediátrico con rol trazador en RD.
        2. **Brecha de oportunidad:** la mediana de 216 días en primera RD tardía indica que el problema no es solo volumen, sino tiempo de convergencia diagnóstica. Los casos de más de un año son un grupo acotado y auditable.
        3. **Códigos dominantes auditados:** tras excluir códigos no validados para el análisis principal, los códigos dominantes cambian y deben interpretarse como familias de ruta clínica/codificación bajo catálogo auditado. En el briefing se muestran códigos, no nombres diagnósticos, porque algunos CIE-10 mantienen mapeos Orphanet múltiples o reglas específicas.
        4. **Trayectorias repetidas:** la diferencia entre episodios tipo notebook y primera RD tardía muestra que parte de la carga corresponde a reingresos/seguimiento posterior al diagnóstico. Para gestión hospitalaria eso sigue siendo carga RD; para odisea diagnóstica estricta conviene usar la segunda métrica.
        5. **Acción concreta sugerida:** construir una lista de pacientes con primera RD tardía, 3+ eventos previos o más de un año hasta diagnóstico, y revisar si existieron puntos de derivación, genética, comités o codificación DRG/GRD-IR que puedan protocolizarse.

        ## Notas metodológicas

        - La definición base replica el notebook: código RD en `DIAGNOSTICO1` posterior a al menos un evento previo.
        - La reconstrucción local corrige fechas mixtas del archivo crudo con `format="mixed"` y `dayfirst=True`; por eso aparecen eventos 2023 que en el CSV exportado quedan con tiempo faltante.
        - `IR_29301_PESO` se interpreta como proxy GRD de complejidad/costo, no como monto monetario.
        - El análisis usa diagnóstico principal para mantener compatibilidad con el notebook. Si se incorporan diagnósticos secundarios, los conteos pueden cambiar.
        - Nacional filtrado por el catálogo usado en este escenario: {national_cases:,} casos, {national_patients:,} pacientes, mediana {national_median_time:.0f} días y promedio de {national_mean_events:.1f} eventos previos.
        """
    )

    report = "\n".join(
        line[8:] if line.startswith("        ") else line for line in report.splitlines()
    )
    (OUT / "briefing_hospital_113130_epof.md").write_text(report.strip() + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analiza RD y odiseas diagnosticas para Hospital 113130."
    )
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG_FILE))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--label", default=ANALYSIS_LABEL)
    return parser.parse_args()


def configure(args: argparse.Namespace) -> None:
    global CATALOG_FILE, OUT, ANALYSIS_LABEL
    CATALOG_FILE = Path(args.catalog)
    OUT = Path(args.out)
    ANALYSIS_LABEL = str(args.label)


def main():
    configure(parse_args())
    OUT.mkdir(parents=True, exist_ok=True)
    epof_codes, catalog, labels = load_catalog()
    hospital_names = load_hospital_names()

    (
        hospital_stats,
        target_epof_patients,
        target_epof_events,
        target_total_year,
        target_epof_year,
        target_epof_codes,
    ) = scan_raw_events(epof_codes, hospital_names)

    patient_events = load_patient_events(target_epof_patients)
    broad, first = reconstruct_target_odyssey(patient_events, epof_codes, hospital_names)
    exported_cases, hospital_position = load_exported_odyssey(hospital_stats, epof_codes)

    hospital_position = hospital_position.merge(
        hospital_stats[
            [
                "cod_hospital",
                "epof_eventos_principal",
                "epof_pacientes_principal",
                "pct_eventos_epof",
                "rank_epof_eventos_principal",
                "rank_epof_pacientes_principal",
                "rank_pct_eventos_epof",
            ]
        ],
        on="cod_hospital",
        how="left",
    )

    target_epof_events["PACIENTE_ID"] = target_epof_events["CIP_ENCRIPTADO"].astype(str)
    target_epof_events["epof_codigo"] = target_epof_events["DIAGNOSTICO1"].astype(str).str.strip()
    top_total_codes = (
        target_epof_events.groupby("epof_codigo")
        .agg(
            eventos=("epof_codigo", "count"),
            pacientes=("PACIENTE_ID", "nunique"),
            peso_promedio=("IR_29301_PESO_NUM", "mean"),
        )
        .sort_values("eventos", ascending=False)
        .reset_index()
    )
    top_total_codes["nombre_catalogo"] = top_total_codes["epof_codigo"].map(labels).fillna(
        top_total_codes["epof_codigo"]
    )

    top_broad_codes = summarize_codes(broad, labels, 30)
    top_first_codes = summarize_codes(first, labels, 30)
    previous_df, bridge_df, sequence_df = trajectory_tables(first)

    pediatric_pattern = "Niños|Exequiel|Calvo|Roberto"
    pediatric_compare = hospital_position[
        hospital_position["nombre_hospital"].str.contains(pediatric_pattern, case=False, na=False)
    ].sort_values("odisea_casos", ascending=False)

    summary = {
        "national_cases": int(len(exported_cases)),
        "national_patients": int(exported_cases["paciente_id"].nunique()),
        "national_median_time": float(exported_cases["tiempo_hasta_diagnostico_dias"].median()),
        "national_mean_events": float(exported_cases["eventos_previos"].mean()),
    }

    hospital_stats.to_csv(OUT / "hospitales_posicion_epof_raw.csv", index=False, encoding="utf-8")
    hospital_position.to_csv(OUT / "hospitales_posicion_odisea_y_epof.csv", index=False, encoding="utf-8")
    target_epof_events.to_csv(OUT / "hospital_113130_eventos_epof_principal.csv", index=False, encoding="utf-8")
    broad.to_csv(OUT / "hospital_113130_odisea_tipo_notebook_fechas_corregidas.csv", index=False, encoding="utf-8")
    first.to_csv(OUT / "hospital_113130_primera_epof_tardia.csv", index=False, encoding="utf-8")
    top_total_codes.to_csv(OUT / "hospital_113130_top_epof_total.csv", index=False, encoding="utf-8")
    top_broad_codes.to_csv(OUT / "hospital_113130_top_epof_odisea_tipo_notebook.csv", index=False, encoding="utf-8")
    top_first_codes.to_csv(OUT / "hospital_113130_top_epof_primera_tardia.csv", index=False, encoding="utf-8")
    previous_df.to_csv(OUT / "hospital_113130_diagnosticos_previos_frecuentes.csv", index=False, encoding="utf-8")
    bridge_df.to_csv(OUT / "hospital_113130_trayectorias_puente_epof.csv", index=False, encoding="utf-8")
    sequence_df.to_csv(OUT / "hospital_113130_secuencias_2_pasos_epof.csv", index=False, encoding="utf-8")
    pediatric_compare.to_csv(OUT / "hospital_113130_comparacion_pediatrica.csv", index=False, encoding="utf-8")

    target_raw = hospital_stats[hospital_stats["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]
    target_pos = hospital_position[hospital_position["cod_hospital"].astype(str) == TARGET_HOSPITAL].iloc[0]
    metrics = pd.DataFrame(
        [
            {
                "cod_hospital": TARGET_HOSPITAL,
                "nombre_hospital": TARGET_NAME,
                "eventos_totales": int(target_raw.total_eventos),
                "pacientes_totales": int(target_raw.pacientes_total),
                "eventos_epof_principal": int(target_raw.epof_eventos_principal),
                "pacientes_epof_principal": int(target_raw.epof_pacientes_principal),
                "pct_eventos_epof": target_raw.pct_eventos_epof,
                "rank_pct_eventos_epof": int(target_raw.rank_pct_eventos_epof),
                "rank_eventos_epof_principal": int(target_raw.rank_epof_eventos_principal),
                "odisea_export_notebook_casos": int(target_pos.odisea_casos),
                "odisea_export_notebook_pacientes": int(target_pos.odisea_pacientes),
                "rank_odisea_export_casos": int(target_pos.rank_odisea_casos),
                "odisea_export_por_1000_eventos": target_pos.odisea_por_1000_eventos,
                "rank_odisea_export_por_1000_eventos": int(target_pos.rank_odisea_por_1000_eventos),
                "odisea_reconstruida_tipo_notebook": len(broad),
                "primera_epof_tardia_casos": len(first),
                "primera_epof_tardia_pacientes": int(first["paciente_id"].nunique()),
                "primera_epof_tardia_epof_unicos": int(first["epof_codigo"].nunique()),
                "primera_epof_tardia_mediana_dias": first["tiempo_hasta_diagnostico_dias"].median(),
                "primera_epof_tardia_promedio_dias": first["tiempo_hasta_diagnostico_dias"].mean(),
                "primera_epof_tardia_eventos_previos_promedio": first["eventos_previos"].mean(),
                "primera_epof_tardia_casos_mas_1ano": int(
                    (first["tiempo_hasta_diagnostico_dias"] > 365).sum()
                ),
                "primera_epof_tardia_casos_3mas_eventos": int((first["eventos_previos"] >= 3).sum()),
            }
        ]
    )
    metrics.to_csv(OUT / "hospital_113130_metricas_resumen.csv", index=False, encoding="utf-8")

    dashboard_path = make_dashboard(
        hospital_position,
        hospital_stats,
        target_total_year,
        target_epof_year,
        broad,
        first,
        target_epof_codes,
        top_first_codes,
        labels,
    )
    scatter_path = make_scatter(hospital_position)
    heatmap_path = make_heatmap(first, labels)

    write_report(
        summary,
        hospital_position,
        hospital_stats,
        target_epof_events,
        broad,
        first,
        top_total_codes,
        top_broad_codes,
        top_first_codes,
        previous_df,
        bridge_df,
        pediatric_compare,
        dashboard_path,
        scatter_path,
        heatmap_path,
    )

    print(f"Output written to {OUT}")
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
