from __future__ import annotations

import argparse
import math
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
INPUTS_DIR = AUDIT_DIR / "inputs"
WORKPACKS_DIR = AUDIT_DIR / "workpacks"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_CATALOG = (
    ROOT
    / "Semana_I_2025"
    / "CIE_10_ER"
    / "homologacion_orphanet_final_20250702_075313_con_orpha.csv"
)
DEFAULT_EVENTS = ROOT / "events_with_rare_disease_chapters3.csv"
DEFAULT_HOSPITAL_AUDIT = (
    ROOT
    / "outputs"
    / "hospital_113130_epof"
    / "auditoria_mapeos_epof_hospital_113130.csv"
)
DEFAULT_ODYSSEY = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_METRICS = ROOT / "metricas_odiseas_diagnosticas_con_costos.csv"

NAN_STRINGS = {"", "nan", "none", "null", "na", "n/a", "<na>"}

PLAN_PRIORITY = {
    "Q53.1": 1,
    "Q12.0": 1,
    "G04.9": 1,
    "G93.4": 1,
    "E84.9": 1,
    "D76.1": 1,
    "G40.4": 2,
    "Q87.0": 2,
    "D69.3": 2,
    "G47.3": 2,
    "Q43.1": 2,
    "Q74.0": 2,
}


def ensure_dirs() -> None:
    for directory in [INPUTS_DIR, WORKPACKS_DIR, OUTPUTS_DIR]:
        directory.mkdir(parents=True, exist_ok=True)


def clean_code(value: object) -> str:
    if pd.isna(value):
        return ""
    code = str(value).strip().upper()
    return "" if code.lower() in NAN_STRINGS else code


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in NAN_STRINGS else text


def unique_join(values: pd.Series, limit: int = 6) -> str:
    seen: list[str] = []
    for value in values:
        text = clean_text(value)
        if text and text not in seen:
            seen.append(text)
        if len(seen) >= limit:
            break
    return " | ".join(seen)


def split_orphanet_icd(value: object) -> list[str]:
    text = clean_text(value).upper()
    if not text:
        return []
    parts = [part.strip() for part in re.split(r"[,;/]", text)]
    return [part for part in parts if part and part.lower() not in NAN_STRINGS]


def code_has_exact_orphanet_match(code: str, orphanet_values: pd.Series) -> bool:
    for value in orphanet_values:
        if code in split_orphanet_icd(value):
            return True
    return False


def load_catalog(catalog_path: Path) -> tuple[pd.DataFrame, set[str]]:
    catalog = pd.read_csv(catalog_path, dtype=str)
    catalog["cie10_codigo"] = catalog["CIE10_Colombia"].map(clean_code)
    catalog = catalog[catalog["cie10_codigo"] != ""].copy()
    catalog["similitud_num"] = pd.to_numeric(catalog.get("Similitud"), errors="coerce")
    return catalog, set(catalog["cie10_codigo"].unique())


def aggregate_catalog(catalog: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for code, sub in catalog.groupby("cie10_codigo", sort=False):
        orphanet_present = sub["CIE10_Orphanet"].map(clean_text).ne("")
        exact_matches = sum(
            1
            for value in sub["CIE10_Orphanet"]
            if code in split_orphanet_icd(value)
        )
        rows.append(
            {
                "cie10_codigo": code,
                "n_mapeos_catalogo": int(len(sub)),
                "n_orpha_unicos": int(sub["ORPHA_Number"].map(clean_text).replace("", pd.NA).nunique()),
                "n_cie10_orphanet_presentes": int(orphanet_present.sum()),
                "n_match_cie10_exacto": int(exact_matches),
                "flag_sin_match_cie_orphanet": bool(orphanet_present.any() and exact_matches == 0),
                "flag_sin_evidencia_cie_orphanet": bool(not orphanet_present.any()),
                "flag_multiples_mapeos": bool(len(sub) > 3 or sub["ORPHA_Number"].map(clean_text).nunique() > 3),
                "similitud_max": float(sub["similitud_num"].max(skipna=True))
                if sub["similitud_num"].notna().any()
                else math.nan,
                "similitud_min": float(sub["similitud_num"].min(skipna=True))
                if sub["similitud_num"].notna().any()
                else math.nan,
                "orpha_numbers_top": unique_join(sub["ORPHA_Number"], limit=8),
                "orpha_urls_top": unique_join(sub["ORPHA_URL"], limit=4),
                "nombres_colombia_top": unique_join(sub["Nombre_Colombia"], limit=6),
                "nombres_orphanet_top": unique_join(sub["Nombre_Orphanet"], limit=6),
                "cie10_orphanet_top": unique_join(sub["CIE10_Orphanet"], limit=8),
                "tipo_match_top": unique_join(sub["Tipo_Match"], limit=5),
                "observaciones_colombia_top": unique_join(sub["Observaciones_Colombia"], limit=4),
            }
        )
    return pd.DataFrame(rows)


def scan_national_events(
    events_path: Path,
    epof_codes: set[str],
    chunksize: int,
) -> pd.DataFrame:
    event_counts: Counter[str] = Counter()
    patient_sets: dict[str, set[str]] = defaultdict(set)
    usecols = ["DIAGNOSTICO1", "CIP_ENCRIPTADO"]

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
        chunk["cie10_codigo"] = chunk["DIAGNOSTICO1"].map(clean_code)
        epof_chunk = chunk[chunk["cie10_codigo"].isin(epof_codes)]
        if epof_chunk.empty:
            continue

        event_counts.update(epof_chunk["cie10_codigo"].tolist())
        for code, sub in epof_chunk.groupby("cie10_codigo"):
            patient_sets[code].update(
                patient
                for patient in sub["CIP_ENCRIPTADO"].map(clean_text)
                if patient
            )

        if chunk_number % 10 == 0:
            print(f"  chunks procesados: {chunk_number:,}")

    rows = []
    for code in sorted(epof_codes):
        rows.append(
            {
                "cie10_codigo": code,
                "eventos_epof_principal_nacional": int(event_counts.get(code, 0)),
                "pacientes_epof_principal_nacional": int(len(patient_sets.get(code, set()))),
            }
        )
    return pd.DataFrame(rows)


def load_or_build_national_events(
    events_path: Path,
    epof_codes: set[str],
    chunksize: int,
    reuse_cache: bool,
) -> pd.DataFrame:
    cache_path = INPUTS_DIR / "codigos_detectados_nacional.csv"
    if reuse_cache and cache_path.exists():
        return pd.read_csv(cache_path, dtype={"cie10_codigo": str})

    print("Escaneando eventos nacionales por DIAGNOSTICO1...")
    national = scan_national_events(events_path, epof_codes, chunksize)
    national.to_csv(cache_path, index=False, encoding="utf-8")
    return national


def load_hospital_audit(hospital_path: Path) -> pd.DataFrame:
    if not hospital_path.exists():
        return pd.DataFrame(columns=["cie10_codigo"])
    hospital = pd.read_csv(hospital_path, dtype=str)
    hospital = hospital.rename(
        columns={
            "code": "cie10_codigo",
            "eventos_epof_principal": "eventos_epof_principal_h113130",
            "pacientes_epof_principal": "pacientes_epof_principal_h113130",
            "casos_primera_tardia": "casos_primera_epof_tardia_h113130",
            "peso_promedio": "peso_promedio_h113130",
            "label_usado": "label_usado_h113130",
        }
    )
    hospital["cie10_codigo"] = hospital["cie10_codigo"].map(clean_code)
    numeric_cols = [
        "eventos_epof_principal_h113130",
        "pacientes_epof_principal_h113130",
        "casos_primera_epof_tardia_h113130",
        "peso_promedio_h113130",
    ]
    for col in numeric_cols:
        if col in hospital.columns:
            hospital[col] = pd.to_numeric(hospital[col], errors="coerce")
    keep_cols = [
        "cie10_codigo",
        "eventos_epof_principal_h113130",
        "pacientes_epof_principal_h113130",
        "casos_primera_epof_tardia_h113130",
        "peso_promedio_h113130",
        "label_usado_h113130",
    ]
    return hospital[[col for col in keep_cols if col in hospital.columns]]


def aggregate_odyssey(odyssey_path: Path) -> pd.DataFrame:
    if not odyssey_path.exists():
        return pd.DataFrame(columns=["cie10_codigo"])
    odyssey = pd.read_csv(odyssey_path, dtype=str)
    odyssey["cie10_codigo"] = odyssey["epof_codigo"].map(clean_code)
    odyssey["tiempo_hasta_diagnostico_dias"] = pd.to_numeric(
        odyssey["tiempo_hasta_diagnostico_dias"], errors="coerce"
    )
    odyssey["eventos_previos"] = pd.to_numeric(odyssey["eventos_previos"], errors="coerce")
    rows = []
    for code, sub in odyssey.groupby("cie10_codigo", sort=False):
        tiempos = sub["tiempo_hasta_diagnostico_dias"]
        eventos_previos = sub["eventos_previos"]
        rows.append(
            {
                "cie10_codigo": code,
                "casos_odisea_nacional": int(len(sub)),
                "pacientes_odisea_nacional": int(sub["paciente_id"].map(clean_text).nunique()),
                "tiempo_mediana_diagnostico_dias_nacional": float(tiempos.median(skipna=True))
                if tiempos.notna().any()
                else math.nan,
                "tiempo_promedio_diagnostico_dias_nacional": float(tiempos.mean(skipna=True))
                if tiempos.notna().any()
                else math.nan,
                "eventos_previos_promedio_nacional": float(eventos_previos.mean(skipna=True))
                if eventos_previos.notna().any()
                else math.nan,
                "casos_3mas_eventos_nacional": int((eventos_previos >= 3).sum()),
                "casos_mas_1ano_nacional": int((tiempos > 365).sum()),
            }
        )
    return pd.DataFrame(rows)


def load_metrics(metrics_path: Path) -> pd.DataFrame:
    if not metrics_path.exists():
        return pd.DataFrame(columns=["cie10_codigo"])
    metrics = pd.read_csv(metrics_path, dtype=str)
    metrics["cie10_codigo"] = metrics["epof_codigo"].map(clean_code)
    desired = [
        "cie10_codigo",
        "total_casos",
        "indice_odisea",
        "costo_promedio_evento_epof",
        "costo_total_evento_epof",
        "costo_total_sistema_completo",
        "casos_con_3_o_mas_eventos",
        "casos_con_5_o_mas_eventos",
        "tiempo_mediana_diagnostico_dias",
        "tiempo_promedio_diagnostico_dias",
    ]
    available = [col for col in desired if col in metrics.columns]
    out = metrics[available].copy()
    rename = {
        "total_casos": "total_casos_metricas_nacional",
        "indice_odisea": "indice_odisea_nacional",
        "costo_promedio_evento_epof": "peso_promedio_evento_epof_nacional",
        "costo_total_evento_epof": "peso_total_evento_epof_nacional",
        "costo_total_sistema_completo": "peso_total_sistema_completo_nacional",
        "casos_con_3_o_mas_eventos": "casos_con_3_o_mas_eventos_metricas_nacional",
        "casos_con_5_o_mas_eventos": "casos_con_5_o_mas_eventos_metricas_nacional",
        "tiempo_mediana_diagnostico_dias": "tiempo_mediana_metricas_nacional",
        "tiempo_promedio_diagnostico_dias": "tiempo_promedio_metricas_nacional",
    }
    out = out.rename(columns=rename)
    for col in out.columns:
        if col != "cie10_codigo":
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def add_flags_and_scores(df: pd.DataFrame) -> pd.DataFrame:
    numeric_defaults = [
        "eventos_epof_principal_nacional",
        "pacientes_epof_principal_nacional",
        "casos_odisea_nacional",
        "pacientes_odisea_nacional",
        "eventos_epof_principal_h113130",
        "pacientes_epof_principal_h113130",
        "casos_primera_epof_tardia_h113130",
        "n_mapeos_catalogo",
        "n_orpha_unicos",
        "n_cie10_orphanet_presentes",
        "n_match_cie10_exacto",
    ]
    for col in numeric_defaults:
        if col not in df.columns:
            df[col] = 0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    bool_cols = [
        "flag_sin_match_cie_orphanet",
        "flag_sin_evidencia_cie_orphanet",
        "flag_multiples_mapeos",
    ]
    for col in bool_cols:
        if col not in df.columns:
            df[col] = False
        df[col] = df[col].fillna(False).astype(bool)

    df["prioridad_plan"] = df["cie10_codigo"].map(PLAN_PRIORITY).fillna(0).astype(int)
    df["flag_alto_impacto_h113130"] = (
        (df["eventos_epof_principal_h113130"] >= 25)
        | (df["casos_primera_epof_tardia_h113130"] >= 5)
    )
    df["flag_alto_impacto_nacional"] = (
        (df["eventos_epof_principal_nacional"] >= 500)
        | (df["casos_odisea_nacional"] >= 100)
    )

    flag_lists = []
    for _, row in df.iterrows():
        flags = []
        if row["flag_sin_match_cie_orphanet"]:
            flags.append("STRUCTURAL_MISMATCH")
        if row["flag_sin_evidencia_cie_orphanet"]:
            flags.append("NO_ORPHA_ICD_EVIDENCE")
        if row["flag_multiples_mapeos"]:
            flags.append("MULTIPLE_ORPHA_MAPPING")
        if row["flag_alto_impacto_h113130"]:
            flags.append("HIGH_IMPACT_H113130")
        if row["flag_alto_impacto_nacional"]:
            flags.append("HIGH_IMPACT_NATIONAL")
        if int(row["prioridad_plan"]) == 1:
            flags.append("PLAN_PRIORITY_1")
        elif int(row["prioridad_plan"]) == 2:
            flags.append("PLAN_PRIORITY_2")
        flag_lists.append(";".join(flags))
    df["flags_automaticas"] = flag_lists

    df["puntaje_priorizacion"] = (
        df["eventos_epof_principal_nacional"].map(lambda x: math.log1p(float(x))) * 3.0
        + df["casos_odisea_nacional"].map(lambda x: math.log1p(float(x))) * 4.0
        + df["eventos_epof_principal_h113130"].map(lambda x: math.log1p(float(x))) * 4.5
        + df["casos_primera_epof_tardia_h113130"].map(lambda x: math.log1p(float(x))) * 6.0
        + df["flag_sin_match_cie_orphanet"].astype(int) * 30.0
        + df["flag_sin_evidencia_cie_orphanet"].astype(int) * 25.0
        + df["flag_multiples_mapeos"].astype(int) * 10.0
        + (df["prioridad_plan"].eq(1).astype(int) * 20.0)
        + (df["prioridad_plan"].eq(2).astype(int) * 10.0)
    ).round(3)

    df["rank_priorizacion"] = df["puntaje_priorizacion"].rank(
        ascending=False, method="first"
    ).astype(int)

    def suggested_action(row: pd.Series) -> str:
        if row["flag_sin_match_cie_orphanet"] and (
            row["flag_alto_impacto_h113130"] or row["flag_alto_impacto_nacional"]
        ):
            return "REVIEW_HIGH_PRIORITY_STRUCTURAL_MISMATCH"
        if row["flag_sin_evidencia_cie_orphanet"] and (
            row["flag_alto_impacto_h113130"] or row["flag_alto_impacto_nacional"]
        ):
            return "REVIEW_HIGH_PRIORITY_NO_ORPHA_ICD"
        if row["flag_multiples_mapeos"] and (
            row["flag_alto_impacto_h113130"] or row["flag_alto_impacto_nacional"]
        ):
            return "REVIEW_FOR_NARROW_DEFINITION"
        if row["flag_alto_impacto_h113130"] or row["flag_alto_impacto_nacional"]:
            return "VALIDATE_HIGH_IMPACT_KEEP"
        if row["flag_sin_match_cie_orphanet"] or row["flag_sin_evidencia_cie_orphanet"]:
            return "REVIEW_STRUCTURAL"
        if row["flag_multiples_mapeos"]:
            return "REVIEW_MAPPING_BREADTH"
        return "LOW_PRIORITY_CHECK"

    df["accion_sugerida_inicial"] = df.apply(suggested_action, axis=1)
    df["requiere_revision_clinica"] = df["accion_sugerida_inicial"].ne("LOW_PRIORITY_CHECK")
    return df.sort_values(["puntaje_priorizacion", "cie10_codigo"], ascending=[False, True])


def write_workpacks(priority: pd.DataFrame) -> None:
    priority_path = WORKPACKS_DIR / "01_priorizacion_codigos.csv"
    mapping_path = WORKPACKS_DIR / "02_revision_mapeo_orphanet.csv"
    clinical_path = WORKPACKS_DIR / "03_revision_clinica_cie10.csv"
    impact_path = WORKPACKS_DIR / "04_revision_impacto_grd.csv"

    priority.to_csv(priority_path, index=False, encoding="utf-8")

    mapping_cols = [
        "cie10_codigo",
        "rank_priorizacion",
        "puntaje_priorizacion",
        "flags_automaticas",
        "n_mapeos_catalogo",
        "n_orpha_unicos",
        "n_cie10_orphanet_presentes",
        "n_match_cie10_exacto",
        "tipo_match_top",
        "similitud_max",
        "similitud_min",
        "nombres_colombia_top",
        "nombres_orphanet_top",
        "cie10_orphanet_top",
        "orpha_numbers_top",
        "orpha_urls_top",
        "observaciones_colombia_top",
    ]
    priority[mapping_cols].to_csv(mapping_path, index=False, encoding="utf-8")

    clinical = priority[
        [
            "cie10_codigo",
            "rank_priorizacion",
            "accion_sugerida_inicial",
            "flags_automaticas",
            "nombres_colombia_top",
            "nombres_orphanet_top",
            "cie10_orphanet_top",
            "eventos_epof_principal_h113130",
            "casos_primera_epof_tardia_h113130",
            "eventos_epof_principal_nacional",
            "casos_odisea_nacional",
        ]
    ].copy()
    clinical["decision_clinica"] = ""
    clinical["confianza_clinica"] = ""
    clinical["comentario_clinico"] = ""
    clinical.to_csv(clinical_path, index=False, encoding="utf-8")

    impact_cols = [
        "cie10_codigo",
        "rank_priorizacion",
        "puntaje_priorizacion",
        "flags_automaticas",
        "eventos_epof_principal_nacional",
        "pacientes_epof_principal_nacional",
        "casos_odisea_nacional",
        "pacientes_odisea_nacional",
        "eventos_epof_principal_h113130",
        "pacientes_epof_principal_h113130",
        "casos_primera_epof_tardia_h113130",
        "tiempo_mediana_diagnostico_dias_nacional",
        "eventos_previos_promedio_nacional",
        "casos_3mas_eventos_nacional",
        "casos_mas_1ano_nacional",
        "indice_odisea_nacional",
        "peso_promedio_evento_epof_nacional",
        "peso_total_evento_epof_nacional",
    ]
    priority[[col for col in impact_cols if col in priority.columns]].to_csv(
        impact_path, index=False, encoding="utf-8"
    )


def write_summary(priority: pd.DataFrame) -> None:
    report_path = OUTPUTS_DIR / "reporte_priorizacion_inicial.md"
    top = priority.head(20)
    structural = int(priority["flag_sin_match_cie_orphanet"].sum())
    no_icd = int(priority["flag_sin_evidencia_cie_orphanet"].sum())
    multiple = int(priority["flag_multiples_mapeos"].sum())

    lines = [
        "# Reporte de priorizacion inicial",
        "",
        "Este reporte fue generado por `scripts/construir_workpacks.py`.",
        "",
        "## Resumen",
        "",
        f"- Codigos auditados: {len(priority):,}",
        f"- Codigos con `STRUCTURAL_MISMATCH`: {structural:,}",
        f"- Codigos con `NO_ORPHA_ICD_EVIDENCE`: {no_icd:,}",
        f"- Codigos con `MULTIPLE_ORPHA_MAPPING`: {multiple:,}",
        "",
        "## Top 20 codigos priorizados",
        "",
        "| rank | codigo | puntaje | flags | eventos nacional | odiseas nacional | eventos H113130 | primera EPOF tardia H113130 |",
        "|---:|---|---:|---|---:|---:|---:|---:|",
    ]
    for _, row in top.iterrows():
        lines.append(
            "| {rank} | `{code}` | {score:.3f} | {flags} | {nat_events:,} | {nat_odyssey:,} | {h_events:,} | {h_first:,} |".format(
                rank=int(row["rank_priorizacion"]),
                code=row["cie10_codigo"],
                score=float(row["puntaje_priorizacion"]),
                flags=row["flags_automaticas"] or "",
                nat_events=int(row.get("eventos_epof_principal_nacional", 0)),
                nat_odyssey=int(row.get("casos_odisea_nacional", 0)),
                h_events=int(row.get("eventos_epof_principal_h113130", 0)),
                h_first=int(row.get("casos_primera_epof_tardia_h113130", 0)),
            )
        )
    lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")


def snapshot_inputs(catalog_path: Path, hospital_path: Path) -> None:
    shutil.copy2(catalog_path, INPUTS_DIR / "catalogo_original_snapshot.csv")
    if hospital_path.exists():
        shutil.copy2(hospital_path, INPUTS_DIR / "codigos_detectados_hospital_113130.csv")


def build(args: argparse.Namespace) -> pd.DataFrame:
    ensure_dirs()

    catalog_path = Path(args.catalog)
    events_path = Path(args.events)
    hospital_path = Path(args.hospital_audit)
    odyssey_path = Path(args.odyssey_cases)
    metrics_path = Path(args.metrics)

    print("Cargando catalogo...")
    catalog, epof_codes = load_catalog(catalog_path)
    catalog_agg = aggregate_catalog(catalog)
    snapshot_inputs(catalog_path, hospital_path)

    national_events = load_or_build_national_events(
        events_path=events_path,
        epof_codes=epof_codes,
        chunksize=args.chunksize,
        reuse_cache=args.reuse_cache,
    )

    print("Cargando auditoria hospitalaria y metricas nacionales...")
    hospital = load_hospital_audit(hospital_path)
    odyssey = aggregate_odyssey(odyssey_path)
    metrics = load_metrics(metrics_path)

    priority = (
        catalog_agg.merge(national_events, on="cie10_codigo", how="left")
        .merge(odyssey, on="cie10_codigo", how="left")
        .merge(metrics, on="cie10_codigo", how="left")
        .merge(hospital, on="cie10_codigo", how="left")
    )
    priority = add_flags_and_scores(priority)

    write_workpacks(priority)
    write_summary(priority)
    print("Workpacks escritos en auditoria_catalogo_epof/workpacks")
    return priority


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Construye la primera tabla priorizada de codigos EPOF a auditar."
    )
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--events", default=str(DEFAULT_EVENTS))
    parser.add_argument("--hospital-audit", default=str(DEFAULT_HOSPITAL_AUDIT))
    parser.add_argument("--odyssey-cases", default=str(DEFAULT_ODYSSEY))
    parser.add_argument("--metrics", default=str(DEFAULT_METRICS))
    parser.add_argument("--chunksize", type=int, default=250_000)
    parser.add_argument(
        "--reuse-cache",
        action="store_true",
        help="Reutiliza inputs/codigos_detectados_nacional.csv si existe.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())
