import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_service import OCRService
ocr = OCRService()
IMG_DIR = r"C:\Users\WE\Desktop\FREQ"

tests = [
    ("DAVIS CAROL", "screenshot_1772004296.png"),
    ("TSAI", "screenshot_1772004511.png"),
    ("WANG", "screenshot_1772004547.png"),
]
for label, f in tests:
    path = os.path.join(IMG_DIR, f)
    r = ocr.parse_passport(path)
    name = r["full_name"]
    ppno = r["passport_no"]
    print(f"{label}: full_name={name!r} | passport_no={ppno!r}")
