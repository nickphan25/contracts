"""Check what actual OCR text looks like for the 3 CN passports where name failed."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService

ocr = OCRService()
D = r"C:\Users\WE\Desktop\FREQ"

files = [
    ("DOE", "screenshot_1771989867.png"),
    ("SMITH", "screenshot_1772004162.png"),
    ("LIU_YD", "screenshot_1772004308.png"),
]

for label, fn in files:
    r = ocr.parse_passport(os.path.join(D, fn))
    name = r.get("full_name", "")
    raw = r.get("raw_text", "")
    print(f"=== {label} ===")
    print(f"  Extracted name: [{name}]")
    # Show lines that might contain name info
    for line in raw.split("\n"):
        line_s = line.strip()
        if not line_s:
            continue
        if any(kw in line_s.upper() for kw in ["NAME", "DOE", "SMITH", "LIU", "YUAN", "MRZ", "ARA", "P<", "PO"]):
            print(f"  >> {line_s}")
    print()
