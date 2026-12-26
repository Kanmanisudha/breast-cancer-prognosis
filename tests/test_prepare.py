import gzip

import numpy as np
import pandas as pd
import pytest

from prognosis.prepare import clinical_table, patient_id, prepare, select_samples, stage_group


def test_barcodes_and_primary_selection():
    assert patient_id(" tcga-ab-1234-01a ") == "TCGA-AB-1234"
    with pytest.raises(ValueError):
        patient_id("unknown")
    assert select_samples(["TCGA-AB-1234-01B", "TCGA-AB-1234-01A", "TCGA-CD-5678-11"]) == {"TCGA-AB-1234": "TCGA-AB-1234-01A"}
    with pytest.raises(ValueError):
        select_samples(["TCGA-AB-1234-01", "TCGA-AB-1234-01"])


def test_stage_group():
    assert stage_group("Stage IIIC") == "III"
    assert stage_group("Stage IV") == "IV"
    assert np.isnan(stage_group("[Not Available]"))


def fixture_cdr():
    return pd.DataFrame({
        "bcr_patient_barcode": ["TCGA-AB-1234", "TCGA-CD-5678", "TCGA-EF-9012"],
        "type": ["BRCA"] * 3,
        "age_at_initial_pathologic_diagnosis": [55, 60, 42],
        "gender": ["FEMALE"] * 3,
        "ajcc_pathologic_tumor_stage": ["Stage IIA", "Stage X", "Stage I"],
        "PFI": [1, 0, 0], "PFI.time": [100, 200, 0], "Redaction": [None] * 3,
    })


def test_invalid_outcomes_excluded_and_missing_stage_retained():
    result = clinical_table(fixture_cdr())
    assert len(result) == 2
    assert pd.isna(result.loc["TCGA-CD-5678", "stage"])


def test_end_to_end(tmp_path):
    cdr = tmp_path / "cdr.xlsx"
    fixture_cdr().to_excel(cdr, sheet_name="TCGA-CDR", index=False)
    expression = tmp_path / "expression.tsv.gz"
    with gzip.open(expression, "wt") as out:
        out.write("sample\tTCGA-AB-1234-01A\tTCGA-CD-5678-01A\tTCGA-EF-9012-11\nTP53\t1\t2\t3\nESR1\t4\t5\t6\n")
    manifest = prepare(expression, cdr, tmp_path / "processed")
    assert manifest["matched_patients"] == 2
    assert manifest["events"] == 1
    clinical = pd.read_csv(tmp_path / "processed/clinical.tsv", sep="\t", index_col=0)
    genes = pd.read_csv(tmp_path / "processed/expression.tsv.gz", sep="\t", index_col=0)
    assert clinical.index.equals(genes.index)
    assert genes.loc["TCGA-CD-5678", "ESR1"] == 5
