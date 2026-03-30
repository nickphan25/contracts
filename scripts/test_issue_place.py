"""Test visa issue_place AND passport issue_date extraction with full raw text."""
import sys
sys.path.insert(0, '.')

from app.services.ocr_service import OCRService, fuzzy_match_place

# Test fuzzy matching for garbled "Trùng Khánh"
tests = [
    ("cierm Ung Khanh", "Should match TRUNG KHANH"),
    ("Ung Khanh", "Should match TRUNG KHANH (partial)"),
    ("TRUNG KHANH", "Exact match"),
]
print("=== Fuzzy matching tests ===")
for raw, desc in tests:
    result = fuzzy_match_place(raw)
    print(f"  '{raw}' -> '{result}' ({desc})")

# Test visa extraction with actual raw text
visa_raw = """CONG HOA XA HO! CHU NGHIA VIET NAM
SOCIALIST REPUBLIC OF VIET NAM

THI THUC x6 KY HRY 'DL
VISA : ° DB 0533647 Cinauysisterets

COGIATRITUNGAY 16/01/2026 DENNGAY 30/01/2026

Good for single } multiple entries

HOTEN DOE JOHN

NGAYSINH 05/07/1986

MANG HO CHIEU COA NGC) LANUTHO Trung Quéc 36 EH1234567

cierm Ung Khanh ea 1/2026

Issuedat ss terme n rete on

006_DOE JOHN"""

svc = OCRService()
result = svc._extract_visa_fields(visa_raw)
print(f"\n=== Visa extraction ===")
for k, v in sorted(result.items()):
    if v:
        print(f"  {k}: '{v}'")
