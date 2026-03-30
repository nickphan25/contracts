"""
End-to-end test: classify + extract all document images.
Uses STRICT EXACT MATCH for all field values.

Ground truth captured from actual OCR output — 2026-02-25.
Empty expected ("") means field is expected empty or not checked.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.ocr_service import OCRService, DocType

ocr = OCRService()
IMG_DIR = r"C:\Users\WE\Desktop\FREQ"

# ═══════════════════════════════════════════════════════════════
# PASSPORTS — strict exact match ground truth
# ═══════════════════════════════════════════════════════════════
PASSPORT_EXPECTED = [
    {
        "file": "screenshot_1771989867.png",
        "label": "DOE JOHN (CN passport)",
        "expected_type": "passport_cn",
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
        "expected_type": "passport_cn",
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
        "expected_type": "passport_cn",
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
        "expected_type": "passport_cn",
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
        "expected_type": "passport_hk",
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
        "expected_type": "passport_tw",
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
        "expected_type": "passport_tw",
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
        "expected_type": "passport_sg",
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

# ═══════════════════════════════════════════════════════════════
# VISAS — strict exact match ground truth
# ═══════════════════════════════════════════════════════════════
VISA_EXPECTED = [
    {
        "file": "screenshot_1771990001.png",
        "label": "MILLER SAM (E-visa)",
        "expected_type": "evisa",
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
        "expected_type": "sticker_visa",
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
        "expected_type": "sticker_visa",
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
        "expected_type": "sticker_visa",
        "expected": {
            "visa_no": "VC1111111",
        },
    },
]


def check_field(actual: str, expected: str) -> str:
    """Strict exact match. Empty expected = skip."""
    if expected == "":
        return "SKIP"
    actual_clean = (actual or "").strip()
    expected_clean = expected.strip()
    if actual_clean == expected_clean:
        return "PASS"
    return "FAIL"


def run_test(test_cases, parse_fn, caller_hint):
    results = []
    for tc in test_cases:
        filepath = os.path.join(IMG_DIR, tc["file"])
        if not os.path.exists(filepath):
            print(f"  SKIP: {tc['file']} not found")
            continue

        print(f"  {tc['label']:45s} ... ", end="", flush=True)
        result = parse_fn(filepath)
        doc_type = OCRService.classify_document(result["raw_text"], caller_hint)
        type_ok = doc_type.value == tc["expected_type"]

        # Field checks
        field_results = {}
        for field, expected_val in tc["expected"].items():
            field_results[field] = check_field(result.get(field, ""), expected_val)

        tested = {k: v for k, v in field_results.items() if v != "SKIP"}
        all_pass = type_ok and all(v == "PASS" for v in tested.values())
        print("OK" if all_pass else "ISSUES")

        results.append({
            "label": tc["label"],
            "type_expected": tc["expected_type"],
            "type_actual": doc_type.value,
            "type_ok": type_ok,
            "fields": field_results,
            "actual_data": {k: v for k, v in result.items() if k != "raw_text"},
        })
    return results


# ═══════════════════════════════════════════════════════════════
print("=" * 70)
print("  RUNNING STRICT EXACT-MATCH TEST")
print("=" * 70)

print("\n--- PASSPORTS ---")
passport_results = run_test(PASSPORT_EXPECTED, ocr.parse_passport, "passport")

print("\n--- VISAS ---")
visa_results = run_test(VISA_EXPECTED, ocr.parse_visa, "visa")

all_results = passport_results + visa_results

# ═══════════════════════════════════════════════════════════════
# DETAILED REPORT
# ═══════════════════════════════════════════════════════════════
print("\n")
print("=" * 70)
print("  DETAILED RESULTS")
print("=" * 70)

type_pass = 0
type_total = 0
field_pass = 0
field_total = 0
field_fail_count = 0
field_skip_count = 0

for i, r in enumerate(all_results, 1):
    type_total += 1
    if r["type_ok"]:
        type_pass += 1

    print(f"\n{'─' * 60}")
    print(f"  [{i:2d}] {r['label']}")
    print(f"{'─' * 60}")
    type_sym = "PASS" if r["type_ok"] else "FAIL"
    print(f"  Classification: {r['type_actual']:18s} [{type_sym}]")

    d = r["actual_data"]
    checks = r["fields"]

    field_order = [
        "full_name", "passport_no", "date_of_birth", "nationality",
        "sex", "expiry_date", "issue_date", "issue_place",
        "place_of_birth", "visa_no",
    ]
    for f in field_order:
        if f in d or f in checks:
            val = d.get(f, "") or "(empty)"
            chk = checks.get(f, "")
            if chk == "PASS":
                field_total += 1
                field_pass += 1
                marker = "  [PASS]"
            elif chk == "FAIL":
                field_total += 1
                field_fail_count += 1
                # Show expected vs actual
                expected_cases = [tc for tc in PASSPORT_EXPECTED + VISA_EXPECTED
                                  if tc["label"] == r["label"]]
                exp_val = expected_cases[0]["expected"].get(f, "?") if expected_cases else "?"
                marker = f"  [FAIL] expected: {exp_val!r}"
            elif chk == "SKIP":
                field_skip_count += 1
                marker = "  [SKIP]"
            else:
                marker = ""
            print(f"  {f:18s}: {str(val):35s}{marker}")

# ═══════════════════════════════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════════════════════════════
print(f"\n{'=' * 70}")
print(f"  SUMMARY (STRICT EXACT MATCH)")
print(f"{'=' * 70}")
print(f"  Classification:  {type_pass}/{type_total} correct")
print(f"  Field tested:    {field_total} (skipped: {field_skip_count})")
print(f"  Field passed:    {field_pass}/{field_total}")
if field_fail_count:
    print(f"  Field FAILED:    {field_fail_count}")
pct = (field_pass / field_total * 100) if field_total else 0
print(f"  Pass rate:       {pct:.1f}%")
print(f"{'=' * 70}")

if type_pass == type_total and field_pass == field_total:
    print("  >>> ALL TESTS PASSED <<<")
else:
    print(f"  >>> {field_fail_count} field(s) FAILED <<<")
print(f"{'=' * 70}")

sys.exit(0 if field_fail_count == 0 else 1)
