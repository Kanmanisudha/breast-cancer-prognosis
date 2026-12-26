"""Prepare patient-aligned TCGA-BRCA data from Xena and TCGA-CDR."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

PATIENT = re.compile(r"^TCGA-[A-Z0-9]{2}-[A-Z0-9]{4}$")
SAMPLE = re.compile(r"^(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})-(\d{2})[A-Z]?(?:-[A-Z0-9]+)*$")
CDR_COLUMNS = ["bcr_patient_barcode", "type", "age_at_initial_pathologic_diagnosis", "gender", "ajcc_pathologic_tumor_stage", "PFI", "PFI.time", "Redaction"]


def patient_id(value: str) -> str:
    value = str(value).strip().upper()
    match = SAMPLE.fullmatch(value)
    if PATIENT.fullmatch(value):
        return value
    if match:
        return match.group(1)
    raise ValueError(f"Invalid TCGA barcode: {value!r}")


def stage_group(value: object) -> str | float:
    match = re.fullmatch(r"Stage\s+(IV|III|II|I)[ABC]?", str(value).strip(), re.I)
    return match.group(1).upper() if match else np.nan


def select_samples(samples: list[str]) -> dict[str, str]:
    """Choose the lexicographically first primary tumor barcode per patient."""
    selected: dict[str, str] = {}
    if len(samples) != len(set(samples)):
        raise ValueError("Duplicate expression sample column names")
    for sample in sorted(samples):
        match = SAMPLE.fullmatch(sample)
        if not match:
            raise ValueError(f"Invalid expression sample barcode: {sample!r}")
        if match.group(2) == "01":
            selected.setdefault(match.group(1), sample)
    return selected


def clinical_table(cdr: pd.DataFrame) -> pd.DataFrame:
    missing = set(CDR_COLUMNS) - set(cdr.columns)
    if missing:
        raise ValueError(f"Missing CDR columns: {sorted(missing)}")
    frame = cdr.loc[cdr["type"].eq("BRCA"), CDR_COLUMNS].copy()
    frame = frame.loc[frame["Redaction"].isna()].copy()
    frame["patient_id"] = frame["bcr_patient_barcode"].map(patient_id)
    if frame["patient_id"].duplicated().any():
        raise ValueError("Duplicate BRCA patient records in CDR")
    frame["pfi_event"] = pd.to_numeric(frame["PFI"], errors="coerce")
    frame["pfi_days"] = pd.to_numeric(frame["PFI.time"], errors="coerce")
    valid = frame["pfi_event"].isin([0, 1]) & np.isfinite(frame["pfi_days"]) & frame["pfi_days"].gt(0)
    frame = frame.loc[valid].copy()
    age = pd.to_numeric(frame["age_at_initial_pathologic_diagnosis"], errors="coerce")
    frame["age_years"] = age.where(age.between(0, 120))
    frame["sex"] = frame["gender"].str.upper().where(frame["gender"].str.upper().isin(["FEMALE", "MALE"]))
    frame["stage"] = frame["ajcc_pathologic_tumor_stage"].map(stage_group)
    frame["pfi_event"] = frame["pfi_event"].astype(int)
    return frame.set_index("patient_id")[["age_years", "sex", "stage", "pfi_event", "pfi_days"]].sort_index()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare(expression: Path, cdr_path: Path, output: Path) -> dict:
    opener = gzip.open if expression.suffix == ".gz" else open
    with opener(expression, "rt", encoding="utf-8", newline="") as handle:
        header = next(csv.reader(handle, delimiter="\t"))
    if len(header) < 2 or header[0] != "sample":
        raise ValueError("Expected Xena matrix with first column named sample")
    selected = select_samples(header[1:])
    cdr = pd.read_excel(cdr_path, sheet_name="TCGA-CDR")
    clinical = clinical_table(cdr)
    ids = sorted(set(selected) & set(clinical.index))
    if not ids:
        raise ValueError("No eligible patients matched")
    samples = [selected[p] for p in ids]
    chunks = []
    seen: set[str] = set()
    for chunk in pd.read_csv(expression, sep="\t", usecols=["sample", *samples], dtype={s: "float32" for s in samples}, chunksize=500):
        genes = chunk.pop("sample").astype(str)
        if genes.duplicated().any() or seen.intersection(genes):
            raise ValueError("Duplicate gene identifiers in expression matrix")
        seen.update(genes)
        if genes.eq("").any() or genes.eq("patient_id").any():
            raise ValueError("Invalid gene identifier")
        chunk.index = genes
        chunks.append(chunk[samples])
    if not chunks:
        raise ValueError("Empty expression matrix")
    matrix = pd.concat(chunks).T
    matrix.index = pd.Index(ids, name="patient_id")
    matrix = matrix.replace([np.inf, -np.inf], np.nan)
    if matrix.isna().all(axis=0).any():
        raise ValueError("An expression gene is entirely missing in matched patients")
    clinical = clinical.loc[ids].copy()
    clinical.insert(0, "sample_id", samples)
    output.mkdir(parents=True, exist_ok=True)
    clinical.to_csv(output / "clinical.tsv", sep="\t", index_label="patient_id")
    matrix.to_csv(output / "expression.tsv.gz", sep="\t", index_label="patient_id", compression="gzip")
    manifest = {
        "cohort": "TCGA-BRCA", "endpoint": "TCGA-CDR PFI", "time_unit": "days",
        "expression_scale": "UCSC Xena TCGA HiSeqV2 log2(RSEM normalized counts + 1)",
        "sample_rule": "primary tumor (01), lexicographically first barcode per patient",
        "expression_samples": len(header) - 1, "primary_patients": len(selected),
        "cdr_brca_records": int(cdr["type"].eq("BRCA").sum()),
        "cdr_redacted_records": int((cdr["type"].eq("BRCA") & cdr["Redaction"].notna()).sum()),
        "eligible_cdr_patients": len(clinical),
        "cdr_unusable_outcomes": int((cdr["type"].eq("BRCA") & cdr["Redaction"].isna()).sum()) - len(clinical),
        "eligible_cdr_without_primary_expression": len(set(clinical.index) - set(selected)),
        "matched_patients": len(ids),
        "genes": len(matrix.columns), "events": int(clinical.pfi_event.sum()),
        "missing_expression_values": int(matrix.isna().sum().sum()),
        "sources_sha256": {"expression": sha256(expression), "cdr": sha256(cdr_path)},
        "outputs_sha256": {name: sha256(output / name) for name in ["clinical.tsv", "expression.tsv.gz"]},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expression", required=True, type=Path)
    parser.add_argument("--cdr", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.expression, args.cdr, args.output), indent=2))


if __name__ == "__main__":
    main()
