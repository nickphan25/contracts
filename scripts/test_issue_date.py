"""Test the passport issue_date extraction against the actual raw text."""
import sys
import re
sys.path.insert(0, '.')

# Actual raw text from OCR
raw_text = """y¥ Lt ARA/NEI MONGOL ~~ 13 3A/MAR 202 lh.
a 2E IA Mace of ise ANI HE /Date of expiry x
a ARA/NET MONGOL 12 3A/MAR 2030 sunt ES"""

print("=== Testing issue_date regex ===")
print(f"Raw text snippet:\n{raw_text}\n")

# Test: find the ARA/ + date pattern
# The raw text has: ARA/NEI MONGOL ~~ 13 3A/MAR 202 lh.
# We need: dd=13, month_noise=3A, mmm=MAR, yyyy=202

# Pattern 1: ARA/ followed by place, then ~~ or similar, then date
m = re.search(
    r'ARA/[A-Z\s]+?[~\s]+(\d{1,2})\s+\dA/([A-Z]{3})\s+(\d{3,4})',
    raw_text
)
print(f"Pattern 1 (tight): {m.groups() if m else 'No match'}")

# Pattern 2: more relaxed - find DD \dA/MMM \d{3,4} anywhere
m = re.search(
    r'(\d{1,2})\s+\dA/([A-Z]{3})\s+(\d{3,4})',
    raw_text
)
print(f"Pattern 2 (relaxed): {m.groups() if m else 'No match'}")

# Pattern 3: even more specific
for line in raw_text.split('\n'):
    m = re.search(r'(\d{1,2})\s+\dA/([A-Z]{3})\s+(\d{3,4})', line)
    if m:
        print(f"Found in line: '{line.strip()}'")
        print(f"  Groups: dd={m.group(1)}, mmm={m.group(2)}, yyyy={m.group(3)}")
        yyyy = m.group(3)
        if len(yyyy) == 3:
            yyyy += '0'
        print(f"  Normalized date: {m.group(1)} {m.group(2)} {yyyy}")

# Test with OCRService
from app.services.ocr_service import OCRService
svc = OCRService()
result = svc._extract_visual_zone(raw_text)
print(f"\n_extract_visual_zone result:")
for k, v in sorted(result.items()):
    if v:
        print(f"  {k}: '{v}'")
