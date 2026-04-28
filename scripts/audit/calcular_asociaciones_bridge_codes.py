from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "auditoria_catalogo_epof"
OUTPUTS_DIR = AUDIT_DIR / "outputs"

DEFAULT_DECISIONS = OUTPUTS_DIR / "decisiones_por_codigo_validado.csv"
DEFAULT_CASES = ROOT / "epof_casos_odisea_detallados.csv"
DEFAULT_OUT_DIR = OUTPUTS_DIR / "bridge_code_associations"

MAIN_DECISIONS = {"KEEP", "MAP_TO_SPECIFIC_ORPHA"}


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


def extract_bridge_code(value: object) -> str:
    codes = [clean_code(part) for part in clean_text(value).split(";")]
    codes = [code for code in codes if code]
    return codes[-1] if codes else ""


def load_main_codes(decisions_path: Path) -> tuple[set[str], pd.DataFrame]:
    decisions = pd.read_csv(decisions_path, dtype=str)
    decisions["cie10_codigo"] = decisions["cie10_codigo"].map(clean_code)
    decisions["decision"] = decisions["decision"].map(clean_code)
    main = decisions[decisions["decision"].isin(MAIN_DECISIONS)].copy()
    return set(main["cie10_codigo"].unique()), decisions


def load_cases(cases_path: Path, main_codes: set[str]) -> pd.DataFrame:
    cases = pd.read_csv(cases_path, dtype=str)
    cases["epof_codigo"] = cases["epof_codigo"].map(clean_code)
    cases = cases[cases["epof_codigo"].isin(main_codes)].copy()
    cases["paciente_id"] = cases["paciente_id"].map(clean_patient)
    cases["bridge_code"] = cases["diagnosticos_previos"].map(extract_bridge_code)
    cases = cases[(cases["paciente_id"] != "") & (cases["bridge_code"] != "")].copy()
    return cases


def bh_qvalues(p_values: list[float]) -> list[float]:
    p = np.asarray(p_values, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order]
    adjusted = ranked * n / np.arange(1, n + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.clip(adjusted, 0, 1)
    q = np.empty(n, dtype=float)
    q[order] = adjusted
    return q.tolist()


def odds_ratio_ci_haldane(a: int, b: int, c: int, d: int) -> tuple[float, float, float]:
    aa, bb, cc, dd = [x + 0.5 for x in (a, b, c, d)]
    odds_ratio = (aa * dd) / (bb * cc)
    se = math.sqrt(1 / aa + 1 / bb + 1 / cc + 1 / dd)
    log_or = math.log(odds_ratio)
    ci_low = math.exp(log_or - 1.96 * se)
    ci_high = math.exp(log_or + 1.96 * se)
    return odds_ratio, ci_low, ci_high


def icd10_chapter(code: object) -> str:
    text = clean_code(code)
    return text[:1] if text else ""


def is_unspecified_code(code: object) -> bool:
    text = clean_code(code)
    return text.endswith(".9") or (len(text) >= 3 and "." not in text and text[-1] == "9")


def add_artifact_flags(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table
    out = table.copy()
    out["same_ICD10_chapter"] = out.apply(
        lambda row: icd10_chapter(row["epof_codigo"]) == icd10_chapter(row["bridge_code"]),
        axis=1,
    )
    out["Z_code_bridge"] = out["bridge_code"].map(lambda code: clean_code(code).startswith("Z"))
    out["unspecified_to_specific"] = out.apply(
        lambda row: (
            is_unspecified_code(row["bridge_code"])
            and not is_unspecified_code(row["epof_codigo"])
            and clean_code(row["bridge_code"]).split(".")[0] == clean_code(row["epof_codigo"]).split(".")[0]
        ),
        axis=1,
    )

    def classify(row: pd.Series) -> str:
        if bool(row["same_code_pair"]):
            return "same-code recurrence"
        if bool(row["Z_code_bridge"]):
            return "care-process bridge"
        if bool(row["unspecified_to_specific"]):
            return "diagnostic refinement"
        if bool(row["same_ICD10_chapter"]):
            return "coding-family transition"
        return "administrative trajectory signal"

    out["interpretive_class"] = out.apply(classify, axis=1)
    validation_steps = {
        "same-code recurrence": "coding recurrence audit",
        "care-process bridge": "coding-sequence / care-process audit",
        "diagnostic refinement": "specialist chart review / diagnostic refinement pathway",
        "coding-family transition": "coding-family audit",
        "administrative trajectory signal": "clinical chart review",
    }
    out["suggested_validation_step"] = out["interpretive_class"].map(validation_steps)
    return out


def build_case_association_table(
    cases: pd.DataFrame,
    decisions: pd.DataFrame,
    min_pair_patients: int,
) -> pd.DataFrame:
    total_cases = len(cases)
    pair_group = cases.groupby(["epof_codigo", "bridge_code"], sort=False)
    epof_case_counts = cases["epof_codigo"].value_counts()
    bridge_case_counts = cases["bridge_code"].value_counts()
    epof_patient_counts = cases.groupby("epof_codigo")["paciente_id"].nunique()
    bridge_patient_counts = cases.groupby("bridge_code")["paciente_id"].nunique()

    label_map = (
        decisions.drop_duplicates("cie10_codigo")
        .set_index("cie10_codigo")["nombre_orphanet_original"]
        .map(clean_text)
        .to_dict()
    )
    decision_map = (
        decisions.drop_duplicates("cie10_codigo")
        .set_index("cie10_codigo")["decision"]
        .map(clean_code)
        .to_dict()
    )

    rows = []
    for (epof, bridge), sub in pair_group:
        pair_patients = sub["paciente_id"].nunique()
        if pair_patients < min_pair_patients:
            continue

        a = int(len(sub))
        b = int(epof_case_counts[epof] - a)
        c = int(bridge_case_counts[bridge] - a)
        d = int(total_cases - a - b - c)
        if min(a, b, c, d) < 0:
            continue

        odds_ratio, ci_low, ci_high = odds_ratio_ci_haldane(a, b, c, d)
        fisher_or, p_value = fisher_exact([[a, b], [c, d]], alternative="two-sided")

        rows.append(
            {
                "epof_codigo": epof,
                "epof_nombre": label_map.get(epof, ""),
                "decision_epof": decision_map.get(epof, ""),
                "bridge_code": bridge,
                "same_code_pair": epof == bridge,
                "pair_cases": a,
                "pair_patients": int(pair_patients),
                "epof_total_cases": int(epof_case_counts[epof]),
                "epof_total_patients": int(epof_patient_counts[epof]),
                "bridge_total_cases": int(bridge_case_counts[bridge]),
                "bridge_total_patients": int(bridge_patient_counts[bridge]),
                "analysis_unit": "case",
                "a_pair_cases": a,
                "b_epof_other_bridge_cases": b,
                "c_bridge_other_epof_cases": c,
                "d_other_cases": d,
                "a_epof_and_bridge_patients": np.nan,
                "b_epof_without_bridge_patients": np.nan,
                "c_bridge_without_epof_patients": np.nan,
                "d_neither_patients": np.nan,
                "odds_ratio": odds_ratio,
                "ci95_low": ci_low,
                "ci95_high": ci_high,
                "odds_ratio_fisher_unadjusted": fisher_or,
                "p_value_fisher": p_value,
                "support_threshold_patients": min_pair_patients,
            }
        )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["q_value_bh"] = bh_qvalues(out["p_value_fisher"].tolist())
    out["significant_q_0_05"] = out["q_value_bh"] < 0.05
    out["direction"] = np.where(out["odds_ratio"] >= 1, "enriched", "depleted")
    out = add_artifact_flags(out)
    return out.sort_values(
        ["q_value_bh", "p_value_fisher", "pair_patients", "odds_ratio"],
        ascending=[True, True, False, False],
    ).reset_index(drop=True)


def build_patient_association_table(
    cases: pd.DataFrame,
    decisions: pd.DataFrame,
    min_pair_patients: int,
) -> pd.DataFrame:
    patient_universe = set(cases["paciente_id"].unique())
    total_patients = len(patient_universe)
    pair_group = cases.groupby(["epof_codigo", "bridge_code"], sort=False)
    epof_patient_sets = {
        epof: set(sub["paciente_id"].unique()) for epof, sub in cases.groupby("epof_codigo")
    }
    bridge_patient_sets = {
        bridge: set(sub["paciente_id"].unique()) for bridge, sub in cases.groupby("bridge_code")
    }
    epof_case_counts = cases["epof_codigo"].value_counts()
    bridge_case_counts = cases["bridge_code"].value_counts()

    label_map = (
        decisions.drop_duplicates("cie10_codigo")
        .set_index("cie10_codigo")["nombre_orphanet_original"]
        .map(clean_text)
        .to_dict()
    )
    decision_map = (
        decisions.drop_duplicates("cie10_codigo")
        .set_index("cie10_codigo")["decision"]
        .map(clean_code)
        .to_dict()
    )

    rows = []
    for (epof, bridge), sub in pair_group:
        direct_pair_patients = set(sub["paciente_id"].unique())
        if len(direct_pair_patients) < min_pair_patients:
            continue

        epof_patients = epof_patient_sets[epof]
        bridge_patients = bridge_patient_sets[bridge]
        a = len(epof_patients & bridge_patients)
        b = len(epof_patients - bridge_patients)
        c = len(bridge_patients - epof_patients)
        d = total_patients - a - b - c
        if min(a, b, c, d) < 0:
            continue

        odds_ratio, ci_low, ci_high = odds_ratio_ci_haldane(a, b, c, d)
        fisher_or, p_value = fisher_exact([[a, b], [c, d]], alternative="two-sided")

        rows.append(
            {
                "epof_codigo": epof,
                "epof_nombre": label_map.get(epof, ""),
                "decision_epof": decision_map.get(epof, ""),
                "bridge_code": bridge,
                "same_code_pair": epof == bridge,
                "pair_cases": int(len(sub)),
                "pair_patients": int(len(direct_pair_patients)),
                "epof_total_cases": int(epof_case_counts[epof]),
                "epof_total_patients": int(len(epof_patients)),
                "bridge_total_cases": int(bridge_case_counts[bridge]),
                "bridge_total_patients": int(len(bridge_patients)),
                "analysis_unit": "patient",
                "a_pair_cases": np.nan,
                "b_epof_other_bridge_cases": np.nan,
                "c_bridge_other_epof_cases": np.nan,
                "d_other_cases": np.nan,
                "a_epof_and_bridge_patients": a,
                "b_epof_without_bridge_patients": b,
                "c_bridge_without_epof_patients": c,
                "d_neither_patients": d,
                "odds_ratio": odds_ratio,
                "ci95_low": ci_low,
                "ci95_high": ci_high,
                "odds_ratio_fisher_unadjusted": fisher_or,
                "p_value_fisher": p_value,
                "support_threshold_patients": min_pair_patients,
            }
        )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["q_value_bh"] = bh_qvalues(out["p_value_fisher"].tolist())
    out["significant_q_0_05"] = out["q_value_bh"] < 0.05
    out["direction"] = np.where(out["odds_ratio"] >= 1, "enriched", "depleted")
    out = add_artifact_flags(out)
    return out.sort_values(
        ["q_value_bh", "p_value_fisher", "pair_patients", "odds_ratio"],
        ascending=[True, True, False, False],
    ).reset_index(drop=True)


def summarize_table(table: pd.DataFrame) -> tuple[int, int]:
    if table.empty:
        return 0, 0
    return len(table), int(table["significant_q_0_05"].sum())


def write_outputs(
    patient_table: pd.DataFrame,
    case_table: pd.DataFrame,
    cases: pd.DataFrame,
    out_dir: Path,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    patient_path = out_dir / "bridge_code_associations_auditadas_soporte10.csv"
    patient_alias_path = out_dir / "bridge_code_associations_auditadas_paciente_soporte10.csv"
    patient_sig_path = out_dir / "bridge_code_associations_auditadas_paciente_q005.csv"
    patient_sig_alias_path = out_dir / "bridge_code_associations_auditadas_q005.csv"
    patient_no_same_path = out_dir / "bridge_code_associations_auditadas_no_same_soporte10.csv"
    patient_no_same_sig_path = out_dir / "bridge_code_associations_auditadas_no_same_q005.csv"
    case_path = out_dir / "bridge_code_associations_auditadas_evento_soporte10.csv"
    case_sig_path = out_dir / "bridge_code_associations_auditadas_evento_q005.csv"

    patient_table.to_csv(patient_path, index=False, encoding="utf-8")
    patient_table.to_csv(patient_alias_path, index=False, encoding="utf-8")
    if patient_table.empty:
        patient_table.to_csv(patient_no_same_path, index=False, encoding="utf-8")
        patient_table.to_csv(patient_no_same_sig_path, index=False, encoding="utf-8")
    else:
        patient_no_same = patient_table[~patient_table["same_code_pair"]]
        patient_no_same.to_csv(patient_no_same_path, index=False, encoding="utf-8")
        patient_no_same[patient_no_same["significant_q_0_05"]].to_csv(
            patient_no_same_sig_path, index=False, encoding="utf-8"
        )
    case_table.to_csv(case_path, index=False, encoding="utf-8")
    if patient_table.empty:
        patient_table.to_csv(patient_sig_path, index=False, encoding="utf-8")
        patient_table.to_csv(patient_sig_alias_path, index=False, encoding="utf-8")
    else:
        patient_sig = patient_table[patient_table["significant_q_0_05"]]
        patient_sig.to_csv(patient_sig_path, index=False, encoding="utf-8")
        patient_sig.to_csv(patient_sig_alias_path, index=False, encoding="utf-8")
    if case_table.empty:
        case_table.to_csv(case_sig_path, index=False, encoding="utf-8")
    else:
        case_table[case_table["significant_q_0_05"]].to_csv(
            case_sig_path, index=False, encoding="utf-8"
        )

    top_cols = [
        "epof_codigo",
        "bridge_code",
        "pair_patients",
        "pair_cases",
        "odds_ratio",
        "ci95_low",
        "ci95_high",
        "p_value_fisher",
        "q_value_bh",
    ]
    top = (
        patient_table[patient_table["significant_q_0_05"]].head(30)
        if not patient_table.empty
        else patient_table
    )
    patient_n, patient_sig = summarize_table(patient_table)
    case_n, case_sig = summarize_table(case_table)
    support = (
        int(patient_table["support_threshold_patients"].iloc[0])
        if not patient_table.empty
        else 10
    )

    lines = [
        "# Bridge-code associations auditadas",
        "",
        "Cohorte: casos de odisea filtrados por catalogo auditado principal (`KEEP + MAP_TO_SPECIFIC_ORPHA`).",
        "",
        "Tabla principal: unidad del test a nivel paciente. Filtro de soporte: pacientes unicos con el par directo RD-code--bridge.",
        "Tabla de sensibilidad: unidad del test a nivel caso/evento. El Panel D de la figura principal usa la tabla primaria a nivel paciente como volcano plot.",
        "",
        "Metodo: Fisher exact bilateral sobre tabla 2x2 por par RD-code--bridge; q-valores por Benjamini-Hochberg.",
        "OR e IC95% reportados con correccion de Haldane-Anscombe para evitar intervalos infinitos cuando hay celdas cero.",
        "",
        "En la tabla principal, el soporte (`pair_patients`) exige que el bridge sea el diagnostico inmediatamente previo al codigo RD.",
        "El OR a nivel paciente contrasta pacientes con el codigo RD y pacientes con el bridge code en cualquier evento auditado de odisea.",
        "",
        "## Resumen",
        "",
        f"- Casos auditados con bridge code: {len(cases):,}",
        f"- Pacientes auditados con bridge code: {cases['paciente_id'].nunique():,}",
        f"- Asociaciones principales con soporte >= {support} pacientes: {patient_n:,}",
        f"- Asociaciones principales con q < 0.05: {patient_sig:,}",
        f"- Asociaciones principales same-code: {int(patient_table['same_code_pair'].sum()) if not patient_table.empty else 0:,}",
        f"- Asociaciones principales no same-code con q < 0.05: {int((patient_table['significant_q_0_05'] & ~patient_table['same_code_pair']).sum()) if not patient_table.empty else 0:,}",
        f"- Asociaciones de sensibilidad por evento con soporte >= {support} pacientes: {case_n:,}",
        f"- Asociaciones de sensibilidad por evento con q < 0.05: {case_sig:,}",
        "",
        "## Top asociaciones significativas, nivel paciente",
        "",
    ]
    if top.empty:
        lines.append("_Sin asociaciones significativas con el umbral definido._")
    else:
        lines.append(top[top_cols].to_markdown(index=False, floatfmt=".4g"))
    lines.extend(
        [
            "",
            "## Archivos",
            "",
            f"- `{patient_path.name}`: tabla principal a nivel paciente",
            f"- `{patient_alias_path.name}`: alias explicito de la tabla principal",
            f"- `{patient_sig_path.name}`: tabla principal filtrada a q < 0.05",
            f"- `{patient_sig_alias_path.name}`: alias de la tabla principal filtrada",
            f"- `{patient_no_same_path.name}`: tabla principal excluyendo pares same-code",
            f"- `{patient_no_same_sig_path.name}`: tabla no same-code filtrada a q < 0.05",
            f"- `{case_path.name}`: sensibilidad a nivel caso/evento",
            f"- `{case_sig_path.name}`: sensibilidad por evento filtrada a q < 0.05",
            "",
        ]
    )
    (out_dir / "bridge_code_associations_resumen.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Calcula asociaciones RD-code--bridge con OR, IC95%, Fisher exact y BH."
    )
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--min-pair-patients", type=int, default=10)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    main_codes, decisions = load_main_codes(Path(args.decisions))
    cases = load_cases(Path(args.cases), main_codes)
    patient_table = build_patient_association_table(cases, decisions, args.min_pair_patients)
    case_table = build_case_association_table(cases, decisions, args.min_pair_patients)
    write_outputs(patient_table, case_table, cases, Path(args.out_dir))
    print(f"Asociaciones escritas en {args.out_dir}")
    print(f"Casos con bridge: {len(cases):,}")
    print(f"Asociaciones paciente soporte >= {args.min_pair_patients}: {len(patient_table):,}")
    if not patient_table.empty:
        print(f"Significativas paciente q<0.05: {int(patient_table['significant_q_0_05'].sum()):,}")
    print(f"Asociaciones evento soporte >= {args.min_pair_patients}: {len(case_table):,}")
    if not case_table.empty:
        print(f"Significativas evento q<0.05: {int(case_table['significant_q_0_05'].sum()):,}")


if __name__ == "__main__":
    main()
