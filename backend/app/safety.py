"""Pre-inference expression scale and input safety checks."""
from __future__ import annotations

import math
import re

# Non-exhaustive guard against accidental patient identifiers in case labels.
_LIKELY_PHONE_OR_MRN = re.compile(r"\d{7,}")


def sanitize_case_label(label: str | None) -> str | None:
    if label is None:
        return None
    cleaned = label.strip()
    if not cleaned:
        return None
    if "@" in cleaned:
        raise ValueError("Do not include email addresses in the case label. Use a non-identifying research tag.")
    if _LIKELY_PHONE_OR_MRN.search(cleaned):
        raise ValueError("Case label appears to contain a long numeric ID. Use a non-identifying research tag.")
    return cleaned[:64]


def validate_expression_scale_plausibility(expression: dict[str, float], required_genes: list[str]) -> list[str]:
    """Catch obvious unit/normalization mismatches before running Cox inference.

    Xena TCGA-BRCA HiSeqV2 values are log2(RSEM normalized counts + 1):
    typically non-negative (0 to ~22). Raw RSEM or TPM counts often exceed 30-100000.
    """
    values = [float(expression[g]) for g in required_genes if g in expression]
    if not values:
        raise ValueError("No required model genes were found in the expression input.")
    if any(not math.isfinite(v) for v in values):
        raise ValueError("All gene expression values must be finite numbers.")

    minimum = min(values)
    maximum = max(values)
    if minimum < -0.01:
        raise ValueError(
            f"Negative expression value detected ({minimum:.3f}). "
            "log2(RSEM normalized counts + 1) values must be non-negative; z-scored or log-fold-change inputs are incompatible."
        )
    if maximum > 30.0:
        raise ValueError(
            f"Unusually large expression value detected ({maximum:.1f}). "
            "Input appears to be raw counts, FPKM, or TPM rather than log2(RSEM normalized counts + 1)."
        )

    warnings: list[str] = []
    if maximum > 22.0:
        warnings.append(
            f"Maximum selected gene value ({maximum:.2f}) exceeds typical HiSeqV2 log2(RSEM+1) range (0–22). Verify normalization."
        )
    zero_fraction = sum(1 for v in values if v == 0.0) / len(values)
    if zero_fraction > 0.6:
        warnings.append(
            f"{zero_fraction:.0%} of selected genes are exactly zero, which is unusually sparse for this model."
        )
    return warnings
