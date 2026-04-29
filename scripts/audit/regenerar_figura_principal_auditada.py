from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo_validado.csv"
DEFAULT_CASES = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_METRICS = ROOT / "metricas_odiseas_diagnosticas_con_costos.csv"
DEFAULT_EVENTS = ROOT / "events_with_rare_disease_chapters3.csv"
DEFAULT_IMPACT = OUTPUTS_DIR / "impacto_metricas_nacional.csv"
DEFAULT_BRIDGE_ASSOCIATIONS = (
    OUTPUTS_DIR
    / "bridge_code_associations"
    / "bridge_code_associations_auditadas_paciente_soporte10.csv"
)
DEFAULT_OUT_PREFIX = ROOT / "figura_principal_preprint_auditada"

MAIN_DECISIONS = {"KEEP", "MAP_TO_SPECIFIC_ORPHA"}
PREFERRED_PANEL_A_CODES = {
    "E80.0",
    "E80.1",
    "E80.2",
    "D80.0",
    "D80.1",
    "D80.5",
    "D83.8",
    "D83.9",
    "G71.3",
    "Q79.6",
    "Q85.0",
    "G70.0",
    "F84.2",
    "E76.2",
    "N25.8",
}

CURATED_PANEL_A_PATIENT_ID = "98593913"
CURATED_PANEL_A_CODE = "N25.8"

DIAGNOSIS_COLS = [f"DIAGNOSTICO{i}" for i in range(1, 36)]

SHORT_NAMES = {
    "E74.9": "Carb. metab.",
    "E76.0": "MPS I",
    "E76.1": "MPS I-S",
    "E76.2": "MPS II",
    "E76.3": "MPS other",
    "E77.0": "Mannosidosis",
    "E80.0": "Porphyria",
    "E80.1": "Porphyria cut.",
    "E80.2": "Porphyria other",
    "D57.0": "Sickle-cell",
    "D57.1": "Sickle-cell",
    "D69.0": "IgA vasculitis",
    "D69.3": "ITP/Evans",
    "D80.0": "Hypogammaglob.",
    "D80.1": "Hypogammaglob.",
    "D80.5": "IgM immunodef.",
    "D83.8": "CVID",
    "D83.9": "CVID",
    "E84.9": "Cystic fibrosis",
    "G47.3": "Ondine subset",
    "G70.0": "Myasthenia",
    "G71.3": "Mitochondrial",
    "Q17.2": "Microtia",
    "Q43.1": "Hirschsprung",
    "Q74.0": "Limb anomaly",
    "Q79.6": "Ehlers-Danlos",
    "Q85.0": "NF1",
    "Q87.0": "Syndromic malf.",
    "R50.9": "Fever",
    "R51": "Headache",
    "R52": "Pain",
    "R53": "Malaise",
    "Z51.1": "Chemotherapy",
    "Z51.2": "Other chemo",
    "D70": "Neutropenia",
    "G40.9": "Epilepsy unsp.",
    "J20.9": "Bronchitis",
    "A09.0": "Infectious enteritis",
    "U07.1": "COVID-19",
    "N17.9": "Acute kidney inj.",
    "N13.2": "Hydronephrosis",
    "N18.4": "CKD stage 4",
    "Z49.0": "Dialysis care",
    "T82.4": "Dialysis cath.",
    "N25.8": "Tubular disorder",
}


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in {"nan", "none", "null", "na", "n/a", "<na>"} else text


def clean_code(value: object) -> str:
    return clean_text(value).upper()


def clean_patient(value: object) -> str:
    text = clean_text(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text


def label(code: str, max_len: int = 22) -> str:
    code = clean_code(code)
    name = SHORT_NAMES.get(code, code)
    if len(name) > max_len:
        name = name[: max_len - 1] + "."
    return f"{code}\n{name}" if name != code else code


def load_decisions(path: Path) -> pd.DataFrame:
    decisions = pd.read_csv(path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    decisions["decision"] = decisions["decision"].map(clean_code)
    return decisions


def load_cases(path: Path, main_codes: set[str]) -> pd.DataFrame:
    cases = pd.read_csv(path, dtype=str)
    cases["epof_codigo"] = cases["epof_codigo"].map(clean_code)
    cases = cases[cases["epof_codigo"].isin(main_codes)].copy()
    cases["paciente_id_clean"] = cases["paciente_id"].map(clean_patient)
    cases["eventos_previos"] = pd.to_numeric(cases["eventos_previos"], errors="coerce")
    cases["tiempo_hasta_diagnostico_dias"] = pd.to_numeric(
        cases["tiempo_hasta_diagnostico_dias"], errors="coerce"
    )
    cases["peso_grd"] = pd.to_numeric(cases["peso_grd"], errors="coerce")
    cases["bridge_code"] = cases["diagnosticos_previos"].map(extract_bridge_code)
    return cases


def extract_bridge_code(value: object) -> str:
    codes = [clean_code(part) for part in clean_text(value).split(";")]
    codes = [code for code in codes if code]
    return codes[-1] if codes else ""


def load_metrics(path: Path, decisions: pd.DataFrame) -> pd.DataFrame:
    metrics = pd.read_csv(path, dtype=str)
    metrics["epof_codigo"] = metrics["epof_codigo"].map(clean_code)
    for col in ["total_casos", "indice_odisea", "eventos_previos_promedio"]:
        if col in metrics.columns:
            metrics[col] = pd.to_numeric(metrics[col], errors="coerce")
    counts = decisions[
        [
            "cie10_codigo",
            "decision",
            "eventos_epof_principal_nacional",
            "casos_odisea_nacional",
            "nombre_orphanet_original",
        ]
    ].copy()
    for col in ["eventos_epof_principal_nacional", "casos_odisea_nacional"]:
        counts[col] = pd.to_numeric(counts[col], errors="coerce")
    return metrics.merge(counts, left_on="epof_codigo", right_on="cie10_codigo", how="left")


def load_bridge_associations(path: Path) -> pd.DataFrame:
    associations = pd.read_csv(path)
    for col in [
        "pair_patients",
        "pair_cases",
        "odds_ratio",
        "q_value_bh",
        "p_value_fisher",
    ]:
        if col in associations.columns:
            associations[col] = pd.to_numeric(associations[col], errors="coerce")
    associations["epof_codigo"] = associations["epof_codigo"].map(clean_code)
    associations["bridge_code"] = associations["bridge_code"].map(clean_code)
    associations["same_code_pair"] = (
        associations["same_code_pair"].astype(str).str.lower().eq("true")
    )
    associations["significant_q_0_05"] = (
        associations["significant_q_0_05"].astype(str).str.lower().eq("true")
    )
    associations = associations[
        associations["pair_patients"].notna()
        & associations["odds_ratio"].notna()
        & associations["q_value_bh"].notna()
    ].copy()
    return associations


def normalize_impact(impact: pd.DataFrame) -> pd.DataFrame:
    impact = impact.copy()
    rename = {
        "escenario_catalogo": "escenario",
        "eventos_grd_total": "eventos_totales_nacional",
        "casos_odisea": "odisea_casos",
        "epof_con_odisea": "odisea_epof_unicos",
    }
    impact = impact.rename(columns={k: v for k, v in rename.items() if k in impact.columns})
    required = [
        "escenario",
        "eventos_totales_nacional",
        "pacientes_grd_total",
        "eventos_epof_principal",
        "pacientes_epof_principal",
        "odisea_casos",
        "pacientes_odisea",
        "odisea_epof_unicos",
    ]
    missing = [col for col in required if col not in impact.columns]
    if missing:
        raise ValueError(f"Impact file missing columns after normalization: {missing}")
    for col in required[1:]:
        impact[col] = pd.to_numeric(impact[col], errors="coerce")
    return impact


def load_patient_events(events_path: Path, patient_id: str) -> pd.DataFrame:
    rows = []
    usecols = ["CIP_ENCRIPTADO", "FECHA_INGRESO", "COD_HOSPITAL", *DIAGNOSIS_COLS]
    for chunk in pd.read_csv(
        events_path,
        sep="|",
        usecols=usecols,
        dtype=str,
        chunksize=250_000,
        encoding="utf-8",
    ):
        mask = chunk["CIP_ENCRIPTADO"].map(clean_patient).eq(patient_id)
        if mask.any():
            rows.append(chunk.loc[mask].copy())
    if not rows:
        return pd.DataFrame(columns=usecols)
    events = pd.concat(rows, ignore_index=True)
    events["FECHA_INGRESO_DT"] = pd.to_datetime(
        events["FECHA_INGRESO"], format="mixed", dayfirst=True, errors="coerce"
    )
    for col in DIAGNOSIS_COLS:
        if col in events.columns:
            events[col] = events[col].map(clean_code)
    return events.sort_values("FECHA_INGRESO_DT").reset_index(drop=True)


def event_has_code(events: pd.DataFrame, code: str) -> pd.Series:
    diag_cols = [col for col in DIAGNOSIS_COLS if col in events.columns]
    if not diag_cols:
        return pd.Series(False, index=events.index)
    return events[diag_cols].eq(clean_code(code)).any(axis=1)


def select_panel_a_case(cases: pd.DataFrame, events_path: Path) -> tuple[pd.Series | None, pd.DataFrame]:
    pool = cases.dropna(subset=["eventos_previos", "tiempo_hasta_diagnostico_dias"]).copy()
    if pool.empty:
        return None, pd.DataFrame()

    curated = pool[
        pool["paciente_id_clean"].map(clean_patient).eq(CURATED_PANEL_A_PATIENT_ID)
        & pool["epof_codigo"].map(clean_code).eq(CURATED_PANEL_A_CODE)
    ].copy()
    if not curated.empty:
        curated = curated.sort_values(["eventos_previos", "tiempo_hasta_diagnostico_dias"])
        for _, case in curated.iterrows():
            events = load_patient_events(events_path, clean_patient(case["paciente_id_clean"]))
            if events.empty:
                continue
            epof_idx = min(len(events) - 1, int(case["eventos_previos"]))
            has_prior = event_has_code(events.iloc[:epof_idx], case["epof_codigo"]).any()
            has_index = bool(event_has_code(events.iloc[[epof_idx]], case["epof_codigo"]).iloc[0])
            if has_index and not has_prior:
                return case, events

    pool["preferred"] = pool["epof_codigo"].isin(PREFERRED_PANEL_A_CODES).astype(int)
    strict = pool[
        pool["eventos_previos"].between(6, 14)
        & (pool["tiempo_hasta_diagnostico_dias"] >= 500)
    ].copy()
    if strict.empty:
        strict = pool[pool["eventos_previos"].between(6, 20)].copy()
    if strict.empty:
        strict = pool[pool["eventos_previos"].between(3, 25)].copy()
    if strict.empty:
        strict = pool.copy()

    pool = strict
    pool["score"] = (
        pool["preferred"] * 200
        + pool["tiempo_hasta_diagnostico_dias"].fillna(0) / 10
        + pool["eventos_previos"].fillna(0) * 2
    )
    pool = pool.sort_values("score", ascending=False)

    for _, case in pool.head(80).iterrows():
        events = load_patient_events(events_path, clean_patient(case["paciente_id_clean"]))
        if not events.empty and event_has_code(events, case["epof_codigo"]).any():
            return case, events
    case = pool.iloc[0]
    return case, load_patient_events(events_path, clean_patient(case["paciente_id_clean"]))


def make_panel_a(ax, case: pd.Series | None, events: pd.DataFrame) -> None:
    ax.set_title("A. Representative real odyssey trajectory", loc="left", fontweight="bold")
    if case is None or events.empty:
        ax.text(0.5, 0.5, "No representative case available", ha="center", va="center")
        ax.axis("off")
        return

    epof = clean_code(case["epof_codigo"])
    first_date = events["FECHA_INGRESO_DT"].min()
    events = events.copy()
    events["days"] = (events["FECHA_INGRESO_DT"] - first_date).dt.days
    epof_idx = min(len(events) - 1, int(case["eventos_previos"]))
    end_idx = min(len(events), epof_idx + 3)
    plot = events.iloc[:end_idx].copy()

    y = np.zeros(len(plot))
    colors = ["#d95f02" if i == epof_idx else "#4c78a8" for i in range(len(plot))]
    ax.scatter(plot["days"], y, s=90, c=colors, zorder=3, edgecolor="white", linewidth=0.7)
    ax.plot(plot["days"], y, color="#9aa0a6", linewidth=1.2, zorder=1)

    lanes = [0.30, -0.36, 0.53, -0.58]
    for i, row in plot.iterrows():
        lane = lanes[i % len(lanes)]
        event_label = epof if i == epof_idx else row["DIAGNOSTICO1"]
        ax.vlines(row["days"], 0, lane * 0.72, color="#c0c0c0", linewidth=0.8)
        ax.text(
            row["days"],
            lane,
            label(event_label, max_len=16),
            ha="center",
            va="bottom" if lane > 0 else "top",
            fontsize=7.2,
        )

    ax.axvline(plot.iloc[min(epof_idx, len(plot) - 1)]["days"], color="#d95f02", alpha=0.25)
    ax.set_ylim(-0.86, 0.68)
    ax.set_yticks([])
    ax.set_xlabel("Days since first DRG event")
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.grid(axis="x", alpha=0.18)
    ax.text(
        0.99,
        0.96,
        f"Index RD code: {epof}; {int(case['eventos_previos'])} prior events; "
        f"{int(case['tiempo_hasta_diagnostico_dias'])} days",
        transform=ax.transAxes,
        fontsize=8,
        color="#333333",
        ha="right",
        va="top",
    )


def make_panel_b(ax, impact: pd.DataFrame) -> None:
    audited = impact[impact["escenario"].eq("auditado_conservador")].iloc[0]
    values = [
        int(audited["eventos_totales_nacional"]),
        int(audited["pacientes_grd_total"]),
        int(audited["eventos_epof_principal"]),
        int(audited["pacientes_epof_principal"]),
        int(audited["odisea_casos"]),
        int(audited["pacientes_odisea"]),
        int(audited["odisea_epof_unicos"]),
    ]
    labels = [
        "All GRD events",
        "All linked patients",
        "RD-coded events",
        "Patients with RD-coded events",
        "Odyssey cases",
        "Odyssey patients",
        "RD ICD-10 codes",
    ]
    ax.set_title("B. Audited national cohort funnel", loc="left", fontweight="bold")
    y = np.arange(len(values))
    colors = ["#9aa0a6", "#b7b7b7", "#59a14f", "#76b7b2", "#e15759", "#ff9da7", "#b07aa1"]
    ax.barh(y, values, color=colors)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlabel("Count (log scale)")
    for i, value in enumerate(values):
        ax.text(value * 1.08, i, f"{value:,}", va="center", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.2)


def make_panel_c(ax, metrics: pd.DataFrame, main_codes: set[str]) -> pd.DataFrame:
    top = metrics[
        metrics["epof_codigo"].isin(main_codes)
        & metrics["indice_odisea"].notna()
        & (metrics["total_casos"].fillna(0) >= 3)
    ].copy()
    top = top.sort_values("indice_odisea", ascending=False).head(18)
    top = top.sort_values("indice_odisea", ascending=True)
    ax.set_title("C. Top audited Odyssey Index conditions", loc="left", fontweight="bold")

    y = np.arange(len(top))
    ax.barh(y, top["indice_odisea"], color="#4c78a8", height=0.64, label="Odyssey Index")
    ax.set_yticks(y)
    ax.set_yticklabels([label(code, 20).replace("\n", " ") for code in top["epof_codigo"]], fontsize=8)
    ax.set_xlabel("Index score")
    max_index = max(top["indice_odisea"].max(), 1)
    ax.set_xlim(0, max_index * 1.24)
    case_col_x = max_index * 1.13
    ax.text(
        case_col_x,
        len(top) - 0.25,
        "Cases",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#555555",
        fontweight="bold",
    )
    for yi, value in zip(y, top["total_casos"].fillna(0).astype(int)):
        ax.text(
            case_col_x,
            yi,
            f"{value:,}",
            ha="center",
            va="center",
            fontsize=7.2,
            color="#4a4a4a",
            bbox={"boxstyle": "round,pad=0.14", "facecolor": "white", "edgecolor": "#d0d0d0", "linewidth": 0.5},
        )
    ax.axvline(max_index * 1.02, color="#d8d8d8", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.2)
    return top.sort_values("indice_odisea", ascending=False)


def make_panel_d(ax, associations: pd.DataFrame) -> pd.DataFrame:
    ax.set_title("D. Bridge-code association volcano plot", loc="left", fontweight="bold")
    plot = associations.copy()
    if plot.empty:
        ax.text(0.5, 0.5, "Insufficient bridge-code data", ha="center", va="center")
        ax.axis("off")
        return pd.DataFrame()

    q_floor = 1e-120
    plot["log2_or"] = np.log2(plot["odds_ratio"].clip(lower=np.nextafter(0, 1)))
    plot["neg_log10_q"] = -np.log10(plot["q_value_bh"].clip(lower=q_floor))
    plot["neg_log10_q_clipped"] = plot["neg_log10_q"].clip(upper=120)
    root_patients = np.sqrt(plot["pair_patients"].clip(lower=1))
    if root_patients.max() > root_patients.min():
        plot["point_size"] = np.interp(root_patients, [root_patients.min(), root_patients.max()], [28, 230])
    else:
        plot["point_size"] = 70

    styles = [
        (True, "Same-code", "#4c78a8", "o", 0.72),
        (False, "No same-code", "#f58518", "D", 0.84),
    ]
    for same_code, legend_label, color, marker, alpha in styles:
        subset = plot[plot["same_code_pair"].eq(same_code)]
        if subset.empty:
            continue
        ax.scatter(
            subset["log2_or"],
            subset["neg_log10_q_clipped"],
            s=subset["point_size"],
            c=color,
            marker=marker,
            alpha=alpha,
            edgecolors="white",
            linewidths=0.45,
            label=legend_label,
            zorder=3 if not same_code else 2,
        )

    nonsig = plot[~plot["significant_q_0_05"]]
    if not nonsig.empty:
        ax.scatter(
            nonsig["log2_or"],
            nonsig["neg_log10_q_clipped"],
            s=nonsig["point_size"] * 0.9,
            c="#bdbdbd",
            marker="D",
            alpha=0.7,
            edgecolors="white",
            linewidths=0.45,
            label="q >= 0.05",
            zorder=4,
        )

    ax.axhline(-math.log10(0.05), color="#6f6f6f", linewidth=0.9, linestyle="--", zorder=1)
    ax.axvline(0, color="#6f6f6f", linewidth=0.8, linestyle=":", zorder=1)
    ax.text(
        0.01,
        0.965,
        "FDR threshold q=0.05",
        transform=ax.transAxes,
        fontsize=7.5,
        color="#4d4d4d",
        va="top",
    )

    priority_pairs = [
        ("D69.4", "D69.3"),
        ("D69.3", "D69.4"),
        ("E84.9", "E84.0"),
        ("N04.8", "N04.9"),
        ("K86.1", "K85.9"),
        ("D57.0", "D57.1"),
        ("C40.2", "Z51.1"),
        ("I73.8", "E11.5"),
    ]
    labeled = []
    for epof, bridge in priority_pairs:
        hit = plot[
            plot["epof_codigo"].eq(epof)
            & plot["bridge_code"].eq(bridge)
            & plot["significant_q_0_05"]
        ]
        if not hit.empty:
            labeled.append(hit.iloc[0])
    top_orange = (
        plot[~plot["same_code_pair"] & plot["significant_q_0_05"]]
        .sort_values(["q_value_bh", "pair_patients"], ascending=[True, False])
        .head(8)
    )
    for _, row in top_orange.iterrows():
        if not any((row["epof_codigo"] == item["epof_codigo"]) and (row["bridge_code"] == item["bridge_code"]) for item in labeled):
            labeled.append(row)
        if len(labeled) >= 10:
            break

    for idx, row in enumerate(labeled[:10]):
        y_offset = 6 + (idx % 3) * 5
        ax.annotate(
            f"{row['bridge_code']}->{row['epof_codigo']}",
            xy=(row["log2_or"], row["neg_log10_q_clipped"]),
            xytext=(5, y_offset),
            textcoords="offset points",
            fontsize=6.6,
            color="#2f2f2f",
            bbox={"boxstyle": "round,pad=0.18", "fc": "white", "ec": "#d0d0d0", "alpha": 0.82},
            arrowprops={"arrowstyle": "-", "color": "#8c8c8c", "lw": 0.5},
            zorder=5,
        )

    ax.set_xlabel("log2 odds ratio")
    ax.set_ylabel("-log10(q value)")
    ax.set_xlim(left=min(-0.5, plot["log2_or"].min() - 0.5), right=plot["log2_or"].max() + 0.8)
    ax.set_ylim(bottom=0, top=126)
    ax.grid(alpha=0.18, linewidth=0.7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=7.5, loc="upper right", frameon=True, borderpad=0.4)
    ax.text(
        0.99,
        0.02,
        f"{len(plot):,} pairs; point area scaled by pair patients; y clipped at 120",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=7.3,
        color="#4d4d4d",
    )
    return plot.sort_values(["same_code_pair", "q_value_bh"], ascending=[True, True])


def build(args: argparse.Namespace) -> None:
    out_prefix = Path(args.out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    decisions = load_decisions(Path(args.decisions))
    main_codes = set(decisions.loc[decisions["decision"].isin(MAIN_DECISIONS), "cie10_codigo"])
    cases = load_cases(Path(args.cases), main_codes)
    metrics = load_metrics(Path(args.metrics), decisions)
    impact = normalize_impact(pd.read_csv(args.impact))
    associations = load_bridge_associations(Path(args.bridge_associations))

    panel_case, panel_events = select_panel_a_case(cases, Path(args.events))

    plt.style.use("default")
    fig = plt.figure(figsize=(16, 10.5))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.06, 1], height_ratios=[0.95, 1.25])
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    make_panel_a(ax_a, panel_case, panel_events)
    make_panel_b(ax_b, impact)
    top_c = make_panel_c(ax_c, metrics, main_codes)
    panel_d = make_panel_d(ax_d, associations)

    fig.suptitle(
        "Diagnostic odyssey signals after clinically validated RD catalogue audit",
        fontsize=15,
        fontweight="bold",
        x=0.01,
        ha="left",
        y=0.985,
    )
    fig.text(
        0.01,
        0.955,
        "Main analysis uses the audited RD catalogue (KEEP + MAP_TO_SPECIFIC_ORPHA); panels summarize national trajectories, cohort impact, high-index conditions and bridge-code enrichment.",
        fontsize=9,
        color="#4d4d4d",
        ha="left",
    )
    fig.text(
        0.01,
        0.006,
        "Panel A uses a representative real de-identified trajectory. Main catalogue: KEEP + MAP_TO_SPECIFIC_ORPHA after clinical validation.",
        fontsize=8,
        color="#333333",
    )
    fig.tight_layout(rect=[0, 0.025, 1, 0.93])
    fig.savefig(out_prefix.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(out_prefix.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)

    fig_d, ax_volcano = plt.subplots(figsize=(8.4, 6.2))
    make_panel_d(ax_volcano, associations)
    fig_d.tight_layout()
    fig_d.savefig(out_prefix.with_name(out_prefix.name + "_panel_d_volcano.png"), dpi=300, bbox_inches="tight")
    fig_d.savefig(out_prefix.with_name(out_prefix.name + "_panel_d_volcano.pdf"), bbox_inches="tight")
    plt.close(fig_d)

    top_c.to_csv(out_prefix.with_name(out_prefix.name + "_panel_c.csv"), index=False, encoding="utf-8")
    panel_d.to_csv(out_prefix.with_name(out_prefix.name + "_panel_d_volcano.csv"), index=False, encoding="utf-8")

    summary_lines = [
        "# Figura principal auditada",
        "",
        f"- PNG: `{out_prefix.with_suffix('.png').name}`",
        f"- PDF: `{out_prefix.with_suffix('.pdf').name}`",
        f"- Codigos principales auditados: {len(main_codes):,}",
        f"- Casos de odisea incluidos: {len(cases):,}",
        f"- Panel D asociaciones bridge con soporte >=10 pacientes: {len(associations):,}",
        f"- Panel D pares no same-code significativos: {int((~associations['same_code_pair'] & associations['significant_q_0_05']).sum()):,}",
    ]
    if panel_case is not None:
        summary_lines.extend(
            [
                f"- Panel A codigo RD: `{panel_case['epof_codigo']}`",
                f"- Panel A eventos previos: {int(panel_case['eventos_previos'])}",
                f"- Panel A dias hasta diagnostico: {int(panel_case['tiempo_hasta_diagnostico_dias'])}",
            ]
        )
    out_prefix.with_name(out_prefix.name + "_README.md").write_text(
        "\n".join(summary_lines) + "\n", encoding="utf-8"
    )

    print(f"Figure written to {out_prefix.with_suffix('.png')}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Regenera la figura principal usando el catalogo RD auditado."
    )
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--metrics", default=str(DEFAULT_METRICS))
    parser.add_argument("--events", default=str(DEFAULT_EVENTS))
    parser.add_argument("--impact", default=str(DEFAULT_IMPACT))
    parser.add_argument("--bridge-associations", default=str(DEFAULT_BRIDGE_ASSOCIATIONS))
    parser.add_argument("--out-prefix", default=str(DEFAULT_OUT_PREFIX))
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())
