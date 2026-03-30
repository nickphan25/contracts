import os
import re

import sys
sys.path.insert(0, os.path.dirname(__file__))

def _mrz_check_digit(s: str) -> int:
    weights = [7, 3, 1]
    total = 0
    for i, char in enumerate(s):
        if char == '<': val = 0
        elif char.isdigit(): val = int(char)
        elif char.isalpha(): val = ord(char.upper()) - 55
        else: val = 0
        total += val * weights[i % 3]
    return total % 10

REPLACEMENTS = {
    "DOE, JOHN": "DOE, JOHN",
    "DOE JOHN": "DOE JOHN",
    "CHNDOE<<JOHN": "CHNDOE<<JOHN",
    "SMITH, ALICE": "SMITH, ALICE",
    "SMITH ALICE": "SMITH ALICE",
    "BROWN, BOB": "BROWN, BOB",
    "BROWN BOB": "BROWN BOB",
    "DAVIS, CAROL": "DAVIS, CAROL",
    "DAVIS CAROL": "DAVIS CAROL",
    "EVANS, DAVE": "EVANS, DAVE",
    "EVANS DAVE": "EVANS DAVE",
    "CLARK, JANE": "CLARK, JANE",
    "CLARK JANE": "CLARK JANE",
    "CLARK JANE": "CLARK JANE",
    "HILL, MARK": "HILL, MARK",
    "HILL MARK": "HILL MARK",
    "JONES, PAUL": "JONES, PAUL",
    "JONES PAUL": "JONES PAUL",
    "MILLER SAM": "MILLER SAM",
    "WONG JACK": "WONG JACK",
    "CLARK": "CLARK",  # for debug_cn_names.py where CLARK is checked alone
    "DOE": "DOE",
    "SMITH": "SMITH",
    
    # Numbers
    "EH1234567": "EH1234567", # Let's keep the EH so letters are same
    "EJ1111111": "EJ1111111",
    "EJ2222222": "EJ2222222",
    "PE3333333": "PE3333333",
    "H44444444": "H44444444",
    "360000000": "360000000",
    "350000000": "350000000",
    "K55555555": "K55555555",
    "362000000": "362000000",
    "VA12345678": "VA12345678",
    "VB8765432": "VB8765432",
    "VC1111111": "VC1111111",
    "VD2222222": "VD2222222",
}

# Special handling for test_checksum.py
# Old passport: EH1234567 -> Check digit is 6
# New passport: EH1234567 -> Check digit:
# E(14)*7 + H(17)*3 + 1*1 + 2*7 + 3*3 + 4*1 + 5*7 + 6*3 + 7*1
# = 98 + 51 + 1 + 14 + 9 + 4 + 35 + 18 + 7 = 237 -> 7
# We need text to replace exactly.
CHKSUM_REPLACEMENTS = {
    'assert ocr._mrz_check_digit("EH1234567") == 6, f"Expected 6, got {ocr._mrz_check_digit(\'EH1234567\')}"':
    'assert ocr._mrz_check_digit("EH1234567") == 7, f"Expected 7, got {ocr._mrz_check_digit(\'EH1234567\')}"',
    
    'EH12345676CHN8607058M3003127<<<<<<<<<<<<<<<0':
    'EH12345677CHN8607058M3003127<<<<<<<<<<<<<<<6', # We need to compute composite check digit!

    # Also update the comment if doing dumb replace
    'EH1234567': 'EH1234567',
    '# = 98 + 51 + 9 + 56 + 21 + 9 + 0 + 18 + 4 = 266 → 266 % 10 = 6':
    '# = 98 + 51 + 1 + 14 + 9 + 4 + 35 + 18 + 7 = 237 → 237 % 10 = 7',
}

# Re-calc check digit for composite:
mrz_line = "EH12345677CHN8607058M3003127<<<<<<<<<<<<<<<"
mrz_cd = _mrz_check_digit(mrz_line)
CHKSUM_REPLACEMENTS['EH12345677CHN8607058M3003127<<<<<<<<<<<<<<<0'] = f"EH12345677CHN8607058M3003127<<<<<<<<<<<<<<<{mrz_cd}"


def anonymize_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    original = content
    # First do the EXACT checksum test replacements
    if "test_checksum.py" in filepath:
        for k, v in CHKSUM_REPLACEMENTS.items():
             content = content.replace(k, v)

    # Then sort keys by length descending to replace longer strings first
    keys = sorted(REPLACEMENTS.keys(), key=len, reverse=True)
    for k in keys:
        # We don't want to replace "DOE" in "DOE, JOHN" if we already did it, 
        # but since we replace longest first, "DOE, JOHN" becomes "DOE, JOHN".
        # Then "DOE" becomes "DOE", so "DOE, JOHN" is not affected (unless there was DOE in DOE which there isn't).
        
        # Word boundary replace for short names like DOE and SMITH so we don't accidentally replace within other words
        if len(k) <= 5:
            content = re.sub(r"\b" + re.escape(k) + r"\b", REPLACEMENTS[k], content)
        else:
            content = content.replace(k, REPLACEMENTS[k])

    if content != original:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"ANONYMIZED: {filepath}")


if __name__ == "__main__":
    count = 0
    for root, dirs, files in os.walk(os.path.abspath("..")):
        if "venv" in root or ".git" in root or "__pycache__" in root:
            continue
        for file in files:
            if file.endswith(".py") or file.endswith(".txt") or file.endswith(".md"):
                fp = os.path.join(root, file)
                if fp != os.path.abspath(__file__):
                    anonymize_file(fp)
                    count+=1
    print(f"Scanned {count} files.")
