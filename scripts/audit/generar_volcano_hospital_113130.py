from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from calcular_asociaciones_bridge_codes import (
    build_patient_association_table,
    clean_code,
    load_cases,
    load_main_codes,
)


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo_validado.csv"
DEFAULT_CASES = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_OUT_DIR = ROOT / "outputs" / "hospital_113130_epof_auditado"
DEFAULT_TARGET_HOSPITAL = "113130"


def as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().eq("true")


def prepare_plot_table(associations: pd.DataFrame) -> pd.DataFrame:
    plot = associations.copy()
    if plot.empty:
        return plot

    for col in ["pair_patients", "pair_cases", "odds_ratio", "q_value_bh", "p_value_fisher"]:
        plot[col] = pd.to_numeric(plot[col], errors="coerce")
    plot["same_code_pair"] = as_bool(plot["same_code_pair"])
    plot["significant_q_0_05"] = as_bool(plot["significant_q_0_05"])
    plot = plot[
        plot["pair_patients"].notna()
        & plot["odds_ratio"].notna()
        & plot["q_value_bh"].notna()
    ].copy()

    q_floor = 1e-120
    plot["log2_or"] = np.log2(plot["odds_ratio"].clip(lower=np.nextafter(0, 1)))
    plot["neg_log10_q"] = -np.log10(plot["q_value_bh"].clip(lower=q_floor))
    root_patients = np.sqrt(plot["pair_patients"].clip(lower=1))
    if root_patients.max() > root_patients.min():
        plot["point_size"] = np.interp(root_patients, [root_patients.min(), root_patients.max()], [24, 260])
    else:
        plot["point_size"] = 80
    return plot


def label_priority_pairs(plot: pd.DataFrame) -> list[pd.Series]:
    priority_pairs = [
        ("E84.9", "E84.0"),
        ("I15.1", "N18.5"),
        ("D57.0", "D57.1"),
        ("D69.3", "D69.3"),
        ("D69.0", "D69.0"),
        ("Q17.2", "Q17.2"),
    ]
    labeled: list[pd.Series] = []
    for epof, bridge in priority_pairs:
        hit = plot[plot["epof_codigo"].eq(epof) & plot["bridge_code"].eq(bridge)]
        hit = hit[hit["pair_patients"].ge(2)]
        if not hit.empty:
            labeled.append(hit.iloc[0])

    recurrent = (
        plot[plot["pair_patients"].ge(2)]
        .sort_values(["same_code_pair", "q_value_bh", "pair_patients"], ascending=[True, True, False])
        .head(8)
    )
    for _, row in recurrent.iterrows():
        already = any(
            row["epof_codigo"] == item["epof_codigo"] and row["bridge_code"] == item["bridge_code"]
            for item in labeled
        )
        if not already:
            labeled.append(row)
        if len(labeled) >= 10:
            break
    return labeled[:9]


def draw_volcano(plot: pd.DataFrame, out_prefix: Path, hospital_code: str) -> None:
    fig, ax = plt.subplots(figsize=(8.4, 6.2))
    ax.set_title(
        "Facility-level bridge-code association volcano plot",
        loc="left",
        fontsize=12,
        fontweight="bold",
        pad=26,
    )
    ax.text(
        0,
        1.012,
        f"Hospital Dr. Exequiel Gonzalez Cortes (code {hospital_code}); audited RD catalogue",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=8.6,
        color="#4d4d4d",
    )

    if plot.empty:
        ax.text(0.5, 0.5, "Insufficient hospital-level bridge-code data", ha="center", va="center")
        ax.axis("off")
    else:
        nonsig = plot[~plot["significant_q_0_05"]]
        same = plot[plot["same_code_pair"] & plot["significant_q_0_05"]]
        nosame = plot[~plot["same_code_pair"] & plot["significant_q_0_05"]]

        if not nonsig.empty:
            ax.scatter(
                nonsig["log2_or"],
                nonsig["neg_log10_q"],
                s=nonsig["point_size"],
                c="#bdbdbd",
                marker="D",
                alpha=0.42,
                edgecolors="white",
                linewidths=0.4,
                label="q >= 0.05",
                zorder=1,
            )
        if not same.empty:
            ax.scatter(
                same["log2_or"],
                same["neg_log10_q"],
                s=same["point_size"],
                c="#4c78a8",
                marker="o",
                alpha=0.74,
                edgecolors="white",
                linewidths=0.45,
                label="Same-code",
                zorder=2,
            )
        if not nosame.empty:
            ax.scatter(
                nosame["log2_or"],
                nosame["neg_log10_q"],
                s=nosame["point_size"],
                c="#f58518",
                marker="D",
                alpha=0.80,
                edgecolors="white",
                linewidths=0.45,
                label="No same-code",
                zorder=3,
            )

        ax.axhline(-math.log10(0.05), color="#6f6f6f", linewidth=0.9, linestyle="--", zorder=0)
        ax.axvline(0, color="#6f6f6f", linewidth=0.8, linestyle=":", zorder=0)
        ax.text(
            0.01,
            0.965,
            "FDR threshold q=0.05",
            transform=ax.transAxes,
            fontsize=7.6,
            color="#4d4d4d",
            va="top",
        )

        offset_map = {
            ("Q17.2", "Q17.2"): (-12, -26, "right", "top"),
            ("D69.0", "D69.0"): (10, 14, "left", "bottom"),
            ("D57.0", "D57.0"): (10, -2, "left", "center"),
            ("D69.3", "D69.3"): (12, -4, "left", "center"),
            ("Q44.2", "Q44.2"): (-8, 18, "right", "bottom"),
            ("D76.1", "D76.1"): (12, 8, "left", "bottom"),
            ("E84.9", "E84.0"): (-44, 10, "right", "bottom"),
            ("I15.1", "N18.5"): (10, 18, "left", "bottom"),
            ("D57.0", "D57.1"): (12, 18, "left", "bottom"),
        }
        for idx, row in enumerate(label_priority_pairs(plot)):
            key = (row["epof_codigo"], row["bridge_code"])
            dx, dy, ha, va = offset_map.get(key, (6, 6 + (idx % 4) * 5, "left", "bottom"))
            ax.annotate(
                f"{row['bridge_code']}->RD {row['epof_codigo']}",
                xy=(row["log2_or"], row["neg_log10_q"]),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=7.0,
                color="#2f2f2f",
                ha=ha,
                va=va,
                bbox={"boxstyle": "round,pad=0.18", "fc": "white", "ec": "#d0d0d0", "alpha": 0.84},
                arrowprops={"arrowstyle": "-", "color": "#8c8c8c", "lw": 0.5},
                zorder=5,
            )

        x_min = min(-0.5, float(plot["log2_or"].min()) - 0.5)
        x_max = float(plot["log2_or"].max()) + 0.8
        y_max = max(2.2, float(plot["neg_log10_q"].max()) + 0.9)
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(0, y_max)
        ax.set_xlabel("log2 odds ratio")
        ax.set_ylabel("-log10(BH q value)")
        ax.grid(alpha=0.18, linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(
            fontsize=8.0,
            loc="upper left",
            bbox_to_anchor=(0.01, 0.88),
            frameon=True,
            borderpad=0.45,
        )
        ax.text(
            0.99,
            0.02,
            f"{len(plot):,} local pairs; point area scaled by pair patients; labels emphasize recurrent pairs",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7.4,
            color="#4d4d4d",
        )

    fig.tight_layout()
    fig.savefig(out_prefix.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(out_prefix.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera volcano plot de asociaciones bridge-code restringido al Hospital 113130."
    )
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--hospital-code", default=DEFAULT_TARGET_HOSPITAL)
    parser.add_argument("--min-pair-patients", type=int, default=1)
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    main_codes, decisions = load_main_codes(Path(args.decisions))
    cases = load_cases(Path(args.cases), main_codes)
    hospital_cases = cases[cases["cod_hospital"].astype(str).eq(str(args.hospital_code))].copy()

    associations = build_patient_association_table(
        hospital_cases,
        decisions,
        min_pair_patients=args.min_pair_patients,
    )
    plot = prepare_plot_table(associations)

    table_path = out_dir / "hospital_113130_bridge_code_associations_paciente_soporte1.csv"
    plot_path = out_dir / "volcano_bridge_associations_113130"
    root_plot = ROOT / "hospital_volcano"

    associations.to_csv(table_path, index=False, encoding="utf-8")
    if not plot.empty:
        plot.to_csv(out_dir / "hospital_113130_bridge_code_associations_volcano.csv", index=False, encoding="utf-8")

    draw_volcano(plot, plot_path, str(args.hospital_code))
    draw_volcano(plot, root_plot, str(args.hospital_code))

    recurrent = int(plot["pair_patients"].ge(2).sum()) if not plot.empty else 0
    significant = int(plot["significant_q_0_05"].sum()) if not plot.empty else 0
    no_same_sig = int((plot["significant_q_0_05"] & ~plot["same_code_pair"]).sum()) if not plot.empty else 0
    summary = [
        "# Hospital 113130 bridge-code volcano",
        "",
        "Unidad primaria: paciente. Test: Fisher exact bilateral por par bridge->RD-code; q-valores por Benjamini-Hochberg.",
        f"Hospital: {args.hospital_code}. Catalogo: KEEP + MAP_TO_SPECIFIC_ORPHA.",
        "",
        f"- Casos hospitalarios auditados con bridge code: {len(hospital_cases):,}",
        f"- Pacientes hospitalarios auditados con bridge code: {hospital_cases['paciente_id'].nunique():,}",
        f"- Pares locales observados: {len(plot):,}",
        f"- Pares recurrentes con >=2 pacientes: {recurrent:,}",
        f"- Pares con q < 0.05: {significant:,}",
        f"- Pares no same-code con q < 0.05: {no_same_sig:,}",
        "",
        "La figura suplementaria conserva pares singleton como fondo exploratorio, pero etiqueta preferentemente pares recurrentes.",
    ]
    (out_dir / "volcano_bridge_associations_113130_README.md").write_text(
        "\n".join(summary) + "\n", encoding="utf-8"
    )

    print(f"Hospital cases with bridge: {len(hospital_cases):,}")
    print(f"Hospital patients with bridge: {hospital_cases['paciente_id'].nunique():,}")
    print(f"Pairs in volcano: {len(plot):,}")
    print(f"Figure written to {plot_path.with_suffix('.png')}")
    print(f"Root PDF written to {root_plot.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
