"""Debug: test garbled patterns against PSM 3 text specifically."""
import sys, os, re
sys.path.insert(0, '.')
os.environ['PYTHONUTF8'] = '1'

from app.services.ocr_service import OCRService, fuzzy_match_place
svc = OCRService()

# PSM 3 text (from dump)
text = """CONG HOA XA HOI CHU NGHIA VIET NAM
SOCIALIST REPUBLIC OF VIET NAM
THITHUC | 6
DA 7675346 1" pny
VISA we ESS Category NI...
COGIATRITUNGAY ] WA 2/2024 DENNGAY 1 7/03/2025
Validfrom | (ithe eens teenenen eae eenenen ees UME oben dew evareacedsunvervecoseaoens
sv is
Good fok single } multiple entries
NoTeN CLARK JANE
Fullname 272-20 eon ree vee on reece cone eee Boe vp start engenr stars smeoeiVeuiFece anata res
NOAYSINM 18/04/1984
Date of birth
MANGO CHIEU CUS NUOC/LANH THO DAI LOAN se 360000000
Holding passport of country | territory soo 8 emer en es a a oe
YHOLMAN TAD TRE FNEO PHEP CON CO QUAN QUAN LY XUAT NHAP CANT,
Length of stay is subject fo permission by Immigration Authority.
omicnd
Abnolalion (soos sistent ter seen eter ete eee cee teen tenet eee eee nema n etter teen eens
cirra DAI BAC weay 11/12/2024"""

# Test full name patterns
print("=== Full Name ===")
name_patterns = [
    (r'(?:HOTEN|H[oo]\s*t[ee]n|Full\s*name)\s*[:/]?\s*([A-Z][A-Z\s,]+)', "HOTEN/Full name"),
    (r'(?:N.?[Oo]?.?[Tt][Ee][Nn])\s*[:/]?\s*([A-Z][A-Z\s,]+)', "Garbled NoTeN"),
]
text_pipe = text.replace('\n', '|')
for p, label in name_patterns:
    m = re.search(p, text_pipe, re.IGNORECASE)
    if m:
        name = m.group(1).split('|')[0].strip()
        print(f"  OK {label}: {repr(name)}")
    else:
        print(f"  FAIL {label}")

# Test DOB patterns
print("\n=== DOB ===")
dob_patterns = [
    (r'(?:NGAYTHANGNAMSINH|NGAYSINH|Ng[aa]y\s*th[aa]ng\s*n[aa]m\s*sinh|Ng[aa]y\s*[Ss]inh|Date\s*of\s*[Bb]irth)\s*[:/]?\s*([\d\s/]+\d{4})', "Standard"),
    (r'(?:N[O0]AY\s*S[I1]N[HM])\s*[:/]?\s*([\d\s/]+\d{4})', "NOAYSINM garbled"),
]
for p, label in dob_patterns:
    m = re.search(p, text, re.IGNORECASE)
    if m: print(f"  OK {label}: {repr(m.group(1))}")
    else: print(f"  FAIL {label}")

# Test passport_no patterns
print("\n=== Passport No ===")
pp_patterns = [
    (r's[ee]\s+([A-Z]{0,2}\d{7,9})', "se + number"),
    (r'(?:MANG.?O?\s+CHIEU|HO\s+CHIEU)\s+\S+\s+\S+\s+\S+\s+s[ee]\s+([A-Z]{0,2}\d{7,9})', "MANGO CHIEU...se"),
]
for p, label in pp_patterns:
    m = re.search(p, text, re.IGNORECASE)
    if m: print(f"  OK {label}: {repr(m.group(1))}")
    else: print(f"  FAIL {label}")

# Test the real extraction
print("\n=== _extract_visa_fields result ===")
result = svc._extract_visa_fields(text)
for k, v in sorted(result.items()):
    if v and k != '_psm':
        print(f"  {k}: {repr(v)}")

# Test fuzzy_match_place
print(f"\n=== fuzzy_match_place('DAI BAC') = {repr(fuzzy_match_place('DAI BAC'))} ===")
print(f"=== fuzzy_match_place('DAL BAC') = {repr(fuzzy_match_place('DAL BAC'))} ===")

# PSM 6 text
text6 = """oe CONG HOA XA HOI CHU NGHIA VIET NAM
yok OM SOCIALIST REPUBLIC OF VIET NAM
: visa. DA 76875346 SM Oy
COGIATRITENGAY 17/12/2024 DENNGAY 17/03/2025
Valid from Usd eseuceesatconnetensescceesconmibl CoN Pas awars cee haee ths veepeie ness,
see inti
Good fok single } multiple entries z
NoTeN CLARK JANE
NOAYSINM 18/04/1984
a
MANGO CHIEU CUS NUOC/LANH THO DAL LOAN se 360000000
YHOLMAN TAD TRE FNEO PHEP CON CO QUAN QUAN LY XUAT NHAP CANT,
Length of stay is subject fo permission by Immigration Authority.
omicnd
ANMOIO Libor eae eee ae EET NEN RS oa Blea Seed ig canes encegswanssuanelsaeeaes
pean eter DALBAC sou 11/12/2024
Yet CHO NATER VAN PHONG
 gly Chi nhiem |
+. ! 2 7B"""

print("\n=== PSM 6 _extract_visa_fields result ===")
result6 = svc._extract_visa_fields(text6)
for k, v in sorted(result6.items()):
    if v and k != '_psm':
        print(f"  {k}: {repr(v)}")
