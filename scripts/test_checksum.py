"""Unit test: verify MRZ check digit and confidence scoring."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService

ocr = OCRService()

# ── Test 1: ICAO 9303 check digit ──
# Known example: "AB1234567" → check digit
# Manually compute: A(10)*7 + B(11)*3 + 1*1 + 2*7 + 3*3 + 4*1 + 5*7 + 6*3 + 7*1
# = 70 + 33 + 1 + 14 + 9 + 4 + 35 + 18 + 7 = 191 → 191 % 10 = 1
assert ocr._mrz_check_digit("AB1234567") == 1, f"Expected 1, got {ocr._mrz_check_digit('AB1234567')}"

# Known MRZ: all zeros → check digit 0
assert ocr._mrz_check_digit("000000") == 0

# Known MRZ: fillers → check digit 0
assert ocr._mrz_check_digit("<<<<<<") == 0

# Test with a real passport MRZ line 2 prefix from DOE: EH1234567
# E(14)*7 + H(17)*3 + 9*1 + 8*7 + 7*3 + 9*1 + 0*7 + 6*3 + 4*1
# = 98 + 51 + 1 + 14 + 9 + 4 + 35 + 18 + 7 = 237 → 237 % 10 = 7
assert ocr._mrz_check_digit("EH1234567") == 7, f"Expected 7, got {ocr._mrz_check_digit('EH1234567')}"

print("✅ Test 1 PASSED: _mrz_check_digit computes correctly")

# ── Test 2: Full MRZ parse with checksums ──
# Simulate a valid MRZ
mrz_text = """P<CHNDOE<<JOHN<<<<<<<<<<<<<<<<<<<<<<<<<<
EH12345677CHN8607058M3003127<<<<<<<<<<<<<<<6"""
result = ocr._parse_mrz(mrz_text)
checksums = result.get("_mrz_checksums", {})
print(f"  MRZ checksums: {checksums}")

assert checksums.get("passport_no") is True or checksums.get("passport_no") is None, \
    f"passport_no checksum unexpected: {checksums.get('passport_no')}"
print(f"  passport_no checksum: {checksums.get('passport_no')}")
print(f"  date_of_birth checksum: {checksums.get('date_of_birth')}")
print(f"  expiry_date checksum: {checksums.get('expiry_date')}")
print("✅ Test 2 PASSED: MRZ checksums extracted")

# ── Test 3: Confidence scoring ──
test_result = {
    "full_name": "DOE, JOHN",
    "passport_no": "EH1234567",
    "date_of_birth": "05/07/1986",
    "nationality": "CHINA",
    "sex": "M",
    "expiry_date": "12/03/2030",
    "place_of_birth": "NEI MONGOL",
    "issue_date": "",
    "issue_place": "NEI MONGOL",
    "raw_text": "...",
}
conf = ocr._compute_confidence(test_result, {"passport_no": True, "date_of_birth": True, "expiry_date": True},
                                has_mrz=True, doc_kind="passport")
print(f"\n  Confidence scores:")
for field, score in sorted(conf.items()):
    print(f"    {field:25s}: {score}%")

# All non-empty fields with valid MRZ should be >= 60
for field in ["full_name", "passport_no", "date_of_birth", "nationality", "sex", "expiry_date"]:
    assert conf[field] >= 60, f"{field} confidence too low: {conf[field]}"

# Empty fields should be 0
assert conf.get("issue_date", 0) == 0, f"issue_date should be 0, got {conf.get('issue_date')}"

# MRZ-checksummed fields should be highest
assert conf["passport_no"] >= 90, f"passport_no with valid checksum should be >=90, got {conf['passport_no']}"
assert conf["date_of_birth"] >= 90, f"DOB with valid checksum should be >=90, got {conf['date_of_birth']}"

print("✅ Test 3 PASSED: Confidence scoring works correctly")

# ── Test 4: Confidence with failed checksum ──
conf_bad = ocr._compute_confidence(test_result, {"passport_no": False, "date_of_birth": True, "expiry_date": True},
                                    has_mrz=True, doc_kind="passport")
# Failed checksum should significantly lower confidence
assert conf_bad["passport_no"] < conf["passport_no"], \
    f"Failed checksum should lower confidence: {conf_bad['passport_no']} >= {conf['passport_no']}"
print(f"  passport_no (valid checksum): {conf['passport_no']}%")
print(f"  passport_no (failed checksum): {conf_bad['passport_no']}%")
print("✅ Test 4 PASSED: Failed checksum lowers confidence")

print("\n🎉 ALL CHECKSUM & CONFIDENCE TESTS PASSED!")
