"""Quick debug: dump BROWN BOB passport raw OCR text"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService
ocr = OCRService()
result = ocr.parse_passport(r"C:\Users\WE\Desktop\FREQ\screenshot_1772004308.png")
raw = result.get("raw_text", "")
print(f"=== RAW TEXT ({len(raw)} chars) ===")
print(raw[:2000])
print("=== EXTRACTED ===")
for k, v in sorted(result.items()):
    if k != "raw_text":
        print(f"  {k:20s}: {v or '(empty)'}")
