"""Test e-visa issue place fallback."""
import sys
sys.path.insert(0, '.')
from app.services.ocr_service import OCRService
svc = OCRService()

# E-visa text (no CẤP TẠI, but has ELECTRONIC VISA + footer)
evisa = (
    "THI THUC DIEN TU ELECTRONIC VISA\n"
    "CO GIA TRI TU NGAY 05/11/2024 DEN NGAY 02/02/2025\n"
    "HO TEN: MILLER SAM\n"
    "CUC QUAN LY XUAT NHAP CANH\n"
    "Vietnam Immigration Department"
)
r = svc._extract_visa_fields(evisa)
print(f"E-visa issue_place: {r.get('issue_place', 'NOT FOUND')}")

# Sticker visa with CẤP TẠI (should still get city name, NOT immigration dept)
sticker = (
    "CẤP TẠI Nội Bài\n"
    "NGÀY 17/02/2023\n"
    "COGIATRITUNGAY 17/02/2023 DENNGAY 28/02/2023"
)
r2 = svc._extract_visa_fields(sticker)
print(f"Sticker issue_place: {r2.get('issue_place', 'NOT FOUND')}")

# Sticker with Tân Sơn Nhất
sticker2 = (
    "Cấp tại Tân Sơn Nhất\n"
    "Ngày 31/01/2026\n"
    "Có giá trị từ ngày 31/01/2026 đến ngày 28/04/2026"
)
r3 = svc._extract_visa_fields(sticker2)
print(f"Sticker Tân Sơn Nhất: {r3.get('issue_place', 'NOT FOUND')}")
