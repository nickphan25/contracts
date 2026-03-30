"""
ClientData — Dataclass chứa toàn bộ thông tin khách hàng mở TKCK.

20 trường dữ liệu bao gồm:
- Passport (OCR auto-fill): name, DOB, place of birth, nationality, sex, passport no, issue/expiry, issue place
- Visa (OCR auto-fill): visa no, issue/expiry date, issue place
- Contact (manual): phone, email, contact address, permanent address
- Business (manual): trading code (MSGD), matrix card, CTV
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import date, datetime
from typing import Optional


@dataclass
class ClientData:
    """Dữ liệu khách hàng — 20 fields."""

    # ── Passport (OCR auto) ──
    full_name: str = ""
    date_of_birth: str = ""          # DD/MM/YYYY internal, formatted on output
    place_of_birth: str = ""
    nationality: str = ""
    sex: str = ""                    # M / F
    passport_no: str = ""
    passport_issue_date: str = ""    # DD/MM/YYYY
    passport_expiry_date: str = ""   # DD/MM/YYYY
    passport_issue_place: str = ""

    # ── Visa (OCR auto) ──
    visa_no: str = ""
    visa_issue_date: str = ""        # DD/MM/YYYY
    visa_expiry_date: str = ""       # DD/MM/YYYY
    visa_issue_place: str = ""

    # ── Contact (manual) ──
    phone: str = ""
    email: str = ""
    contact_address: str = ""        # Địa chỉ liên hệ tại VN
    permanent_address: str = ""      # Địa chỉ thường trú (nước ngoài)

    # ── Business (manual) ──
    trading_code: str = ""           # MSGD — Mã số giao dịch
    matrix_card: str = ""            # Thẻ ma trận
    ctv: str = ""                    # CTV — Cộng tác viên giới thiệu
    bank_name: str = "BIDV - NKKN"   # Tên ngân hàng mặc định

    # ── Confidence scores (OCR auto, not user-facing) ──
    _confidence: dict = field(default_factory=dict)

    # ── Auto-generated ──
    today_date: str = field(default_factory=lambda: datetime.now().strftime("%d/%m/%Y"))
    today_date_vn: str = field(default_factory=lambda: f"ngày {datetime.now().day:02d} tháng {datetime.now().month:02d} năm {datetime.now().year}")
    today_date_vn_cap: str = field(default_factory=lambda: f"Ngày {datetime.now().day:02d} tháng {datetime.now().month:02d} năm {datetime.now().year}")

    # ──────────────────────────────────────────────
    # Placeholder mapping for document generation
    # ──────────────────────────────────────────────

    PLACEHOLDER_MAP = {
        "FULL_NAME": "full_name",
        "DATE_OF_BIRTH": "date_of_birth",
        "PLACE_OF_BIRTH": "place_of_birth",
        "NATIONALITY": "nationality",
        "SEX": "sex",
        "PASSPORT_NO": "passport_no",
        "PASSPORT_ISSUE_DATE": "passport_issue_date",
        "PASSPORT_EXPIRY_DATE": "passport_expiry_date",
        "PASSPORT_ISSUE_PLACE": "passport_issue_place",
        "VISA_NO": "visa_no",
        "VISA_ISSUE_DATE": "visa_issue_date",
        "VISA_EXPIRY_DATE": "visa_expiry_date",
        "VISA_ISSUE_PLACE": "visa_issue_place",
        "PHONE": "phone",
        "EMAIL": "email",
        "CONTACT_ADDRESS": "contact_address",
        "PERMANENT_ADDRESS": "permanent_address",
        "TRADING_CODE": "trading_code",
        "MATRIX_CARD": "matrix_card",
        "CTV": "ctv",
        "BANK_NAME": "bank_name",
        "TODAY_DATE": "today_date",
        "TODAY_DATE_VN": "today_date_vn",
        "TODAY_DATE_VN_CAP": "today_date_vn_cap",
    }

    @staticmethod
    def _format_date_vn(date_str: str) -> str:
        """Convert DD/MM/YYYY → 'ngày DD tháng MM năm YYYY'.

        NOTE: Currently unused — templates already have 'Ngày cấp:' etc labels,
        so placeholder should output raw DD/MM/YYYY.  Kept for potential future use.
        """
        if not date_str:
            return ""
        try:
            parts = date_str.strip().split("/")
            if len(parts) == 3:
                dd, mm, yyyy = parts
                return f"ngày {int(dd):02d} tháng {int(mm):02d} năm {yyyy}"
        except (ValueError, IndexError):
            pass
        return date_str  # Fallback: trả về chuỗi gốc

    _SEX_MAP = {"M": "Nam", "F": "Nữ"}

    def to_placeholder_dict(self, format_dates: bool = True) -> dict[str, str]:
        """
        Trả về dict {placeholder_key: value} cho document replacement.

        Dates are output as-is (DD/MM/YYYY) — templates already contain
        surrounding labels like 'Ngày cấp:' so no Vietnamese formatting needed.
        Sex is mapped: M → Nam, F → Nữ.
        """
        result = {}
        for placeholder_key, attr_name in self.PLACEHOLDER_MAP.items():
            value = getattr(self, attr_name, "")
            # Map sex labels for Vietnamese documents
            if attr_name == "sex" and value in self._SEX_MAP:
                value = self._SEX_MAP[value]
            # Append nationality to passport issue place: "GUANGDONG" → "GUANGDONG, CHINA"
            if attr_name == "passport_issue_place" and value and self.nationality:
                value = f"{value}, {self.nationality}"
            result[placeholder_key] = value
        return result

    @classmethod
    def from_ocr_result(cls, passport_data: dict, visa_data: dict | None = None) -> ClientData:
        """Factory: tạo ClientData từ kết quả OCR."""
        obj = cls(
            full_name=passport_data.get("full_name", ""),
            date_of_birth=passport_data.get("date_of_birth", ""),
            place_of_birth=passport_data.get("place_of_birth", ""),
            nationality=passport_data.get("nationality", ""),
            sex=passport_data.get("sex", ""),
            passport_no=passport_data.get("passport_no", ""),
            passport_issue_date=passport_data.get("issue_date", ""),
            passport_expiry_date=passport_data.get("expiry_date", ""),
            passport_issue_place=passport_data.get("issue_place", ""),
        )

        # Map OCR confidence to ClientData field names
        pp_conf = passport_data.get("confidence", {})
        conf = {
            "full_name": pp_conf.get("full_name", 0),
            "date_of_birth": pp_conf.get("date_of_birth", 0),
            "place_of_birth": pp_conf.get("place_of_birth", 0),
            "nationality": pp_conf.get("nationality", 0),
            "sex": pp_conf.get("sex", 0),
            "passport_no": pp_conf.get("passport_no", 0),
            "passport_issue_date": pp_conf.get("issue_date", 0),
            "passport_expiry_date": pp_conf.get("expiry_date", 0),
            "passport_issue_place": pp_conf.get("issue_place", 0),
        }

        if visa_data:
            obj.visa_no = visa_data.get("visa_no", "")
            obj.visa_issue_date = visa_data.get("issue_date", "")
            obj.visa_expiry_date = visa_data.get("expiry_date", "")
            obj.visa_issue_place = visa_data.get("issue_place", "")
            v_conf = visa_data.get("confidence", {})
            conf["visa_no"] = v_conf.get("visa_no", 0)
            conf["visa_issue_date"] = v_conf.get("issue_date", 0)
            conf["visa_expiry_date"] = v_conf.get("expiry_date", 0)
            conf["visa_issue_place"] = v_conf.get("issue_place", 0)

        obj._confidence = conf
        return obj

    def summary(self) -> str:
        """Quick summary for display."""
        return f"{self.full_name} | {self.passport_no} | {self.nationality}"
