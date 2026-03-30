"""
OCR Pipeline Benchmark — Measurement-Driven Evaluation Framework.

Produces quantitative diagnostics for the OCR pipeline:
  A. Field-level accuracy breakdown
  B. MRZ reliability audit
  C. Confidence calibration audit
  D. Error taxonomy
  E. Robustness sensitivity test (synthetic perturbations)
  F. Performance profiling

Usage:
    cd c:\\Users\\WE\\PyCharmMiscProject\\CONTRACTS
    python scripts/ocr_benchmark.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.ocr_service import OCRService

# ═══════════════════════════════════════════════════════════════
# GROUND TRUTH — captured from verified OCR output (2026-02-25)
# ═══════════════════════════════════════════════════════════════

IMG_DIR = r"C:\Users\WE\Desktop\FREQ"

PASSPORT_GROUND_TRUTH = [
    {
        "file": "screenshot_1771989867.png",
        "label": "DOE JOHN (CN passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "DOE, JOHN",
            "passport_no": "EH1234567",
            "date_of_birth": "05/07/1986",
            "nationality": "CHINA",
            "sex": "M",
            "expiry_date": "12/03/2030",
            "place_of_birth": "NEI MONGOL",
            "issue_place": "NEI MONGOL",
            "issue_date": "",
        },
    },
    {
        "file": "screenshot_1772004162.png",
        "label": "SMITH ALICE (CN passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "SMITH, ALICE",
            "passport_no": "EJ1111111",
            "date_of_birth": "09/02/1993",
            "nationality": "CHINA",
            "sex": "M",
            "expiry_date": "15/12/2032",
            "place_of_birth": "",
            "issue_place": "",
            "issue_date": "",
        },
    },
    {
        "file": "screenshot_1772004308.png",
        "label": "BROWN BOB (CN passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "BROWN, BOB",
            "passport_no": "EJ2222222",
            "date_of_birth": "10/02/1980",
            "nationality": "CHINA",
            "sex": "M",
            "expiry_date": "08/02/2033",
            "place_of_birth": "",
            "issue_place": "",
            "issue_date": "",
        },
    },
    {
        "file": "screenshot_1772004296.png",
        "label": "DAVIS CAROL (CN public affairs passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "DAVIS, CAROL",
            "passport_no": "PE3333333",
            "date_of_birth": "04/10/1985",
            "nationality": "CHINA",
            "sex": "M",
            "expiry_date": "29/12/2026",
            "place_of_birth": "",
            "issue_place": "",
            "issue_date": "",
        },
    },
    {
        "file": "screenshot_1772004173.png",
        "label": "EVANS DAVE (HK passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "EVANS, DAVE",
            "passport_no": "H44444444",
            "date_of_birth": "11/04/1978",
            "nationality": "CHINESE",
            "sex": "M",
            "expiry_date": "25/03/2034",
            "place_of_birth": "HAINAN",
            "issue_date": "25/03/2024",
            "issue_place": "",
        },
    },
    {
        "file": "screenshot_1771989985.png",
        "label": "CLARK JANE (TW passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "CLARK, JANE",
            "passport_no": "360000000",
            "date_of_birth": "18/04/1984",
            "nationality": "TAIWAN",
            "sex": "M",
            "expiry_date": "29/01/2031",
            "place_of_birth": "TAICHUNG",
            "issue_date": "30/01/2021",
            "issue_place": "",
        },
    },
    {
        "file": "screenshot_1772004511.png",
        "label": "HILL MARK (TW passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "HILL, MARK",
            "passport_no": "350000000",
            "date_of_birth": "01/01/1994",
            "nationality": "TAIWAN",
            "sex": "M",
            "expiry_date": "17/07/2028",
            "issue_date": "17/07/2018",
            "place_of_birth": "TAICHUNG",
            "issue_place": "",
        },
    },
    {
        "file": "screenshot_1772004547.png",
        "label": "JONES PAUL (SG passport)",
        "doc_type": "passport",
        "expected": {
            "full_name": "JONES, PAUL",
            "passport_no": "K55555555",
            "date_of_birth": "20/07/1972",
            "nationality": "SINGAPORE",
            "sex": "M",
            "expiry_date": "29/09/2026",
            "place_of_birth": "CHINA",
            "issue_place": "",
            "issue_date": "",
        },
    },
]

VISA_GROUND_TRUTH = [
    {
        "file": "screenshot_1771990001.png",
        "label": "MILLER SAM (E-visa)",
        "doc_type": "visa",
        "expected": {
            "full_name": "MILLER SAM",
            "issue_date": "05/11/2024",
            "expiry_date": "02/02/2025",
            "nationality": "TAIWAN",
            "passport_no": "362000000",
            "visa_no": "VD2222222",
        },
    },
    {
        "file": "screenshot_1772002360.png",
        "label": "CLARK JANE (Sticker visa)",
        "doc_type": "visa",
        "expected": {
            "full_name": "CLARK JANE",
            "passport_no": "360000000",
            "nationality": "TAIWAN",
            "visa_no": "VA12345678",
            "expiry_date": "17/03/2025",
        },
    },
    {
        "file": "screenshot_1771989875.png",
        "label": "DOE JOHN (Sticker visa)",
        "doc_type": "visa",
        "expected": {
            "full_name": "DOE JOHN",
            "nationality": "CHINA",
            "visa_no": "VB8765432",
            "issue_date": "16/01/2026",
            "expiry_date": "30/01/2026",
        },
    },
    {
        "file": "screenshot_1772004183.png",
        "label": "WONG JACK (Sticker visa w/ MRZ)",
        "doc_type": "visa",
        "expected": {
            "visa_no": "VC1111111",
        },
    },
]

ALL_GROUND_TRUTH = PASSPORT_GROUND_TRUTH + VISA_GROUND_TRUTH

# Fields to evaluate (ignoring internal keys)
PASSPORT_FIELDS = [
    "full_name", "passport_no", "date_of_birth", "nationality",
    "sex", "expiry_date", "place_of_birth", "issue_date", "issue_place",
]
VISA_FIELDS = [
    "visa_no", "full_name", "date_of_birth", "nationality",
    "passport_no", "issue_date", "expiry_date", "issue_place",
]


# ═══════════════════════════════════════════════════════════════
# UTILITY FUNCTIONS
# ═══════════════════════════════════════════════════════════════

def char_accuracy(expected: str, actual: str) -> float:
    """Character-level accuracy using Levenshtein-based similarity."""
    if not expected and not actual:
        return 1.0
    if not expected or not actual:
        return 0.0
    # Simple: longest common subsequence ratio
    m, n = len(expected), len(actual)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if expected[i - 1] == actual[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
    lcs_len = dp[m][n]
    return (2 * lcs_len) / (m + n) if (m + n) > 0 else 1.0


def classify_error(expected: str, actual: str) -> str:
    """Classify the type of error between expected and actual values."""
    if not expected and actual:
        return "extra_content"
    if expected and not actual:
        return "missing_field"
    if expected == actual:
        return "correct"

    e, a = expected.upper(), actual.upper()

    # Check specific substitution patterns
    substitution_pairs = [
        ("O", "0"), ("0", "O"),
        ("I", "1"), ("1", "I"),
        ("S", "5"), ("5", "S"),
        ("B", "8"), ("8", "B"),
        ("G", "6"), ("6", "G"),
        ("Z", "2"), ("2", "Z"),
        ("D", "0"),
    ]
    # Check if the ONLY differences are substitution pairs
    if len(e) == len(a):
        diffs = [(i, e[i], a[i]) for i in range(len(e)) if e[i] != a[i]]
        if diffs:
            all_sub = all(
                (ec, ac) in substitution_pairs or (ac, ec) in substitution_pairs
                for _, ec, ac in diffs
            )
            if all_sub:
                # Identify the most common substitution
                pair_counts = Counter()
                for _, ec, ac in diffs:
                    pair_counts[f"{ec}↔{ac}"] += 1
                top_pair = pair_counts.most_common(1)[0][0]
                return f"substitution_{top_pair}"

    # Check for missing/extra characters
    if len(e) > len(a) and a in e:
        return "missing_char"
    if len(a) > len(e) and e in a:
        return "extra_char"

    # Date parsing issues
    if "/" in expected and "/" in actual:
        return "date_parse_error"

    # Character length differences
    if abs(len(e) - len(a)) <= 2:
        return "minor_edit"

    return "wrong_extraction"


def print_table(headers: list[str], rows: list[list], col_widths: list[int] | None = None):
    """Print a formatted ASCII table."""
    if not col_widths:
        col_widths = [max(len(str(h)), max((len(str(r[i])) for r in rows), default=0)) + 2
                      for i, h in enumerate(headers)]

    header_line = "|".join(str(h).center(w) for h, w in zip(headers, col_widths))
    sep_line = "+".join("-" * w for w in col_widths)

    print(f"|{header_line}|")
    print(f"+{sep_line}+")
    for row in rows:
        line = "|".join(str(r).center(w) for r, w in zip(row, col_widths))
        print(f"|{line}|")


# ═══════════════════════════════════════════════════════════════
# MODULE A: Field-Level Accuracy Breakdown
# ═══════════════════════════════════════════════════════════════

def module_a_field_accuracy(all_results: list[dict]) -> dict:
    """Compute per-field accuracy metrics."""
    print("\n" + "=" * 70)
    print("  MODULE A: Field-Level Accuracy Breakdown")
    print("=" * 70)

    field_stats = defaultdict(lambda: {
        "total": 0, "exact_match": 0, "char_acc_sum": 0.0,
        "confidence_sum": 0.0, "confidence_count": 0,
        "errors": [], "correct_confidences": [], "incorrect_confidences": [],
    })

    for r in all_results:
        expected = r["expected"]
        actual = r["actual"]
        confidence = actual.get("confidence", {})

        fields = PASSPORT_FIELDS if r["doc_type"] == "passport" else VISA_FIELDS

        for field in fields:
            exp_val = expected.get(field, "")
            if exp_val == "":  # Skip fields not in ground truth
                continue

            act_val = actual.get(field, "")
            stats = field_stats[field]
            stats["total"] += 1

            is_match = (exp_val.strip() == (act_val or "").strip())
            if is_match:
                stats["exact_match"] += 1

            stats["char_acc_sum"] += char_accuracy(exp_val, act_val or "")

            conf = confidence.get(field, 0)
            if conf > 0 or act_val:
                stats["confidence_sum"] += conf
                stats["confidence_count"] += 1
                if is_match:
                    stats["correct_confidences"].append(conf)
                else:
                    stats["incorrect_confidences"].append(conf)

            if not is_match:
                stats["errors"].append({
                    "label": r["label"],
                    "expected": exp_val,
                    "actual": act_val,
                    "error_type": classify_error(exp_val, act_val),
                })

    # Print table
    headers = ["Field", "Accuracy", "Char Acc", "Avg Conf", "Top Error Type", "N"]
    rows = []
    for field in sorted(field_stats.keys()):
        s = field_stats[field]
        acc = f"{s['exact_match']}/{s['total']} ({100*s['exact_match']/s['total']:.0f}%)" if s["total"] else "N/A"
        char_a = f"{100*s['char_acc_sum']/s['total']:.1f}%" if s["total"] else "N/A"
        avg_conf = f"{s['confidence_sum']/s['confidence_count']:.0f}" if s["confidence_count"] else "N/A"

        error_types = Counter(e["error_type"] for e in s["errors"])
        top_err = error_types.most_common(1)[0][0] if error_types else "—"

        rows.append([field, acc, char_a, avg_conf, top_err, str(s["total"])])

    print_table(headers, rows)

    # Detail: failing fields
    print("\n  ── Detailed Errors ──")
    any_errors = False
    for field in sorted(field_stats.keys()):
        for err in field_stats[field]["errors"]:
            any_errors = True
            print(f"    {field:20s} [{err['label'][:30]}]")
            print(f"      Expected: {err['expected']!r}")
            print(f"      Actual:   {err['actual']!r}")
            print(f"      Type:     {err['error_type']}")
    if not any_errors:
        print("    (no errors)")

    return dict(field_stats)


# ═══════════════════════════════════════════════════════════════
# MODULE B: MRZ Reliability Audit
# ═══════════════════════════════════════════════════════════════

def module_b_mrz_reliability(passport_results: list[dict]) -> dict:
    """Audit MRZ checksum reliability."""
    print("\n" + "=" * 70)
    print("  MODULE B: MRZ Reliability Audit")
    print("=" * 70)

    mrz_fields = ["passport_no", "date_of_birth", "expiry_date"]

    stats = {
        "total_fields": 0,
        "checksum_pass": 0,
        "checksum_fail": 0,
        "checksum_na": 0,
        "pass_and_correct": 0,
        "pass_and_wrong": 0,
        "fail_and_correct": 0,
        "fail_and_wrong": 0,
        "per_field": defaultdict(lambda: {
            "pass": 0, "fail": 0, "na": 0,
            "pass_correct": 0, "pass_wrong": 0,
            "fail_correct": 0, "fail_wrong": 0,
        }),
    }

    for r in passport_results:
        actual = r["actual"]
        expected = r["expected"]
        checksums = actual.get("_mrz_checksums", {})

        for field in mrz_fields:
            exp_val = expected.get(field, "")
            if exp_val == "":
                continue

            act_val = actual.get(field, "")
            is_correct = (exp_val.strip() == (act_val or "").strip())
            chk = checksums.get(field)

            stats["total_fields"] += 1
            pf = stats["per_field"][field]

            if chk is True:
                stats["checksum_pass"] += 1
                pf["pass"] += 1
                if is_correct:
                    stats["pass_and_correct"] += 1
                    pf["pass_correct"] += 1
                else:
                    stats["pass_and_wrong"] += 1
                    pf["pass_wrong"] += 1
            elif chk is False:
                stats["checksum_fail"] += 1
                pf["fail"] += 1
                if is_correct:
                    stats["fail_and_correct"] += 1
                    pf["fail_correct"] += 1
                else:
                    stats["fail_and_wrong"] += 1
                    pf["fail_wrong"] += 1
            else:
                stats["checksum_na"] += 1
                pf["na"] += 1

    # Summary
    total = stats["total_fields"]
    print(f"\n  Total MRZ-checkable fields evaluated: {total}")
    print(f"  Checksum PASS:  {stats['checksum_pass']} ({100*stats['checksum_pass']/total:.0f}%)" if total else "")
    print(f"  Checksum FAIL:  {stats['checksum_fail']} ({100*stats['checksum_fail']/total:.0f}%)" if total else "")
    print(f"  Checksum N/A:   {stats['checksum_na']} ({100*stats['checksum_na']/total:.0f}%)" if total else "")

    # Precision / Recall
    # Precision: of all checksum PASS, how many are actually correct?
    if stats["checksum_pass"]:
        precision = stats["pass_and_correct"] / stats["checksum_pass"]
        print(f"\n  MRZ Checksum Precision (pass → correct): {precision:.2%}")
        print(f"    Pass + Correct: {stats['pass_and_correct']}")
        print(f"    Pass + Wrong:   {stats['pass_and_wrong']}")
    else:
        precision = 0.0
        print("\n  (No checksum passes to evaluate precision)")

    # Recall: of all correct values, how many had checksum pass?
    total_correct = stats["pass_and_correct"] + stats["fail_and_correct"]
    if total_correct:
        recall = stats["pass_and_correct"] / total_correct
        print(f"\n  MRZ Checksum Recall (correct → pass): {recall:.2%}")
        print(f"    Correct + Pass: {stats['pass_and_correct']}")
        print(f"    Correct + Fail: {stats['fail_and_correct']}")
    else:
        recall = 0.0

    # Interesting case: checksum fails but value is correct
    if stats["fail_and_correct"]:
        print(f"\n  ⚠ Checksum FAIL but value CORRECT: {stats['fail_and_correct']} cases")
        print("    → Suggests OCR read the value right but check digit wrong")

    # Per-field breakdown
    print("\n  ── Per-Field MRZ Breakdown ──")
    headers = ["Field", "Pass", "Fail", "N/A", "Pass+OK", "Pass+Err", "Fail+OK"]
    rows = []
    for field in mrz_fields:
        pf = stats["per_field"][field]
        rows.append([field, pf["pass"], pf["fail"], pf["na"],
                      pf["pass_correct"], pf["pass_wrong"], pf["fail_correct"]])
    print_table(headers, rows)

    # Collision risk analysis
    print("\n  ── Passport Number Correction Collision Risk ──")
    print("  If we auto-correct passport_no with checksum, how many")
    print("  substitution variants share the same check digit?")
    ocr = OCRService()
    for r in passport_results:
        pp_no = r["expected"].get("passport_no", "")
        if not pp_no:
            continue
        # Compute check digit
        check = ocr._mrz_check_digit(pp_no.ljust(9, "<")[:9])
        # Count how many depth-1 substitutions also produce the same check digit
        subs = {"O": "0", "0": "O", "I": "1", "1": "I", "S": "5", "5": "S", "B": "8", "8": "B"}
        collisions = 0
        for i, ch in enumerate(pp_no[:9]):
            if ch.upper() in subs:
                candidate = pp_no[:i] + subs[ch.upper()] + pp_no[i+1:]
                cand_check = ocr._mrz_check_digit(candidate.ljust(9, "<")[:9])
                if cand_check == check and candidate != pp_no:
                    collisions += 1
        total_swappable = sum(1 for ch in pp_no[:9] if ch.upper() in subs)
        print(f"    {pp_no:12s}  check={check}  swappable_chars={total_swappable}  collisions={collisions}")

    stats["precision"] = precision
    stats["recall"] = recall if total_correct else None
    return stats


# ═══════════════════════════════════════════════════════════════
# MODULE C: Confidence Calibration Audit
# ═══════════════════════════════════════════════════════════════

def module_c_confidence_calibration(all_results: list[dict]) -> dict:
    """Audit whether confidence scores correlate with correctness."""
    print("\n" + "=" * 70)
    print("  MODULE C: Confidence Calibration Audit")
    print("=" * 70)

    buckets = {
        "90-100": {"total": 0, "correct": 0, "conf_sum": 0.0},
        "70-89":  {"total": 0, "correct": 0, "conf_sum": 0.0},
        "50-69":  {"total": 0, "correct": 0, "conf_sum": 0.0},
        "0-49":   {"total": 0, "correct": 0, "conf_sum": 0.0},
    }

    raw_points = []  # (confidence, is_correct)

    for r in all_results:
        expected = r["expected"]
        actual = r["actual"]
        confidence = actual.get("confidence", {})

        fields = PASSPORT_FIELDS if r["doc_type"] == "passport" else VISA_FIELDS

        for field in fields:
            exp_val = expected.get(field, "")
            if exp_val == "":
                continue

            act_val = actual.get(field, "")
            conf = confidence.get(field, 0)
            is_correct = (exp_val.strip() == (act_val or "").strip())

            raw_points.append((conf, is_correct))

            if conf >= 90:
                bucket = buckets["90-100"]
            elif conf >= 70:
                bucket = buckets["70-89"]
            elif conf >= 50:
                bucket = buckets["50-69"]
            else:
                bucket = buckets["0-49"]

            bucket["total"] += 1
            if is_correct:
                bucket["correct"] += 1
            bucket["conf_sum"] += conf

    # Print calibration table
    print("\n  ── Confidence Buckets ──")
    headers = ["Bucket", "Total", "Correct", "Accuracy", "Avg Conf", "CalibErr"]
    rows = []
    for name in ["90-100", "70-89", "50-69", "0-49"]:
        b = buckets[name]
        if b["total"] == 0:
            rows.append([name, 0, 0, "N/A", "N/A", "N/A"])
            continue
        acc = b["correct"] / b["total"]
        avg_c = b["conf_sum"] / b["total"]
        # Calibration error: |avg_confidence - accuracy|
        cal_err = abs(avg_c / 100 - acc)
        rows.append([
            name, b["total"], b["correct"],
            f"{100*acc:.0f}%", f"{avg_c:.0f}",
            f"{cal_err:.2f}",
        ])
    print_table(headers, rows)

    # Diagnose
    high_conf_wrong = sum(1 for c, ok in raw_points if c >= 80 and not ok)
    low_conf_right = sum(1 for c, ok in raw_points if c < 50 and ok)
    total_evaluated = len(raw_points)

    print(f"\n  False high-confidence (conf≥80 but wrong): {high_conf_wrong}/{total_evaluated}")
    print(f"  False low-confidence (conf<50 but right):  {low_conf_right}/{total_evaluated}")

    # Overall calibration assessment
    if high_conf_wrong > total_evaluated * 0.1:
        assessment = "OVERCONFIDENT"
    elif low_conf_right > total_evaluated * 0.1:
        assessment = "UNDERCONFIDENT"
    else:
        assessment = "WELL-CALIBRATED"
    print(f"\n  Overall assessment: {assessment}")

    return {
        "buckets": {k: dict(v) for k, v in buckets.items()},
        "assessment": assessment,
        "false_high": high_conf_wrong,
        "false_low": low_conf_right,
        "total": total_evaluated,
    }


# ═══════════════════════════════════════════════════════════════
# MODULE D: Error Taxonomy
# ═══════════════════════════════════════════════════════════════

def module_d_error_taxonomy(all_results: list[dict]) -> dict:
    """Classify every error into categories."""
    print("\n" + "=" * 70)
    print("  MODULE D: Error Taxonomy")
    print("=" * 70)

    error_categories = Counter()
    total_evaluated = 0
    total_errors = 0

    for r in all_results:
        expected = r["expected"]
        actual = r["actual"]
        fields = PASSPORT_FIELDS if r["doc_type"] == "passport" else VISA_FIELDS

        for field in fields:
            exp_val = expected.get(field, "")
            if exp_val == "":
                continue
            total_evaluated += 1

            act_val = actual.get(field, "")
            if exp_val.strip() != (act_val or "").strip():
                total_errors += 1
                err_type = classify_error(exp_val, act_val or "")
                error_categories[err_type] += 1

    print(f"\n  Total fields evaluated: {total_evaluated}")
    print(f"  Total errors: {total_errors}")
    print(f"  Error rate: {100*total_errors/total_evaluated:.1f}%\n" if total_evaluated else "")

    if error_categories:
        headers = ["Error Category", "Count", "% of Errors", "% of Total"]
        rows = []
        for cat, count in error_categories.most_common():
            pct_err = f"{100*count/total_errors:.1f}%" if total_errors else "N/A"
            pct_tot = f"{100*count/total_evaluated:.1f}%" if total_evaluated else "N/A"
            rows.append([cat, count, pct_err, pct_tot])
        print_table(headers, rows)
    else:
        print("  No errors found!")

    return {
        "total_evaluated": total_evaluated,
        "total_errors": total_errors,
        "categories": dict(error_categories),
    }


# ═══════════════════════════════════════════════════════════════
# MODULE E: Robustness Sensitivity Test
# ═══════════════════════════════════════════════════════════════

def module_e_robustness(ocr: OCRService, passport_results: list[dict]) -> dict:
    """Test pipeline robustness to synthetic image perturbations."""
    print("\n" + "=" * 70)
    print("  MODULE E: Robustness Sensitivity Test")
    print("=" * 70)

    try:
        import cv2
        import numpy as np
        from PIL import Image
    except ImportError:
        print("  ⚠ OpenCV not available — skipping robustness tests")
        return {}

    # Perturbation functions
    def rotate_image(img_path: str, angle: float) -> str:
        img = cv2.imread(img_path)
        h, w = img.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rotated = cv2.warpAffine(img, M, (w, h), borderValue=(255, 255, 255))
        out = os.path.join(TEMP_DIR, f"rot_{angle}_{os.path.basename(img_path)}")
        cv2.imwrite(out, rotated)
        return out

    def blur_image(img_path: str, ksize: int) -> str:
        img = cv2.imread(img_path)
        blurred = cv2.GaussianBlur(img, (ksize, ksize), 0)
        out = os.path.join(TEMP_DIR, f"blur_{ksize}_{os.path.basename(img_path)}")
        cv2.imwrite(out, blurred)
        return out

    def brightness_image(img_path: str, factor: float) -> str:
        img = cv2.imread(img_path).astype(np.float32)
        img = np.clip(img * factor, 0, 255).astype(np.uint8)
        out = os.path.join(TEMP_DIR, f"bright_{factor:.1f}_{os.path.basename(img_path)}")
        cv2.imwrite(out, img)
        return out

    def contrast_image(img_path: str, factor: float) -> str:
        img = cv2.imread(img_path).astype(np.float32)
        mean = np.mean(img)
        img = np.clip(mean + (img - mean) * factor, 0, 255).astype(np.uint8)
        out = os.path.join(TEMP_DIR, f"contrast_{factor:.1f}_{os.path.basename(img_path)}")
        cv2.imwrite(out, img)
        return out

    TEMP_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "_benchmark_temp")
    os.makedirs(TEMP_DIR, exist_ok=True)

    perturbations = {
        "baseline":       lambda p: p,
        "rotate_+2°":     lambda p: rotate_image(p, 2),
        "rotate_-2°":     lambda p: rotate_image(p, -2),
        "rotate_+5°":     lambda p: rotate_image(p, 5),
        "rotate_-5°":     lambda p: rotate_image(p, -5),
        "blur_k3":        lambda p: blur_image(p, 3),
        "blur_k5":        lambda p: blur_image(p, 5),
        "bright_+20%":    lambda p: brightness_image(p, 1.2),
        "bright_-20%":    lambda p: brightness_image(p, 0.8),
        "contrast_+20%":  lambda p: contrast_image(p, 1.2),
        "contrast_-20%":  lambda p: contrast_image(p, 0.8),
    }

    # Use first 3 passport images only (speed)
    test_cases = passport_results[:3]

    # Key fields to track
    key_fields = ["passport_no", "full_name", "date_of_birth", "expiry_date"]

    results = {}
    for pert_name, pert_fn in perturbations.items():
        correct = 0
        total = 0
        print(f"  Testing: {pert_name:20s} ... ", end="", flush=True)

        for tc in test_cases:
            filepath = os.path.join(IMG_DIR, tc["file"])
            if not os.path.exists(filepath):
                continue

            try:
                perturbed_path = pert_fn(filepath)
                actual = ocr.parse_passport(perturbed_path)

                for field in key_fields:
                    exp = tc["expected"].get(field, "")
                    if exp == "":
                        continue
                    total += 1
                    if exp.strip() == (actual.get(field, "") or "").strip():
                        correct += 1
            except Exception as e:
                print(f"[ERR: {e}]", end="")

        acc = correct / total if total else 0
        results[pert_name] = {"correct": correct, "total": total, "accuracy": acc}
        print(f"{correct}/{total} ({100*acc:.0f}%)")

    # Cleanup temp files
    try:
        import shutil
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    except Exception:
        pass

    # Degradation summary
    baseline_acc = results.get("baseline", {}).get("accuracy", 0)
    print(f"\n  ── Degradation vs Baseline ({100*baseline_acc:.0f}%) ──")
    headers = ["Perturbation", "Accuracy", "Delta"]
    rows = []
    for name, r in results.items():
        delta = r["accuracy"] - baseline_acc
        delta_str = f"{100*delta:+.0f}pp" if name != "baseline" else "—"
        rows.append([name, f"{100*r['accuracy']:.0f}%", delta_str])
    print_table(headers, rows)

    return results


# ═══════════════════════════════════════════════════════════════
# MODULE F: Performance Profiling
# ═══════════════════════════════════════════════════════════════

def module_f_performance(ocr: OCRService) -> dict:
    """Profile processing time per pipeline stage."""
    print("\n" + "=" * 70)
    print("  MODULE F: Performance Profiling")
    print("=" * 70)

    import types
    from PIL import Image, ImageFilter, ImageEnhance
    import pytesseract

    timings = defaultdict(list)

    # We instrument by wrapping key methods with timing
    test_cases = [tc for tc in ALL_GROUND_TRUTH if os.path.exists(os.path.join(IMG_DIR, tc["file"]))][:4]

    for tc in test_cases:
        filepath = os.path.join(IMG_DIR, tc["file"])
        label = tc["label"][:30]
        parse_fn = ocr.parse_passport if tc["doc_type"] == "passport" else ocr.parse_visa

        # Stage 1: Preprocessing
        t0 = time.perf_counter()
        img = ocr._preprocess_image(filepath)
        t_preprocess = time.perf_counter() - t0

        # Stage 2: Raw OCR (visual zone)
        t0 = time.perf_counter()
        text = ""
        for psm in ["6", "3", "4"]:
            try:
                candidate = pytesseract.image_to_string(img, lang="eng", config=f"--psm {psm}")
                if len(candidate) > len(text):
                    text = candidate
            except Exception:
                continue
        t_visual_ocr = time.perf_counter() - t0

        # Stage 3: MRZ OCR (multipass)
        t0 = time.perf_counter()
        if tc["doc_type"] == "passport":
            mrz_data = ocr._parse_mrz(text)
            if not mrz_data.get("passport_no") or not mrz_data.get("expiry_date"):
                try:
                    ocr._ocr_mrz_multipass(img)
                except Exception:
                    pass
        t_mrz = time.perf_counter() - t0

        # Stage 4: Parsing / extraction
        t0 = time.perf_counter()
        _ = parse_fn(filepath)
        t_total = time.perf_counter() - t0

        # t_parsing ≈ t_total - (t_preprocess + t_visual_ocr + t_mrz)
        # Note: t_total includes redundant preprocess+ocr, so it's an upper bound
        t_parsing = max(0, t_total - t_preprocess - t_visual_ocr)

        timings["preprocess"].append(t_preprocess)
        timings["visual_ocr"].append(t_visual_ocr)
        timings["mrz_ocr"].append(t_mrz)
        timings["total"].append(t_total)
        timings["parsing_overhead"].append(t_parsing)

        print(f"  {label:30s}  total={t_total:.2f}s  "
              f"preproc={t_preprocess:.2f}s  vis_ocr={t_visual_ocr:.2f}s  "
              f"mrz={t_mrz:.2f}s")

    # Summary
    print(f"\n  ── Average Timings (n={len(test_cases)}) ──")
    headers = ["Stage", "Avg (s)", "Min (s)", "Max (s)", "% of Total"]
    rows = []
    avg_total = sum(timings["total"]) / len(timings["total"]) if timings["total"] else 1
    for stage in ["preprocess", "visual_ocr", "mrz_ocr", "parsing_overhead", "total"]:
        vals = timings[stage]
        if vals:
            avg = sum(vals) / len(vals)
            pct = f"{100*avg/avg_total:.0f}%" if stage != "total" else "100%"
            rows.append([stage, f"{avg:.3f}", f"{min(vals):.3f}", f"{max(vals):.3f}", pct])
    print_table(headers, rows)

    # Identify heaviest
    stage_avgs = {stage: sum(timings[stage]) / len(timings[stage])
                  for stage in ["preprocess", "visual_ocr", "mrz_ocr", "parsing_overhead"]
                  if timings[stage]}
    heaviest = max(stage_avgs, key=stage_avgs.get) if stage_avgs else "unknown"
    print(f"\n  Heaviest component: {heaviest} ({stage_avgs.get(heaviest, 0):.3f}s avg)")

    return dict(timings)


# ═══════════════════════════════════════════════════════════════
# MAIN RUNNER
# ═══════════════════════════════════════════════════════════════

def run_ocr_extraction(ocr: OCRService) -> tuple[list[dict], list[dict]]:
    """Run OCR on all ground truth images, return results."""
    passport_results = []
    visa_results = []

    print("=" * 70)
    print("  EXTRACTING OCR DATA FROM IMAGES")
    print("=" * 70)

    for tc in ALL_GROUND_TRUTH:
        filepath = os.path.join(IMG_DIR, tc["file"])
        if not os.path.exists(filepath):
            print(f"  SKIP: {tc['file']} not found")
            continue

        label = tc["label"][:45]
        print(f"  {label:45s} ... ", end="", flush=True)

        try:
            if tc["doc_type"] == "passport":
                actual = ocr.parse_passport(filepath)
                passport_results.append({
                    "label": tc["label"],
                    "file": tc["file"],
                    "doc_type": "passport",
                    "expected": tc["expected"],
                    "actual": actual,
                })
            else:
                actual = ocr.parse_visa(filepath)
                visa_results.append({
                    "label": tc["label"],
                    "file": tc["file"],
                    "doc_type": "visa",
                    "expected": tc["expected"],
                    "actual": actual,
                })
            print("OK")
        except Exception as e:
            print(f"ERR: {e}")

    return passport_results, visa_results


def print_final_summary(field_stats, mrz_stats, calib_stats, error_stats, robust_stats, perf_stats):
    """Print ranked improvement opportunities."""
    print("\n" + "═" * 70)
    print("  FINAL SUMMARY — RANKED IMPROVEMENT OPPORTUNITIES")
    print("═" * 70)

    bottlenecks = []

    # 1. Accuracy bottleneck — which field has worst accuracy?
    if field_stats:
        print("\n  ── 1. Accuracy Bottleneck Ranking ──")
        field_acc = []
        for field, s in field_stats.items():
            if s["total"] > 0:
                acc = s["exact_match"] / s["total"]
                field_acc.append((field, acc, s["total"], s["exact_match"]))
        field_acc.sort(key=lambda x: x[1])
        for field, acc, total, match in field_acc:
            bar = "█" * int(acc * 20) + "░" * (20 - int(acc * 20))
            status = "✓" if acc >= 1.0 else "⚠" if acc >= 0.8 else "✗"
            print(f"    {status} {field:20s} {bar} {100*acc:5.1f}%  ({match}/{total})")
            if acc < 1.0:
                bottlenecks.append(f"Field '{field}' accuracy: {100*acc:.0f}%")

    # 2. MRZ reliability signal strength
    if mrz_stats:
        p = mrz_stats.get("precision", 0)
        r = mrz_stats.get("recall")
        print(f"\n  ── 2. MRZ Checksum Reliability ──")
        print(f"    Precision: {p:.2%}" if p else "    Precision: N/A")
        print(f"    Recall:    {r:.2%}" if r else "    Recall: N/A")
        strength = "STRONG" if (p or 0) >= 0.95 else "MODERATE" if (p or 0) >= 0.80 else "WEAK"
        print(f"    Signal strength: {strength}")

    # 3. Confidence calibration
    if calib_stats:
        print(f"\n  ── 3. Confidence Calibration ──")
        print(f"    Assessment: {calib_stats['assessment']}")
        print(f"    False high-confidence: {calib_stats['false_high']}/{calib_stats['total']}")
        print(f"    False low-confidence:  {calib_stats['false_low']}/{calib_stats['total']}")

    # 4. Error distribution
    if error_stats and error_stats.get("categories"):
        print(f"\n  ── 4. Error Distribution ──")
        print(f"    Error rate: {100*error_stats['total_errors']/error_stats['total_evaluated']:.1f}%")
        for cat, count in sorted(error_stats["categories"].items(), key=lambda x: -x[1]):
            print(f"    {cat:30s}: {count}")

    # 5. Robustness
    if robust_stats:
        baseline = robust_stats.get("baseline", {}).get("accuracy", 0)
        print(f"\n  ── 5. Robustness Summary ──")
        print(f"    Baseline accuracy: {100*baseline:.0f}%")
        worst = min((v["accuracy"] for k, v in robust_stats.items() if k != "baseline"),
                    default=baseline)
        worst_name = min((k for k, v in robust_stats.items() if k != "baseline"),
                         key=lambda k: robust_stats[k]["accuracy"], default="—")
        drop = baseline - worst
        print(f"    Worst degradation: {100*drop:.0f}pp ({worst_name})")

    # 6. Performance
    if perf_stats and perf_stats.get("total"):
        avg_total = sum(perf_stats["total"]) / len(perf_stats["total"])
        print(f"\n  ── 6. Performance ──")
        print(f"    Average processing time: {avg_total:.2f}s per image")

    print(f"\n  ── Suggested Optimization Priority ──")
    priority = 1
    if bottlenecks:
        for bn in bottlenecks[:3]:
            print(f"    {priority}. {bn}")
            priority += 1
    if error_stats and error_stats.get("categories"):
        top_cat = max(error_stats["categories"], key=error_stats["categories"].get)
        print(f"    {priority}. Address '{top_cat}' errors ({error_stats['categories'][top_cat]} occurrences)")
        priority += 1
    if robust_stats:
        baseline_acc = robust_stats.get("baseline", {}).get("accuracy", 1)
        worst_pert = min((k for k in robust_stats if k != "baseline"),
                         key=lambda k: robust_stats[k]["accuracy"], default=None)
        if worst_pert and robust_stats[worst_pert]["accuracy"] < baseline_acc - 0.1:
            print(f"    {priority}. Improve robustness to {worst_pert}")
            priority += 1

    print(f"\n{'═' * 70}")


# ═══════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("═" * 70)
    print("  OCR PIPELINE BENCHMARK — Measurement-Driven Evaluation")
    print("  Timestamp: " + time.strftime("%Y-%m-%d %H:%M:%S"))
    print("═" * 70)

    # Check images exist
    missing = [tc["file"] for tc in ALL_GROUND_TRUTH
               if not os.path.exists(os.path.join(IMG_DIR, tc["file"]))]
    if missing:
        print(f"\n  ⚠ Missing {len(missing)} image(s):")
        for f in missing:
            print(f"    - {f}")
        if len(missing) == len(ALL_GROUND_TRUTH):
            print("\n  FATAL: No images found. Exiting.")
            sys.exit(1)

    ocr = OCRService()

    # Run extraction
    passport_results, visa_results = run_ocr_extraction(ocr)
    all_results = passport_results + visa_results

    if not all_results:
        print("\n  FATAL: No results produced. Exiting.")
        sys.exit(1)

    # Run all modules
    field_stats = module_a_field_accuracy(all_results)
    mrz_stats = module_b_mrz_reliability(passport_results)
    calib_stats = module_c_confidence_calibration(all_results)
    error_stats = module_d_error_taxonomy(all_results)
    robust_stats = module_e_robustness(ocr, passport_results)
    perf_stats = module_f_performance(ocr)

    # Final summary
    print_final_summary(field_stats, mrz_stats, calib_stats, error_stats, robust_stats, perf_stats)

    # Save raw results as JSON
    report_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(report_dir, exist_ok=True)
    report_path = os.path.join(report_dir, "benchmark_report.json")
    try:
        report = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "num_passports": len(passport_results),
            "num_visas": len(visa_results),
            "error_taxonomy": error_stats,
            "confidence_calibration": calib_stats,
            "mrz_reliability": {
                "precision": mrz_stats.get("precision"),
                "recall": mrz_stats.get("recall"),
                "total_fields": mrz_stats.get("total_fields"),
            },
        }
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print(f"\n  Report saved: {report_path}")
    except Exception as e:
        print(f"\n  (Report save failed: {e})")

    print("\n  BENCHMARK COMPLETE.\n")
