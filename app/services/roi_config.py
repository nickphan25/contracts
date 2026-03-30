"""
ROI (Region of Interest) configuration for MRZ-anchored field extraction.

CALIBRATED for FULL PAGE passport images.
All coordinates are ratios relative to image dimensions.
y_offset is relative to MRZ line 1 top position (negative = above MRZ).

CN Passport Full Page Layout (measured from user reference):
  ~50%: Header "PEOPLE'S REPUBLIC OF CHINA"
  ~52%: Type P / Country Code CHN / Passport No EJ...
  ~55%: 姓名/Name (label)
  ~57%: SUN, TIANDONG (English name VALUE)
  ~60%: 性别/Sex  国籍/Nationality  出生日期/DOB (labels)
  ~62%: M / CHINESE / 18 MAR 1983 (VALUES)
  ~65%: 出生地点/POB (label)  签发日期/Issue date (label)
  ~67%: HEILONGJIANG / 15 FEB 2023 (VALUES)
  ~69%: 签发地点/Issue place  有效期至/Expiry (labels)
  ~71%: GUANGDONG / 14 FEB 2033 (VALUES)
  ~74%: Authority
  ~80-85%: MRZ line 1 & 2
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldROI:
    """Region of Interest for a single field."""
    x_start: float
    x_end: float
    y_offset: float  # relative to MRZ top, as ratio of total height
    height: float    # field height as ratio of total height
    psm: int = 7     # Tesseract PSM: 7=single line, 13=raw line
    whitelist: str = ""
    postprocess: str = "text"  # "text" | "date" | "alpha" | "alnum" | "sex"


# ═══════════════════════════════════════════════════════════════
# CN PASSPORT ROI MAP — FULL PAGE, MRZ-anchored
# ═══════════════════════════════════════════════════════════════
# MRZ at ~80-85% of full page height.
# Each row: label on first line, value on second line.
# ROI targets the VALUE line only (height=0.025).
#
# Left column: x=0.28-0.62 (name, sex, nationality, places)
# Right column: x=0.65-0.98 (dates)
# ═══════════════════════════════════════════════════════════════

PASSPORT_CN_ROIS: dict[str, FieldROI] = {
    # ── Row 1: English name (value line, below Chinese name) ──
    "full_name": FieldROI(
        x_start=0.28, x_end=0.62,
        y_offset=-0.27, height=0.025,
        psm=7,
        whitelist="",  # No whitelist — let Tesseract read freely
        postprocess="alpha",
    ),

    # ── Row 2: Sex / Nationality / DOB (value line) ──
    "sex": FieldROI(
        x_start=0.28, x_end=0.36,
        y_offset=-0.22, height=0.025,
        psm=10,
        whitelist="MF",
        postprocess="sex",
    ),
    "date_of_birth": FieldROI(
        x_start=0.65, x_end=0.98,
        y_offset=-0.22, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV",
        postprocess="date",
    ),

    # ── Row 3: Place of birth / Date of issue (value line) ──
    "place_of_birth": FieldROI(
        x_start=0.28, x_end=0.62,
        y_offset=-0.17, height=0.025,
        psm=7,
        whitelist="",  # No whitelist — places can have varied chars
        postprocess="alpha",
    ),
    "issue_date": FieldROI(
        x_start=0.65, x_end=0.98,
        y_offset=-0.17, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV/",
        postprocess="date",
    ),

    # ── Row 4: Place of issue / Date of expiry (value line) ──
    "issue_place": FieldROI(
        x_start=0.28, x_end=0.62,
        y_offset=-0.13, height=0.025,
        psm=7,
        whitelist="",  # No whitelist
        postprocess="alpha",
    ),
    "expiry_date": FieldROI(
        x_start=0.65, x_end=0.98,
        y_offset=-0.13, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV/",
        postprocess="date",
    ),
}

# ═══════════════════════════════════════════════════════════════
# TW PASSPORT — similar ICAO TD3 layout
# ═══════════════════════════════════════════════════════════════
PASSPORT_TW_ROIS: dict[str, FieldROI] = {
    **PASSPORT_CN_ROIS,
    # TW name may be at slightly different position
    "full_name": FieldROI(
        x_start=0.28, x_end=0.62,
        y_offset=-0.28, height=0.025,
        psm=7,
        whitelist="",
        postprocess="alpha",
    ),
}

# ═══════════════════════════════════════════════════════════════
# SG PASSPORT — different layout from CN/TW
# ═══════════════════════════════════════════════════════════════
PASSPORT_SG_ROIS: dict[str, FieldROI] = {
    "full_name": FieldROI(
        x_start=0.28, x_end=0.68,
        y_offset=-0.30, height=0.025,
        psm=7,
        whitelist="",
        postprocess="alpha",
    ),
    "date_of_birth": FieldROI(
        x_start=0.28, x_end=0.55,
        y_offset=-0.20, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV",
        postprocess="date",
    ),
    "place_of_birth": FieldROI(
        x_start=0.55, x_end=0.95,
        y_offset=-0.20, height=0.025,
        psm=7,
        whitelist="",
        postprocess="alpha",
    ),
    "issue_date": FieldROI(
        x_start=0.28, x_end=0.55,
        y_offset=-0.14, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV",
        postprocess="date",
    ),
    "expiry_date": FieldROI(
        x_start=0.28, x_end=0.55,
        y_offset=-0.08, height=0.025,
        psm=7,
        whitelist="0123456789 JANFEBMRAPRYULGSOCDTV",
        postprocess="date",
    ),
}
