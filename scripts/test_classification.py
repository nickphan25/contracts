"""Test document classification and extraction on all 12 test images."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.ocr_service import OCRService, DocType

ocr = OCRService()
IMG_DIR = r"C:\Users\WE\Desktop\FREQ"

# ── Test cases ──
passport_tests = [
    ("screenshot_1771989867.png", DocType.PASSPORT_CN, "DOE", "NEI MONGOL"),
    ("screenshot_1772004162.png", DocType.PASSPORT_CN, "SMITH", "JILIN"),
    ("screenshot_1772004308.png", DocType.PASSPORT_CN, "LIU", "HEILONGJIANG"),
    ("screenshot_1772004296.png", DocType.PASSPORT_CN, "LIU", "HENAN"),
    ("screenshot_1772004173.png", DocType.PASSPORT_HK, "LI", "HAINAN"),
    ("screenshot_1771989985.png", DocType.PASSPORT_TW, "CLARK", "TAICHUNG"),
    ("screenshot_1772004511.png", DocType.PASSPORT_TW, "TSAI", "TAICHUNG"),
    ("screenshot_1772004547.png", DocType.PASSPORT_SG, "WANG", "CHINA"),
]

visa_tests = [
    ("screenshot_1771990001.png", DocType.EVISA, "CLARK"),
    ("screenshot_1772002360.png", DocType.STICKER_VISA, "CLARK"),
    ("screenshot_1771989875.png", DocType.STICKER_VISA, "DOE"),
    ("screenshot_1772004183.png", DocType.STICKER_VISA, "CHEN"),
]

print("=" * 70)
print("PASSPORT TESTS")
print("=" * 70)
for filename, expected_type, name_contains, pob_contains in passport_tests:
    path = os.path.join(IMG_DIR, filename)
    if not os.path.exists(path):
        print(f"SKIP {filename} — not found")
        continue

    result = ocr.parse_passport(path)
    # Check classification from raw_text
    doc_type = OCRService.classify_document(result["raw_text"], "passport")

    ok_type = doc_type == expected_type
    ok_name = name_contains.upper() in result.get("full_name", "").upper()
    ok_pob = pob_contains.upper() in result.get("place_of_birth", "").upper()

    status = "✓" if (ok_type and ok_name) else "✗"
    print(f"\n{status} {filename}")
    print(f"  Type: {doc_type.value} {'✓' if ok_type else '✗ expected ' + expected_type.value}")
    print(f"  Name: {result.get('full_name', '')} {'✓' if ok_name else '✗ expected ' + name_contains}")
    print(f"  PP#:  {result.get('passport_no', '')}")
    print(f"  DOB:  {result.get('date_of_birth', '')}")
    print(f"  Nat:  {result.get('nationality', '')}")
    print(f"  Sex:  {result.get('sex', '')}")
    print(f"  PoB:  {result.get('place_of_birth', '')} {'✓' if ok_pob else '? expected ' + pob_contains}")
    print(f"  Exp:  {result.get('expiry_date', '')}")
    print(f"  Iss:  {result.get('issue_date', '')}")
    print(f"  IssP: {result.get('issue_place', '')}")

print("\n" + "=" * 70)
print("VISA TESTS")
print("=" * 70)
for filename, expected_type, name_contains in visa_tests:
    path = os.path.join(IMG_DIR, filename)
    if not os.path.exists(path):
        print(f"SKIP {filename} — not found")
        continue

    result = ocr.parse_visa(path)
    doc_type = OCRService.classify_document(result["raw_text"], "visa")

    ok_type = doc_type == expected_type
    ok_name = name_contains.upper() in result.get("full_name", "").upper()

    status = "✓" if (ok_type and ok_name) else "✗"
    print(f"\n{status} {filename}")
    print(f"  Type: {doc_type.value} {'✓' if ok_type else '✗ expected ' + expected_type.value}")
    print(f"  Name: {result.get('full_name', '')} {'✓' if ok_name else '✗ expected ' + name_contains}")
    print(f"  Visa#: {result.get('visa_no', '')}")
    print(f"  PP#:   {result.get('passport_no', '')}")
    print(f"  DOB:   {result.get('date_of_birth', '')}")
    print(f"  Nat:   {result.get('nationality', '')}")
    print(f"  IssD:  {result.get('issue_date', '')}")
    print(f"  ExpD:  {result.get('expiry_date', '')}")
    print(f"  IssP:  {result.get('issue_place', '')}")

print("\n" + "=" * 70)
print("DONE")
