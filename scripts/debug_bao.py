"""Quick debug: dump DOE JOHN passport MRZ lines"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService
ocr = OCRService()
result = ocr.parse_passport(r"C:\Users\WE\Desktop\FREQ\screenshot_1771989867.png")
raw = result.get("raw_text", "")

# Show MRZ candidate lines
lines = raw.strip().split("\n")
print("=== MRZ candidate analysis ===")
for i, line in enumerate(lines):
    cleaned = line.strip().replace(" ", "")
    cleaned_mrz = re.sub(r'[;:\'"{}()\[\]|]', '', cleaned)
    has_lt = "<" in cleaned
    mrz2_match = bool(re.match(r'[A-Z0-9]{9}\d[A-Z]{3}\d{6}', cleaned_mrz)) if len(cleaned_mrz) >= 30 else False
    if has_lt or mrz2_match or len(cleaned) >= 35:
        print(f"  Line {i:3d} (len={len(cleaned):3d}, <={has_lt}, mrz2={mrz2_match}): {cleaned[:80]}")

print(f"\n=== EXTRACTED ===")
for k, v in sorted(result.items()):
    if k != "raw_text":
        print(f"  {k:20s}: {v or '(empty)'}")
