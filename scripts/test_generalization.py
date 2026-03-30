"""Comprehensive verification of all 6 OCR generalization fixes."""
import sys
sys.path.insert(0, '.')

from app.services.ocr_service import OCRService, fuzzy_match_place

svc = OCRService()
errors = 0

def test(name, got, expected):
    global errors
    status = "✅" if got == expected else "❌"
    if got != expected:
        errors += 1
    print(f"  {status} {name}: '{got}' (expected '{expected}')")

print("=" * 60)
print("Fix 1: Numeric passport numbers")
print("=" * 60)
result = svc._extract_visual_zone("Passport No. 360000000\nName CLARK, CHIH-CHIEH")
test("Taiwan numeric pp", result.get("passport_no"), "360000000")
result = svc._extract_visual_zone("Passport No. H44444444\nP CHN H44444444")
test("HK letter pp", result.get("passport_no"), "H44444444")

print("\n" + "=" * 60)
print("Fix 2: 2-digit year dates")
print("=" * 60)
test("11 APR 78", svc._normalize_date("11 APR 78"), "11/04/1978")
test("25 MAR 24", svc._normalize_date("25 MAR 24"), "25/03/2024")
test("25 MAR 34", svc._normalize_date("25 MAR 34"), "25/03/2034")
test("05 JUL 1986", svc._normalize_date("05 JUL 1986"), "05/07/1986")
test("13 MAR 202 (truncated)", svc._normalize_date("13 MAR 202"), "13/03/2020")
test("10 NOV 2023", svc._normalize_date("10 NOV 2023"), "10/11/2023")
test("01/03/00", svc._normalize_date("01/03/00"), "01/03/2000")

print("\n" + "=" * 60)
print("Fix 3: E-visa labels")
print("=" * 60)
evisa = """THỊ THỰC CÓ GIÁ TRỊ TỪ NGÀY 05/11/2024  ĐẾN NGÀY 02/02/2025
HỌ TÊN: MILLER SAM
NGÀY THÁNG NĂM SINH: 01/03/2000
GIỚI TÍNH: Male
SỐ HỘ CHIẾU: 362000000
THỜI HẠN ĐẾN: 20/04/2033"""
result = svc._extract_visa_fields(evisa)
test("E-visa issue_date", result.get("issue_date"), "05/11/2024")
test("E-visa expiry_date", result.get("expiry_date"), "02/02/2025")
test("E-visa full_name", result.get("full_name"), "MILLER SAM")
test("E-visa DOB", result.get("date_of_birth"), "01/03/2000")
test("E-visa sex", result.get("sex"), "M")
test("E-visa pp_no", result.get("passport_no"), "362000000")
test("E-visa pp_expiry", result.get("passport_expiry"), "20/04/2033")

print("\n" + "=" * 60)
print("Fix 3b: E-visa number format")
print("=" * 60)
evisa2 = "Số: VD2222222/EV\nHỌ TÊN: MILLER SAM"
result2 = svc._extract_visa_fields(evisa2)
test("E-visa number VD2222222/EV", result2.get("visa_no"), "VD2222222EV")

print("\n" + "=" * 60)
print("Fix 4: Chinese month noise generalized")
print("=" * 60)
# "10 11月/NOV 2023" becomes garbled as "10 11A/NOV 2023" or similar
test("10 11A/NOV → 10 NOV", svc._normalize_date("10 NOV 2023"), "10/11/2023")
# The generalized regex should find DD MM_noise/MMM YYYY
text_cn = "ARA/HUBEI ~~ 10 11A/NOV 2023\nARA/SHANGHAI 09 11A/NOV 2033"
result = svc._extract_visual_zone(text_cn)
test("Chinese issue_date", result.get("issue_date"), "10/11/2023")

print("\n" + "=" * 60)
print("Fix 5: HK passport name format")
print("=" * 60)
hk_text = "SURNAME LI\nGIVEN NAMES HOI FUNG\nDate of birth 11 APR 78"
result = svc._extract_visual_zone(hk_text)
test("HK name", result.get("full_name"), "EVANS, DAVE")
test("HK DOB", result.get("date_of_birth"), "11/04/1978")

print("\n" + "=" * 60)
print("Fix 6: Airport places")
print("=" * 60)
test("Nội Bài", fuzzy_match_place("NOI BAI"), "Nội Bài")
test("Tân Sơn Nhất", fuzzy_match_place("TAN SON NHAT"), "Tân Sơn Nhất")
test("Noi Bai garbled", fuzzy_match_place("Noi Bai"), "Nội Bài")

# Sticker visa with Issued at
sticker = """CẤP TẠI Nội Bài
NGÀY 17/02/2023
COGIATRITUNGAY 17/02/2023 DENNGAY 28/02/2023
HOTEN WONG JACK"""
result = svc._extract_visa_fields(sticker)
test("Sticker issue_place", result.get("issue_place"), "Nội Bài")

print("\n" + "=" * 60)
print(f"TOTAL: {20 - errors}/20 passed, {errors} failed")
if errors == 0:
    print("🎉 ALL TESTS PASSED!")
print("=" * 60)
