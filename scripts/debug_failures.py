"""Debug script: dump raw OCR text for failed documents to understand patterns."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService, DocType

ocr = OCRService()
IMG_DIR = r"C:\Users\WE\Desktop\FREQ"

# Files with significant failures
debug_files = [
    ("screenshot_1772004173.png", "EVANS DAVE (HK)"),
    ("screenshot_1771989985.png", "CLARK JANE (TW)"),
    ("screenshot_1772004511.png", "HILL MARK (TW)"),
    ("screenshot_1772004547.png", "JONES PAUL (SG)"),
    ("screenshot_1771990001.png", "MILLER SAM (E-visa)"),
    ("screenshot_1772004183.png", "WONG JACK (Sticker)"),
]

for fn, label in debug_files:
    fp = os.path.join(IMG_DIR, fn)
    result = ocr.parse_passport(fp) if "pass" in label.lower() or "HK" in label or "TW" in label or "SG" in label else ocr.parse_visa(fp)
    
    print("=" * 70)
    print(f"  {label}")
    print("=" * 70)
    
    # Print extracted fields
    for k, v in sorted(result.items()):
        if k == "raw_text":
            continue
        print(f"  {k:20s}: {v or '(empty)'}")
    
    # Print first 600 chars of raw text for debugging
    raw = result.get("raw_text", "")
    print(f"\n  RAW TEXT (first 800 chars):")
    for line in raw[:800].split('\n'):
        print(f"  >> {line}")
    print()
