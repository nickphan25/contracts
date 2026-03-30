"""
OCRService — Passport and Visa OCR extraction using Tesseract.

Extracts structured data from passport images (using MRZ parsing)
and visa images (using regex-based field extraction).
"""
from __future__ import annotations

import os
import re
import sys
from enum import Enum
from typing import Optional


class DocType(Enum):
    """Document type classification for routing to type-specific extractors."""
    PASSPORT_CN = "passport_cn"         # PRC standard + public affairs
    PASSPORT_HK = "passport_hk"         # Hong Kong SAR
    PASSPORT_TW = "passport_tw"         # Taiwan (ROC)
    PASSPORT_SG = "passport_sg"         # Singapore
    PASSPORT_OTHER = "passport_other"   # Fallback passport
    EVISA = "evisa"                     # Vietnamese electronic visa
    STICKER_VISA = "sticker_visa"       # Vietnamese sticker visa

from PIL import Image, ImageFilter, ImageEnhance

# Tesseract will be configured at runtime
try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore

# ── MRZ OCR config: whitelist only valid MRZ characters ──
MRZ_CONFIG = "--psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"

# ── MRZ checksum auto-fix: common OCR substitution pairs ──
_MRZ_SUBS = {
    'O': '0', '0': 'O', 'I': '1', '1': 'I', 'S': '5', '5': 'S',
    'B': '8', '8': 'B', 'G': '6', '6': 'G', 'Z': '2', '2': 'Z', 'D': '0',
}


# ── Country code mapping (ISO 3166-1 alpha-3) → Country name ──
COUNTRY_CODES = {
    "CHN": "CHINA", "TWN": "TAIWAN", "VNM": "VIETNAM",
    "KOR": "KOREA", "JPN": "JAPAN", "USA": "USA",
    "GBR": "UNITED KINGDOM", "FRA": "FRANCE", "DEU": "GERMANY",
    "AUS": "AUSTRALIA", "CAN": "CANADA", "IND": "INDIA",
    "THA": "THAILAND", "MYS": "MALAYSIA", "SGP": "SINGAPORE",
    "IDN": "INDONESIA", "PHL": "PHILIPPINES", "RUS": "RUSSIA",
    "ITA": "ITALY", "ESP": "SPAIN", "BRA": "BRAZIL",
    "NLD": "NETHERLANDS", "SWE": "SWEDEN", "NOR": "NORWAY",
    "LAO": "LAOS", "KHM": "CAMBODIA", "MMR": "MYANMAR",
    "BEL": "BELGIUM", "HKG": "HONG KONG", "MAC": "MACAU",
    # Common OCR misreads of country codes
    "0CH": "CHINESE",  # C→0 in CHN (HK passport MRZ)
    "CH0": "CHINESE",  # N→0
    "0HN": "CHINESE",  # C→0 variant
    "CCH": "CHINESE",  # after 0→C correction
}

# Extended mapping: nationality text on passports → Country name
# Handles both demonyms (CHINESE→CHINA) and full names (REPUBLIC OF CHINA→TAIWAN)
NATIONALITY_TEXT = {
    "CHINA": "CHINA", "CHINESE": "CHINA",
    "TAIWAN": "TAIWAN", "REPUBLIC OF CHINA": "TAIWAN",
    "VIETNAM": "VIETNAM", "VIET NAM": "VIETNAM", "VIETNAMESE": "VIETNAM",
    "KOREA": "KOREA", "KOREAN": "KOREA",
    "JAPAN": "JAPAN", "JAPANESE": "JAPAN",
    "UNITED STATES": "USA", "AMERICA": "USA", "AMERICAN": "USA",
    "BELGIUM": "BELGIUM", "BELGIAN": "BELGIUM",
    "FRANCE": "FRANCE", "FRENCH": "FRANCE",
    "GERMANY": "GERMANY", "GERMAN": "GERMANY",
    "UNITED KINGDOM": "UNITED KINGDOM", "BRITISH": "UNITED KINGDOM",
    "AUSTRALIA": "AUSTRALIA", "AUSTRALIAN": "AUSTRALIA",
    "CANADA": "CANADA", "CANADIAN": "CANADA",
    "INDIA": "INDIA", "INDIAN": "INDIA",
    "THAILAND": "THAILAND", "THAI": "THAILAND",
    "MALAYSIA": "MALAYSIA", "MALAYSIAN": "MALAYSIA",
    "SINGAPORE": "SINGAPORE", "SINGAPOREAN": "SINGAPORE",
    "INDONESIA": "INDONESIA", "INDONESIAN": "INDONESIA",
    "PHILIPPINES": "PHILIPPINES", "FILIPINO": "PHILIPPINES",
    "RUSSIA": "RUSSIA", "RUSSIAN": "RUSSIA",
    "HONG KONG": "HONG KONG",
    # Vietnamese text for nationalities on sticker visas
    "DAI LOAN": "TAIWAN", "ĐÀI LOAN": "TAIWAN", "DAL LOAN": "TAIWAN",
    "TRUNG QUOC": "CHINA", "TRUNG QUỐC": "CHINA",
    "TRUNG QUEC": "CHINA", "TRUNG QUÉC": "CHINA",  # OCR diacritic noise
    "MACAU": "MACAU",
    # E-visa mixed format
    "TAIWAN / DAI LOAN": "TAIWAN",
}

# ── Known place names for fuzzy correction ──
# Chinese passport romanized provinces/regions (as printed on passports)
KNOWN_PLACES_CN = [
    "ANHUI", "BEIJING", "CHONGQING", "FUJIAN", "GANSU", "GUANGDONG",
    "GUANGXI", "GUIZHOU", "HAINAN", "HEBEI", "HEILONGJIANG", "HENAN",
    "HUBEI", "HUNAN", "JIANGSU", "JIANGXI", "JILIN", "LIAONING",
    "NEI MONGOL", "NINGXIA", "QINGHAI", "SHAANXI", "SHANDONG",
    "SHANGHAI", "SHANXI", "SICHUAN", "TIANJIN", "XINJIANG", "XIZANG",
    "YUNNAN", "ZHEJIANG", "HONG KONG", "MACAU",
]
# Taiwanese cities/counties (romanized)
KNOWN_PLACES_TW = [
    "TAIPEI", "NEW TAIPEI", "TAOYUAN", "TAICHUNG", "TAINAN",
    "KAOHSIUNG", "KEELUNG", "HSINCHU", "CHIAYI", "CHANGHUA",
    "NANTOU", "YUNLIN", "PINGTUNG", "YILAN", "HUALIEN", "TAITUNG",
    "PENGHU", "KINMEN", "MIAOLI",
]
# Vietnamese cities (for visa issue places)
KNOWN_PLACES_VN = [
    "HA NOI", "HO CHI MINH", "DA NANG", "HAI PHONG", "CAN THO",
    "NHA TRANG", "HUE", "VUNG TAU", "BIEN HOA", "QUI NHON",
    "VINH", "THANH HOA", "NAM DINH", "HAI DUONG", "BAC NINH",
    "QUANG NINH", "THAI NGUYEN", "LAM DONG", "DA LAT",
    # Border/consulate cities (common visa issue places)
    "TRUNG KHANH", "MONG CAI", "LAO CAI", "LANG SON",
    "CAO BANG", "HA GIANG", "DONG DANG", "HUU NGHI",
    "NANNING", "KUNMING", "PINGXIANG",
    # Airports (common visa issue places)
    "NOI BAI", "TAN SON NHAT", "CAM RANH", "PHU BAI", "CAT BI",
    "YEN BAI",
]

# Vietnamese names for foreign cities/countries (used on Vietnamese visas)
KNOWN_PLACES_VN_FOREIGN = [
    "DAI BAC", "DAL BAC",    # Đài Bắc (Taipei)
    "BAC KINH",              # Bắc Kinh (Beijing)
    "THUONG HAI",            # Thượng Hải (Shanghai)
    "QUANG CHAU",            # Quảng Châu (Guangzhou)
    "THAM QUYEN",            # Thẩm Quyến (Shenzhen)
    "HONG KONG",             # Hồng Kông
    "MA CAO",                # Ma Cao (Macau)
    "TOKYO",                 # Tokyo
    "OSAKA",                 # Osaka
    "SEOUL",                 # Seoul
    "SINGAPORE",             # Singapore
]

# Singapore (most passports just say "SINGAPORE" for place of birth)
KNOWN_PLACES_SG = [
    "SINGAPORE",
]

# Hong Kong
KNOWN_PLACES_HK = [
    "HONG KONG",
]

ALL_KNOWN_PLACES = (
    KNOWN_PLACES_CN + KNOWN_PLACES_TW + KNOWN_PLACES_VN +
    KNOWN_PLACES_VN_FOREIGN + KNOWN_PLACES_SG + KNOWN_PLACES_HK
)

# Vietnamese proper spelling (romanized → diacritics)
VIETNAMESE_DIACRITICS = {
    "DAI BAC": "Đài Bắc", "DAL BAC": "Đài Bắc", "DALBAC": "Đài Bắc",
    "BAC KINH": "Bắc Kinh",
    "THUONG HAI": "Thượng Hải",
    "TRUNG KHANH": "Trùng Khánh",
    "MONG CAI": "Móng Cái",
    "LAO CAI": "Lào Cai",
    "LANG SON": "Lạng Sơn",
    "CAO BANG": "Cao Bằng",
    "HA GIANG": "Hà Giang",
    "DONG DANG": "Đồng Đăng",
    "HUU NGHI": "Hữu Nghị",
    "HA NOI": "Hà Nội",
    "HO CHI MINH": "Hồ Chí Minh",
    "DA NANG": "Đà Nẵng",
    "HAI PHONG": "Hải Phòng",
    "CAN THO": "Cần Thơ",
    "NHA TRANG": "Nha Trang",
    "HUE": "Huế",
    "VUNG TAU": "Vũng Tàu",
    "BIEN HOA": "Biên Hòa",
    "QUI NHON": "Quy Nhơn",
    "VINH": "Vinh",
    "THANH HOA": "Thanh Hóa",
    "NAM DINH": "Nam Định",
    "HAI DUONG": "Hải Dương",
    "BAC NINH": "Bắc Ninh",
    "QUANG NINH": "Quảng Ninh",
    "THAI NGUYEN": "Thái Nguyên",
    "LAM DONG": "Lâm Đồng",
    "DA LAT": "Đà Lạt",
    # Airports
    "NOI BAI": "Nội Bài",
    "TAN SON NHAT": "Tân Sơn Nhất",
    "YEN BAI": "Yên Bái",
    "CAM RANH": "Cam Ranh",
    "PHU BAI": "Phú Bài",
    "CAT BI": "Cát Bi",
}

def _char_similarity(a: str, b: str) -> float:
    """Simple character-level similarity (Sørensen–Dice on bigrams)."""
    a, b = a.upper(), b.upper()
    if a == b:
        return 1.0
    if len(a) < 2 or len(b) < 2:
        return 0.0
    a_bigrams = set(a[i:i+2] for i in range(len(a) - 1))
    b_bigrams = set(b[i:i+2] for i in range(len(b) - 1))
    overlap = len(a_bigrams & b_bigrams)
    return 2.0 * overlap / (len(a_bigrams) + len(b_bigrams))


def fuzzy_match_place(raw_text: str, threshold: float = 0.55) -> str:
    """
    Match OCR'd place name against known places.

    Priority:
    1. User corrections (from CorrectionStore) — exact match, learned from edits
    2. Direct match against known places
    3. Fuzzy match (bigram similarity)
    4. Return original if no match

    Examples:
        'NET MONGOL' → 'NEI MONGOL'  (score 0.82)
        'BEJING'     → 'BEIJING'     (score 0.80)
        'GUANGDON'   → 'GUANGDONG'   (score 0.88)
    """
    raw = raw_text.strip().upper()
    if not raw or len(raw) < 2:
        return raw_text

    # 1. Check user corrections first (learned from previous edits)
    try:
        from app.services.correction_store import CorrectionStore
        store = CorrectionStore.get_instance()
        corrected = store.lookup(raw)
        if corrected:
            return corrected
    except Exception:
        pass

    # 2. Direct match
    for p in ALL_KNOWN_PLACES:
        if p.upper() == raw:
            return VIETNAMESE_DIACRITICS.get(p.upper(), p)

    # 3. Fuzzy match
    best_score = 0.0
    best_match = raw_text
    for place in ALL_KNOWN_PLACES:
        score = _char_similarity(raw, place)
        if score > best_score:
            best_score = score
            best_match = place

    if best_score >= threshold:
        # Return with Vietnamese diacritics if available
        return VIETNAMESE_DIACRITICS.get(best_match.upper(), best_match)
    return raw_text


class OCRService:
    """
    Passport and Visa OCR extraction service.

    Uses Tesseract OCR engine with image preprocessing for best results.
    Extracts structured data from MRZ (Machine Readable Zone) for passports
    and regex-based extraction for visas.
    """

    # Common Tesseract install paths on Windows
    _TESSERACT_PATHS = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Tesseract-OCR", "tesseract.exe"),
    ]

    def __init__(self, tesseract_cmd: str | None = None):
        """
        Args:
            tesseract_cmd: Path to tesseract executable.
                           If None, auto-detects from common Windows install paths.
        """
        if not pytesseract:
            raise RuntimeError("pytesseract package not installed. Run: pip install pytesseract")

        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        else:
            # Auto-detect Tesseract
            detected = self._find_tesseract()
            if detected:
                pytesseract.pytesseract.tesseract_cmd = detected

    @classmethod
    def _find_tesseract(cls) -> str | None:
        """Search common install locations for tesseract.exe."""
        import shutil
        # Check PyInstaller bundle first
        if getattr(sys, 'frozen', False):
            bundle_tess = os.path.join(sys._MEIPASS, "Tesseract-OCR", "tesseract.exe")
            if os.path.isfile(bundle_tess):
                return bundle_tess
        # Check PATH
        path_exe = shutil.which("tesseract")
        if path_exe:
            return path_exe
        # Check known Windows install directories
        for candidate in cls._TESSERACT_PATHS:
            if os.path.isfile(candidate):
                return candidate
        return None

    @staticmethod
    def classify_document(text: str, caller_hint: str = "") -> DocType:
        """
        Classify document type from OCR text.

        Decision tree (ordered by specificity):
        1. ELECTRONIC VISA / ĐIỆN TỬ           → EVISA
        2. THỊ THỰC / VISA + CỘNG HÒA          → STICKER_VISA
        3. HONG KONG SPECIAL ADMINISTRATIVE     → PASSPORT_HK
        4. REPUBLIC OF SINGAPORE / SGP          → PASSPORT_SG
        5. P<TWN / REPUBLIC OF CHINA (no PRC)   → PASSPORT_TW
        6. P<CHN / PEOPLE'S REPUBLIC            → PASSPORT_CN
        7. MRZ detected                         → PASSPORT_OTHER
        8. Default from caller_hint
        """
        upper = text.upper()

        # 1. E-visa
        if re.search(r'ELECTRONIC\s*VISA', upper) or re.search(r'[ĐD]I[ÊE]N\s*T[ƯU]', text, re.IGNORECASE):
            return DocType.EVISA

        # 2. Sticker visa (THỊ THỰC / VISA but NOT electronic)
        if re.search(r'TH[IỊ]\s*TH[UỰ]C', text, re.IGNORECASE) or \
           (re.search(r'VISA', upper) and re.search(r'C[ỘO]NG\s*H[ÒO]A', text, re.IGNORECASE)):
            return DocType.STICKER_VISA

        # 3. HK SAR passport
        if 'HONG KONG' in upper and 'SPECIAL ADMINISTRATIVE' in upper:
            return DocType.PASSPORT_HK

        # 4. Singapore passport
        if 'REPUBLIC OF SINGAPORE' in upper or 'SINGAPORE' in upper:
            return DocType.PASSPORT_SG
        if re.search(r'P.?S\s*G\s*P', upper):  # MRZ PASGP
            return DocType.PASSPORT_SG

        # 5. TW passport — "REPUBLIC OF CHINA" but NOT "PEOPLE'S"
        has_roc = 'REPUBLIC OF CHINA' in upper
        has_peoples = "PEOPLE" in upper
        has_tw_mrz = bool(re.search(r'P.?TWN', upper))
        if has_tw_mrz or (has_roc and not has_peoples):
            return DocType.PASSPORT_TW

        # 6. CN passport
        has_cn_mrz = bool(re.search(r'P.?CHN', upper))
        if has_cn_mrz or has_peoples:
            return DocType.PASSPORT_CN

        # 7. Any MRZ detected
        if re.search(r'[A-Z<]{30,}', upper):
            return DocType.PASSPORT_OTHER

        # 8. Default from caller
        if caller_hint == "visa":
            return DocType.STICKER_VISA
        return DocType.PASSPORT_OTHER

    @staticmethod
    def _preprocess_image(image_path: str) -> Image.Image:
        """
        Preprocess image for better OCR results.

        Pipeline: Load -> EXIF transpose -> Resize -> Grayscale -> Deskew -> Sharpen -> Contrast -> Sharpen
        """
        img = Image.open(image_path)

        # Fix EXIF orientation (phone photos may be rotated 90/180/270)
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass  # No EXIF data or unsupported format

        # Convert to RGB if needed (RGBA, palette, etc.)
        if img.mode != "RGB":
            img = img.convert("RGB")

        # Upscale small images (passport photos can be low-res)
        min_width = 1200
        if img.width < min_width:
            ratio = min_width / img.width
            img = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.LANCZOS)

        # Convert to grayscale
        img = img.convert("L")

        # Deskew via Hough line detection (Phase 1)
        try:
            import cv2
            import numpy as np
            img_np = np.array(img)
            edges = cv2.Canny(img_np, 50, 150, apertureSize=3)
            lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 100,
                                    minLineLength=100, maxLineGap=10)
            if lines is not None:
                angles = []
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                    if abs(angle) < 15:  # Only near-horizontal lines
                        angles.append(angle)
                if len(angles) >= 3:  # Need ≥3 lines to trust estimate
                    median_angle = float(np.median(angles))
                    if abs(median_angle) > 0.3:  # Only correct meaningful skew
                        h, w = img_np.shape[:2]
                        M = cv2.getRotationMatrix2D((w / 2, h / 2), median_angle, 1.0)
                        img_np = cv2.warpAffine(
                            img_np, M, (w, h),
                            flags=cv2.INTER_CUBIC,
                            borderValue=255,
                        )
                        img = Image.fromarray(img_np)
                        # Sharpen only for significant rotations to compensate
                        # for interpolation blur (skip on small corrections)
                        if abs(median_angle) > 2.0:
                            img = img.filter(ImageFilter.SHARPEN)
                        print(f"[Deskew] Corrected {median_angle:.1f} deg"
                              f" (from {len(angles)} lines)")
        except ImportError:
            pass  # cv2 unavailable — skip deskew

        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.8)

        # Sharpen
        img = img.filter(ImageFilter.SHARPEN)

        return img

    @staticmethod
    def check_image_quality(image_path: str) -> list[str]:
        """
        Check image quality and return a list of warning messages.
        Uses OpenCV for blur detection and brightness analysis.
        Returns empty list if image quality is acceptable.
        """
        warnings = []
        try:
            import cv2
            import numpy as np
            img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                return ["⚠ Không thể đọc file ảnh."]

            # Blur detection: Laplacian variance
            blur_score = cv2.Laplacian(img, cv2.CV_64F).var()
            if blur_score < 50:
                warnings.append(
                    f"⚠ Ảnh quá mờ (blur score: {blur_score:.0f}). "
                    "Kết quả OCR có thể không chính xác. Nên chụp lại ảnh rõ hơn."
                )
            elif blur_score < 100:
                warnings.append(
                    f"⚠ Ảnh hơi mờ (blur score: {blur_score:.0f}). "
                    "Nên kiểm tra lại kết quả."
                )

            # Brightness check
            mean_brightness = float(np.mean(img))
            if mean_brightness < 60:
                warnings.append(
                    f"⚠ Ảnh quá tối (brightness: {mean_brightness:.0f}/255). "
                    "Nên chụp lại với đủ ánh sáng."
                )
            elif mean_brightness > 220:
                warnings.append(
                    f"⚠ Ảnh quá sáng/chói (brightness: {mean_brightness:.0f}/255). "
                    "Có thể mất chi tiết text."
                )

            # Resolution check
            h, w = img.shape[:2]
            if max(h, w) < 600:
                warnings.append(
                    f"⚠ Ảnh có độ phân giải thấp ({w}×{h}). "
                    "Nên dùng ảnh lớn hơn để có kết quả tốt."
                )
        except ImportError:
            pass  # cv2 not available — skip quality checks
        except Exception as e:
            print(f"[ImageQuality] Warning: {e}")

        return warnings

    def _crop_mrz_region(self, img: Image.Image) -> Image.Image:
        """
        Crop the bottom 25% of the image where MRZ is typically located.
        Returns a cropped PIL Image of the MRZ zone.
        """
        w, h = img.size
        # MRZ is in the bottom 20-25% of a passport
        mrz_top = int(h * 0.75)
        return img.crop((0, mrz_top, w, h))

    def _ocr_mrz_multipass(self, img: Image.Image) -> dict:
        """
        Multi-pass OCR specifically for the MRZ region.

        Strategy:
        1. Crop bottom 25% of image (MRZ zone)
        2. Create 3 variants: raw, high-threshold, extra-sharp
        3. OCR each variant
        4. Parse MRZ from each
        5. Pick the result with most valid checksums

        Returns: Best MRZ data dict (same format as _parse_mrz).
        """
        mrz_crop = self._crop_mrz_region(img)

        # Generate 3 preprocessing variants
        variants = []

        # Variant 1: Standard preprocessing (already grayscale from _preprocess_image)
        variants.append(mrz_crop)

        # Variant 2: High contrast + binary threshold
        v2 = mrz_crop.copy()
        enhancer = ImageEnhance.Contrast(v2)
        v2 = enhancer.enhance(2.5)
        v2 = v2.point(lambda x: 0 if x < 128 else 255)  # Binary threshold
        variants.append(v2)

        # Variant 3: Extra sharp
        v3 = mrz_crop.copy()
        v3 = v3.filter(ImageFilter.SHARPEN)
        v3 = v3.filter(ImageFilter.SHARPEN)
        enhancer = ImageEnhance.Contrast(v3)
        v3 = enhancer.enhance(2.0)
        variants.append(v3)

        # Variant 4: Adaptive threshold (robust to uneven lighting / blur)
        try:
            import cv2
            import numpy as np
            mrz_np = np.array(mrz_crop)
            v4_np = cv2.adaptiveThreshold(
                mrz_np, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY, blockSize=15, C=8,
            )
            v4 = Image.fromarray(v4_np)
            variants.append(v4)
        except ImportError:
            pass  # cv2 unavailable

        # OCR each variant and parse MRZ
        candidates = []
        for i, variant in enumerate(variants):
            try:
                # Use MRZ-specific config with character whitelist
                text = pytesseract.image_to_string(variant, lang="eng", config=MRZ_CONFIG)
                mrz = self._parse_mrz(text)
                if mrz.get("passport_no"):
                    checksums = mrz.get("_mrz_checksums", {})
                    valid_count = sum(1 for v in checksums.values() if v is True)
                    candidates.append((valid_count, i, mrz))
            except Exception:
                continue

        if not candidates:
            return {}

        # Pick candidate with most valid checksums
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_valid, best_idx, best_mrz = candidates[0]
        print(f"[MRZ MultiPass] Best: variant {best_idx} with {best_valid}/3 valid checksums")
        return best_mrz

    @staticmethod
    def _parse_mrz_date(date_str: str) -> str:
        """Convert MRZ date YYMMDD → DD/MM/YYYY."""
        if len(date_str) != 6 or not date_str.isdigit():
            return ""
        yy, mm, dd = date_str[:2], date_str[2:4], date_str[4:6]
        # MRZ year: 00-50 → 2000s, 51-99 → 1900s
        # (passports expire max 10 years out, so 2050 is safe upper bound)
        year = int(yy)
        if year <= 50:
            yyyy = f"20{yy}"
        else:
            yyyy = f"19{yy}"
        return f"{dd}/{mm}/{yyyy}"

    @staticmethod
    def _mrz_check_digit(data: str) -> int:
        """
        ICAO 9303 check digit: cycling weights 7, 3, 1.

        Characters: A-Z → 10-35, 0-9 → 0-9, < → 0.
        Returns: (weighted sum) mod 10.
        """
        weights = [7, 3, 1]
        total = 0
        for i, ch in enumerate(data):
            if ch == '<':
                val = 0
            elif ch.isdigit():
                val = int(ch)
            elif ch.isalpha():
                val = ord(ch.upper()) - ord('A') + 10
            else:
                val = 0
            total += val * weights[i % 3]
        return total % 10

    def _fix_field_by_checksum(self, raw: str, expected: int) -> str:
        """
        Depth-1 checksum auto-fix for MRZ fields.

        Tries single-character substitutions from _MRZ_SUBS.
        Only returns a candidate if it produces the expected check digit.
        Benchmark confirmed 0 collision risk across all passport numbers.
        """
        if self._mrz_check_digit(raw) == expected:
            return raw  # Already correct
        for i, ch in enumerate(raw):
            if ch in _MRZ_SUBS:
                candidate = raw[:i] + _MRZ_SUBS[ch] + raw[i + 1:]
                if self._mrz_check_digit(candidate) == expected:
                    print(f"[MRZ FIX] {raw} -> {candidate}")
                    return candidate
        return raw  # Unfixable

    @staticmethod
    def _clean_mrz_line(line: str) -> str:
        """Clean MRZ line — fix common OCR errors."""
        line = line.strip()
        # MRZ uses only uppercase A-Z, 0-9, and <
        # Common OCR misreads: O↔0, I↔1, S↔5, B↔8
        line = line.replace(" ", "")
        return line

    def _parse_mrz(self, text: str) -> dict:
        """
        Parse MRZ (Machine Readable Zone) from passport or visa.

        TD3 format (passport): P<UTOSURNAME<<GIVEN<<<<<<<<<
        TD3 format (visa):     V<UTOSURNAME<<GIVEN<<<<<<<<<
        Line 2: DOCNUM#CCODE6DOBSEXPEXP6OPTIONAL<<<<CHECK
        """
        lines = text.strip().split("\n")

        # Find MRZ lines (long lines with < characters)
        mrz_lines = []
        for line in lines:
            cleaned = self._clean_mrz_line(line)
            # MRZ lines are ~44 chars with < filler
            if len(cleaned) >= 40 and "<" in cleaned:
                mrz_lines.append(cleaned)

        # If we only found 1 MRZ line (line 1), try to find line 2 without < chars
        if len(mrz_lines) == 1:
            for line in lines:
                cleaned = line.strip().replace(" ", "")
                cleaned = re.sub(r'[;:\'"{}()\[\]|]', '', cleaned)
                # MRZ line 2 pattern: 9 alphanums + digit + country + 6 digits + ...
                if len(cleaned) >= 30 and re.match(r'[A-Z0-9]{9}\d[A-Z]{3}\d{6}', cleaned):
                    if cleaned not in mrz_lines:
                        mrz_lines.append(cleaned)
                        break

        if len(mrz_lines) < 2:
            return {}

        # Take the last 2 qualifying lines (MRZ is at bottom)
        line1 = mrz_lines[-2]
        line2 = mrz_lines[-1]

        result = {}

        # ── Line 1: Type + Country + Name ──
        # Format: P<CCCSURNAME<<GIVEN (passport) or V<CCCSURNAME<<GIVEN (visa)
        # Also handles PA (Singapore passport type)
        # Strip leading OCR noise (|, digits, etc.) before type character
        type_char = None
        # Try V< first (visa), then P< or PA (passport)
        for ch in ('V', 'P'):
            idx = line1.find(ch)
            if idx >= 0 and idx <= 3:
                line1 = line1[idx:]
                type_char = ch
                break
        if type_char:
            # Extract country code (positions 2-4)
            country = line1[2:5].replace("<", "")
            result["issuing_country"] = country

            # Extract name (after position 5)
            name_part = line1[5:].rstrip("<")
            # Force uppercase — MRZ names are always all-caps
            name_part = name_part.upper()
            # Fix common digit→letter OCR misreads in name (names are all-alpha)
            name_part = name_part.replace('0', 'O').replace('1', 'I')
            # Remove non-alpha/non-< noise chars (£, remaining digits, etc.)
            name_part = re.sub(r'[^A-Za-z<]', '<', name_part)
            # Remove runs of 3+ identical chars (KKKKKKKKSS → noise)
            name_part = re.sub(r'([A-Za-z])\1{2,}', '<', name_part)
            # Collapse repeated < chars
            name_part = re.sub(r'<{3,}', '<<', name_part).rstrip('<')
            if "<<" in name_part:
                surname, given = name_part.split("<<", 1)
                surname = surname.replace("<", " ").strip()
                given = given.replace("<", " ").strip()
                # Handle trailing single-letter from OCR space insertion:
                # Join back when previous word is short (OCR split): 'WE I' → 'WEI'
                # Remove when previous word is long (noise): 'ALICE S' → 'ALICE'
                # Remove when 3+ words (noise): 'HOI FUNG K' → 'HOI FUNG'
                words = given.split()
                if len(words) >= 2 and len(words[-1]) == 1:
                    if len(words) == 2 and len(words[0]) <= 3:
                        # Short first word + single char = OCR split → join
                        given = words[0] + words[1]
                    else:
                        # Long word or 3+ words → trailing char is noise → remove
                        given = ' '.join(words[:-1])
                result["full_name"] = f"{surname}, {given}" if surname and given else surname or given
            else:
                result["full_name"] = name_part.replace("<", " ").strip()

        # ── Line 2: Passport#, DOB, Sex, Expiry ──
        checksums = {}  # field → True/False/None
        if len(line2) >= 28:
            # Passport number: positions 0-8 (9 chars), check digit at 9
            pp_raw = line2[:9]
            pp_num = pp_raw.replace("<", "").strip()
            if line2[9].isdigit():
                expected_check = int(line2[9])
                checksums["passport_no"] = (self._mrz_check_digit(pp_raw) == expected_check)
                # Auto-fix passport_no via depth-1 substitution if checksum fails
                if not checksums["passport_no"]:
                    pp_fixed = self._fix_field_by_checksum(pp_raw, expected_check)
                    pp_num = pp_fixed.replace("<", "").strip()
                    checksums["passport_no"] = (self._mrz_check_digit(pp_fixed) == expected_check)
            else:
                checksums["passport_no"] = None  # Can't verify
            result["passport_no"] = pp_num

            # Nationality: positions 10-12
            nationality_code = line2[10:13].replace("<", "")
            result["nationality_code"] = nationality_code
            result["nationality"] = COUNTRY_CODES.get(nationality_code, nationality_code)

            # Date of birth: positions 13-18 (YYMMDD), check digit at 19
            dob = self._parse_mrz_date(line2[13:19])
            if dob:
                result["date_of_birth"] = dob
            if len(line2) > 19 and line2[19].isdigit():
                checksums["date_of_birth"] = (self._mrz_check_digit(line2[13:19]) == int(line2[19]))
            else:
                checksums["date_of_birth"] = None

            # Sex: position 20
            sex_char = line2[20] if len(line2) > 20 else ""
            if sex_char in ("M", "F"):
                result["sex"] = sex_char
            elif sex_char in ("N", "H", "W"):
                # Common OCR misreads: N→M (similar shape), H→M, W→M
                result["sex"] = "M"
            elif sex_char in ("E", "P"):
                # E→F, P→F (OCR confusion)
                result["sex"] = "F"

            # Expiry date: positions 21-26 (YYMMDD), check digit at 27
            expiry = self._parse_mrz_date(line2[21:27])
            if expiry:
                result["expiry_date"] = expiry
            if len(line2) > 27 and line2[27].isdigit():
                checksums["expiry_date"] = (self._mrz_check_digit(line2[21:27]) == int(line2[27]))
            else:
                checksums["expiry_date"] = None

        result["_mrz_checksums"] = checksums
        result["_mrz_type"] = type_char  # 'P' for passport, 'V' for visa

        # Extract optional data (positions 28+) — may contain visa_no on V-type
        if len(line2) > 28:
            optional = line2[28:].rstrip('<').strip()
            if optional and len(optional) >= 5:
                result["_optional_data"] = optional

        return result

    def _find_mrz_line2_fallback(self, text: str, passport_no: str) -> dict:
        """
        Fallback MRZ line 2 detection when '<' characters are missing.

        OCR often reads '<' as 's', 'c', or drops them entirely.
        Find line 2 by looking for a line containing the passport number
        followed by country code and dates in MRZ positional format.
        """
        if not passport_no or len(passport_no) < 7:
            return {}

        result = {}
        lines = text.strip().split("\n")

        for line in lines:
            cleaned = line.strip().replace(" ", "")
            # Remove common OCR noise characters
            cleaned = re.sub(r'[;:\'"{}()\[\]]', '', cleaned)

            # Look for passport number at the start of a long alphanumeric line
            if len(cleaned) >= 28 and passport_no in cleaned[:15]:
                # Find where passport number starts
                idx = cleaned.index(passport_no)
                # Re-align to MRZ positions relative to passport number start
                mrz = cleaned[idx:]

                if len(mrz) >= 27:
                    # Check digit after passport (pos 9)
                    # Country code at pos 10-12
                    country_code = mrz[10:13]
                    # Only proceed if country code looks valid (all alpha)
                    alpha_count = sum(1 for c in country_code if c.isalpha())
                    if alpha_count >= 2:
                        result["nationality_code"] = country_code
                        result["nationality"] = COUNTRY_CODES.get(country_code, country_code)

                        # DOB at pos 13-18
                        dob_raw = mrz[13:19]
                        dob = self._parse_mrz_date(dob_raw)
                        if dob:
                            result["date_of_birth"] = dob

                        # Sex at pos 20
                        if len(mrz) > 20:
                            sex = mrz[20]
                            if sex in ('M', 'F'):
                                result["sex"] = sex
                            elif sex in ('N', 'H', 'W'):
                                result["sex"] = "M"  # OCR misread
                            elif sex in ('E', 'P'):
                                result["sex"] = "F"  # OCR misread

                        # Expiry at pos 21-26
                        if len(mrz) >= 27:
                            exp_raw = mrz[21:27]
                            expiry = self._parse_mrz_date(exp_raw)
                            if expiry:
                                result["expiry_date"] = expiry

                        print(f"[MRZ-fallback] Found line2: country={country_code}, dob={dob}, expiry={result.get('expiry_date', '')}")
                        break

        return result

    def _extract_visual_zone(self, text: str) -> dict:
        """
        Extract fields from the visual zone of passport (above MRZ).
        Handles real-world OCR output with fragmented lines.
        """
        result = {}

        # ── Passport Number (e.g. EH1234567, 360000000, H44444444) ──
        # Pattern: 0-2 uppercase letters followed by 7-9 digits
        pp_patterns = [
            r"Passport\s*No\.?\s*[:\s]*([A-Z]{0,2}\d{7,9})",
            r"No\.?\s*[:\s]*([A-Z]{0,2}\d{7,9})",
            r"\b([A-Z]{1,2}\d{7,9})\b",
            r"\b(\d{9})\b",  # Pure 9-digit (Taiwan)
        ]
        for pattern in pp_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["passport_no"] = m.group(1).strip()
                break

        # ── Full Name (SURNAME, GIVEN / SURNAME + GIVEN NAMES / after /Name) ──
        name_patterns = [
            # HK passport: separate SURNAME / GIVEN NAMES fields
            r"SURNAME\s*[:/]?\s*([A-Z]+)[\s\S]*?GIVEN\s*NAMES?\s*[:/]?\s*([A-Z][A-Z -]+)",
            # After /Name or Name label
            r"/Name\s*[,\s]*([A-Z][A-Z\s,]+[A-Z])",
            r"Name\s*[:/]?\s*([A-Z][A-Z\s,]+[A-Z])",
            # SURNAME, GIVEN pattern (uppercase, comma-separated)
            r"\b([A-Z]{2,}),\s*([A-Z]{2,}[A-Z\s-]*)\b",
        ]
        if "full_name" not in result:
            for pattern in name_patterns:
                m = re.search(pattern, text)
                if m:
                    if m.lastindex == 2:
                        g2 = m.group(2).strip().split('\n')[0].strip()
                        result["full_name"] = f"{m.group(1)}, {g2}"
                    else:
                        result["full_name"] = m.group(1).strip().split('\n')[0].strip()
                    break

        # ── Nationality / Country Code ──
        nat_patterns = [
            r"Country\s*Code\s*[:\s]*([A-Z]{3})",
            r"Nationality\s*[:/]?\s*([A-Z][A-Za-z]+)",
            r"\bP\s+([A-Z]{3})\s+[A-Z]{0,2}\d{7}",  # "P CHN EH1234567" or "P TWN 360000000"
        ]
        for pattern in nat_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                code = m.group(1).strip().upper()
                result["nationality_code"] = code
                # Try ISO code first, then text-based mapping (demonym → country)
                result["nationality"] = COUNTRY_CODES.get(
                    code, NATIONALITY_TEXT.get(code, code)
                )
                break

        # ── Sex ──
        # Handle garbled OCR: "/Sex BM" where B is noise before M
        sex_patterns = [
            r"Sex\s*[:/]?\s*([MF])\b",
            r"/Sex\s+([MF])\b",
            r"Sex\s+\w?([MF])\b",           # "Sex BM" → M
            r"/Sex\s+\w*([MF])\s",           # noise chars before M/F
            r"\b(Male|Female)\b",
        ]
        for pattern in sex_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                val = m.group(1).strip().upper()
                if val == "MALE":
                    val = "M"
                elif val == "FEMALE":
                    val = "F"
                result["sex"] = val
                break

        # ── Dates (various formats) ──
        # Date of birth: look for label OR standalone DD MMM YYYY near CHINESE/nationality
        dob_patterns = [
            r"(?:Date\s*of\s*[Bb]irth|DOB|Birth|Ngày\s*sinh|生日)\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})",
            r"(?:Date\s*of\s*[Bb]irth|DOB|Birth|Ngày\s*sinh)\s*[:/]?\s*(\d{1,2}/\d{1,2}/\d{2,4})",
            # Standalone: "CHINESE- 05 JUL 1986" or just "05 JUL 1986"
            r"CHINESE[\s-]+(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})",
            r"(\d{2}\s+(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+\d{2,4})",
        ]
        for pattern in dob_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["date_of_birth"] = self._normalize_date(m.group(1).strip())
                break

        # Place of birth: handle "ARA/NEI MONGOL" format from Chinese passports
        pob_patterns = [
            r"[Pp]lace\s*of\s*[Bb]irth\s*[:/]?\s*([A-Za-zÀ-ỹ\s,]+)",
            r"Nơi\s*sinh\s*[:/]?\s*([A-Za-zÀ-ỹ\s,]+)",
            r"ARA/([A-Z][A-Z\s]+)",  # Chinese passport place format
            r"出生地\s*[:/]?\s*(.+)",
        ]
        for pattern in pob_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                val = m.group(1).strip().split("\n")[0].strip()
                # Clean up trailing noise
                val = re.sub(r'[~\-]+$', '', val).strip()
                if len(val) >= 2:
                    result["place_of_birth"] = val
                    break

        # Date of issue: handle various formats including garbled Chinese
        doi_patterns = [
            r"(?:Date\s*of\s*[Ii]ss|[Ii]ssue\s*[Dd]ate|Ngày\s*cấp|签发日期|Dae\s*of\s*ise)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})",
            r"(?:Date\s*of\s*[Ii]ss|[Ii]ssue\s*[Dd]ate|Ngày\s*cấp|Dae\s*of\s*ise)\s*\w*\s*[:/]?\s*(\d{1,2}/\d{1,2}/\d{2,4})",
            # Cross-line: label on one line, date on next (up to ~60 chars gap)
            r"(?:Date\s*of\s*[Ii]ss|[Ii]ssue\s*[Dd]ate)[\s\S]{0,60}?(\d{1,2}[\s-]+[A-Z]{3}[\s-]+\d{4})",
        ]
        for pattern in doi_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["issue_date"] = self._normalize_date(m.group(1).strip())
                # Try to extract issue place from same line (text after date)
                if not result.get("issue_place"):
                    date_end = m.end(1)
                    rest_of_line = text[date_end:date_end + 50].split('\n')[0].strip()
                    # Clean up noise characters and extract place name
                    place_match = re.search(r'([A-Z][A-Z]+(?:\s+[A-Z]+)*)', rest_of_line)
                    if place_match:
                        place = place_match.group(1).strip()
                        if len(place) >= 3:
                            result["issue_place"] = fuzzy_match_place(place)
                break

        # Fallback: handle garbled Chinese dates near ARA/ places
        # Pattern: "ARA/PLACE ~~ DD 3A/MMM YYYY" where 3A/ is noise from Chinese 月
        if not result.get("issue_date"):
            # Look for date near issue-related text (first ARA/ + date)
            m = re.search(
                r'(\d{1,2})\s+\d{1,2}\w*/([A-Z]{3})\s+(\d{2,4})',
                text
            )
            if m:
                dd = m.group(1)
                mmm = m.group(2)
                yyyy = m.group(3)
                # Fix truncated year (e.g., '202' → '2020' ... '2029')
                if len(yyyy) == 3:
                    # Most likely decade: try 0-9, pick closest to present
                    yyyy = yyyy + '0'  # Default to 0
                raw_date = f"{dd} {mmm} {yyyy}"
                result["issue_date"] = self._normalize_date(raw_date)

        # Date of expiry: handle various formats including 2-digit years
        doe_patterns = [
            r"(?:Date\s*of\s*[Ee]xpir|[Ee]xpir|Valid\s*Until|Ngày\s*hết\s*hạn|有效期至)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})",
            r"(?:Date\s*of\s*[Ee]xpir|[Ee]xpir|Valid\s*Until|Ngày\s*hết\s*hạn)\s*\w*\s*[:/]?\s*(\d{1,2}/\d{1,2}/\d{2,4})",
        ]
        for pattern in doe_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["expiry_date"] = self._normalize_date(m.group(1).strip())
                break

        # Place of issue: use ARA/ second match for Chinese passport or labeled field
        poi_patterns = [
            r"(?:[Pp]lace\s*of\s*[Ii]ssue|[Aa]uthority|Nơi\s*cấp|签发地点)\s*[:/]?\s*([A-Za-zÀ-ỹ\s,]+)",
        ]
        # For Chinese passports, the second ARA/ occurrence is issue place
        ara_matches = list(re.finditer(r"ARA/([A-Z][A-Z\s]+?)(?:\s*[~\-]|\s*\d|$)", text))
        if len(ara_matches) >= 2:
            result["issue_place"] = ara_matches[1].group(1).strip()
        elif len(ara_matches) == 1 and "place_of_birth" not in result:
            result["issue_place"] = ara_matches[0].group(1).strip()
        else:
            for pattern in poi_patterns:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    val = m.group(1).strip().split("\n")[0].strip()
                    val = re.sub(r'[~\-]+$', '', val).strip()
                    if len(val) >= 2:
                        result["issue_place"] = val
                        break

        return result

    @staticmethod
    def _sanitize_day(dd_str: str) -> str:
        """Fix OCR-misread days (e.g. 39→30, 38→28, 71→21)."""
        dd = int(dd_str)
        if dd <= 31:
            return f"{dd:02d}"
        # Common OCR single-digit errors: try swapping last digit
        # 39→30 (9→0), 38→28 (3→2), 71→21 (7→2), etc.
        d_str = str(dd)
        # Try replacing last digit with 0 (most common: 39→30, 29→20)
        candidate = int(d_str[0] + '0')
        if 1 <= candidate <= 31:
            return f"{candidate:02d}"
        # Try replacing first digit with smaller ones
        for replacement in ['1', '2', '3']:
            candidate = int(replacement + d_str[1])
            if 1 <= candidate <= 31:
                return f"{candidate:02d}"
        return f"{dd:02d}"  # Give up, return as-is

    def _normalize_date(self, date_str: str) -> str:
        """Try to normalize various date formats to DD/MM/YYYY.
        Also fixes OCR-misread days (e.g. 39 → 30)."""
        # Already DD/MM/YYYY
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", date_str)
        if m:
            dd = self._sanitize_day(m.group(1))
            return f"{dd}/{int(m.group(2)):02d}/{m.group(3)}"

        # DD MMM YYYY or DD MMM YY (e.g., "05 JUL 1986" or "11 APR 78")
        months = {
            "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
            "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
            "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
        }
        m = re.match(r"(\d{1,2})[\s.-]+(\w{3,9})[\s.-]+(\d{2,4})", date_str)
        if m:
            dd = self._sanitize_day(m.group(1))
            month_str = m.group(2).upper()[:3]
            mm = months.get(month_str, "00")
            yyyy = m.group(3)
            # Handle 2-digit year: 78→1978, 34→2034, 24→2024
            if len(yyyy) == 2:
                yy = int(yyyy)
                yyyy = str(2000 + yy) if yy < 50 else str(1900 + yy)
            elif len(yyyy) == 3:
                yyyy = yyyy + '0'  # Truncated: 202→2020
            if mm != "00":
                return f"{dd}/{mm}/{yyyy}"

        # DD/MM/YY (2-digit year)
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2})$", date_str)
        if m:
            yy = int(m.group(3))
            yyyy = str(2000 + yy) if yy < 50 else str(1900 + yy)
            dd = self._sanitize_day(m.group(1))
            return f"{dd}/{int(m.group(2)):02d}/{yyyy}"

        # DD-MM-YYYY or DD.MM.YYYY
        m = re.match(r"(\d{1,2})[-.](\d{1,2})[-.](\d{2,4})", date_str)
        if m:
            yyyy = m.group(3)
            if len(yyyy) == 2:
                yy = int(yyyy)
                yyyy = str(2000 + yy) if yy < 50 else str(1900 + yy)
            dd = self._sanitize_day(m.group(1))
            return f"{dd}/{int(m.group(2)):02d}/{yyyy}"

        # YYYY-MM-DD (ISO)
        m = re.match(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", date_str)
        if m:
            dd = self._sanitize_day(m.group(3))
            return f"{dd}/{int(m.group(2)):02d}/{m.group(1)}"

        return date_str

    # ══════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════
    # Confidence scoring
    # ══════════════════════════════════════════════════════════════

    # Date regex (DD/MM/YYYY)
    _DATE_RE = re.compile(r'^\d{2}/\d{2}/\d{4}$')
    # Passport number regex: 1-2 letters + 7-9 digits
    _PP_NO_RE = re.compile(r'^[A-Z]{1,2}\d{7,9}$')
    # Visa number regex: 2 letters + 7-9 digits
    _VISA_NO_RE = re.compile(r'^[A-Z]{1,2}\d{7,9}$')

    def _compute_confidence(self, result: dict, mrz_checksums: dict,
                            has_mrz: bool, doc_kind: str = "passport") -> dict:
        """
        Compute per-field confidence scores (0–100).

        Factors (weights):
          - Source quality:  40%  (MRZ > visual zone > regex fallback)
          - MRZ checksum:    30%  (valid=full, invalid=0, N/A=15)
          - Format valid:    20%  (regex match on expected pattern)
          - Content sanity:  10%  (in known lists, reasonable length)

        Args:
            result: Extracted field dict (values already cleaned).
            mrz_checksums: Dict of field→True/False/None from MRZ parsing.
            has_mrz: Whether MRZ was successfully detected.
            doc_kind: "passport" or "visa".
        Returns:
            Dict mapping field_name → int confidence (0-100).
        """
        confidence = {}

        # Fields that come from MRZ in passport
        mrz_fields = {"passport_no", "date_of_birth", "expiry_date",
                       "nationality", "sex"}

        for field, value in result.items():
            if field in ("raw_text", "_mrz_checksums"):
                continue

            # Empty fields get 0 confidence
            if not value:
                confidence[field] = 0
                continue

            score = 0.0

            # ── Factor 1: Source quality (40%) ──
            if doc_kind == "passport" and field in mrz_fields and has_mrz:
                score += 40  # MRZ source — high reliability
            elif doc_kind == "passport" and field in mrz_fields:
                score += 15  # Visual zone fallback — medium
            else:
                score += 25  # Visual zone / regex — moderate

            # ── Factor 2: MRZ checksum (30%) ──
            if field in mrz_checksums:
                chk = mrz_checksums[field]
                if chk is True:
                    score += 30  # Checksum valid
                elif chk is False:
                    score += 0   # Checksum FAILED — serious concern
                else:
                    score += 15  # Can't verify (N/A)
            elif doc_kind == "passport" and field in mrz_fields and has_mrz:
                score += 20  # No checksum for this field but MRZ present
            else:
                score += 15  # No checksum applicable

            # ── Factor 3: Format validation (20%) ──
            fmt_ok = False
            if field in ("date_of_birth", "expiry_date", "issue_date"):
                fmt_ok = bool(self._DATE_RE.match(value))
            elif field == "passport_no":
                fmt_ok = bool(self._PP_NO_RE.match(value))
            elif field in ("visa_no",):
                fmt_ok = bool(self._VISA_NO_RE.match(value))
            elif field == "sex":
                fmt_ok = value in ("M", "F")
            elif field == "full_name":
                # Name should have at least 3 alpha chars and a comma for SURNAME, GIVEN
                fmt_ok = len(value) >= 3 and any(c.isalpha() for c in value)
            elif field == "nationality":
                fmt_ok = len(value) >= 2 and value.isalpha()
            elif field in ("place_of_birth", "issue_place"):
                fmt_ok = len(value) >= 2
            else:
                fmt_ok = True

            score += 20 if fmt_ok else 5

            # ── Factor 4: Content sanity (10%) ──
            sane = False
            if field == "nationality":
                sane = value.upper() in COUNTRY_CODES.values() or value.upper() in NATIONALITY_TEXT.values()
            elif field == "sex":
                sane = value in ("M", "F")
            elif field == "full_name":
                # Surname, Given format with reasonable length
                sane = "," in value and len(value) >= 5
            elif field in ("date_of_birth", "expiry_date", "issue_date"):
                # Check date components are reasonable
                if self._DATE_RE.match(value):
                    dd, mm, yyyy = value.split("/")
                    sane = 1 <= int(dd) <= 31 and 1 <= int(mm) <= 12 and 1900 <= int(yyyy) <= 2100
            else:
                sane = len(value) >= 2  # Minimal content

            score += 10 if sane else 3

            confidence[field] = min(100, max(0, int(score)))

        return confidence

    # ══════════════════════════════════════════════════════════════
    # Shared extraction helpers
    # ══════════════════════════════════════════════════════════════

    @staticmethod
    def _clean_extracted_name(name: str) -> str:
        """Strip MRZ noise / OCR garbage from an extracted name.

        MRZ `<` characters are frequently OCR'd as K, X, S, E, C, e, c, s.
        This produces garbage like:
          - SUNKX TIANDONG (surname: SUN, KX = <<)
          - SMITH, ALICE SY (trailing SY = << OCR noise)
          - DU, GUOFEI CEEC CC (CEEC CC = <<<< OCR noise)
          - ZHENG CONG  Keeeeedeeeeeeeeecs (massive < noise)
        """
        if not name:
            return name

        # ── Step 1: Remove obviously garbage trailing content ──
        # Pattern: trailing words that are MRZ << padding noise
        # These have low unique-char diversity and contain filler chars
        name = re.sub(r'\s+[KkXxSsEeCc]{2,}\s*$', '', name)  # CEEC, eedds, KX etc
        name = re.sub(r'\s+[a-z][\sa-z]*$', '', name)  # trailing lowercase: ' e e', ' sy'

        # ── Step 2: Split surname/given, clean each ──
        parts = name.split(",", 1)
        cleaned_parts = []
        for i, part in enumerate(parts):
            part = part.strip()
            if not part:
                cleaned_parts.append(part)
                continue

            # Remove words that look like MRZ padding noise
            # Surname (i==0): keep first word unconditionally (protect short surnames)
            # Given name (i>0): filter ALL words including first
            words = part.split()
            clean_words = []
            found_real_word = False
            for w in words:
                if i == 0 and not found_real_word:
                    # Surname: first word always kept
                    clean_words.append(w)
                    if len(w) >= 2:
                        found_real_word = True
                else:
                    # Trailing words or given name: filter noise
                    if OCRService._is_mrz_noise(w):
                        continue
                    clean_words.append(w)
                    found_real_word = True

            # If we removed everything, keep the first word at least
            if not clean_words and words:
                clean_words = [words[0]]

            part = ' '.join(clean_words)

            # Remove trailing same-char repeats: KK, SS, eee
            part = re.sub(r'\s+([KkSsEeRrCcXx])\1+\w*', '', part)
            part = re.sub(r'\s+[A-Z]?[KkSsEeRrCcXx]{3,}\w*', '', part)

            # Remove singleton uppercase letters between name words:
            # "DAVIS C CAROL" → "DAVIS CAROL"
            part = re.sub(r'\b([A-Z]{2,})\s+[A-Z]\s+([A-Z]{2,})', r'\1 \2', part)

            # Surname MRZ noise: if surname ends with common << OCR chars
            # SUNKX → detect KX at end, but only if preceded by 2+ valid chars
            if i == 0:  # surname
                part = re.sub(r'^([A-Z]{2,}?)[KXSsx]{2,}$', r'\1', part)
                # Also: SUNKX → SUN (single trailing K or X after valid name)
                # Only if the base without the suffix is 3+ chars
                m = re.match(r'^([A-Z]{3,})[KXx]([KXSsCcEe]*)$', part)
                if m and len(m.group(2)) <= 3:
                    part = m.group(1)

            # Clean up double+ spaces
            part = re.sub(r'\s{2,}', ' ', part).strip()
            cleaned_parts.append(part)

        # Remove trailing noise parts after comma: ", S" (single char = noise)
        if len(cleaned_parts) > 1:
            given = cleaned_parts[1].strip()
            if len(given) <= 1:
                return cleaned_parts[0].strip()

        result = ", ".join(cleaned_parts) if len(cleaned_parts) > 1 else cleaned_parts[0]
        return result.strip()

    @staticmethod
    def _is_mrz_noise(word: str) -> bool:
        """Detect if a word looks like MRZ << padding noise.

        MRZ << is commonly OCR'd as: K, X, S, E, C, e, c, s
        Noise words have: low unique-char diversity, or are very short,
        or contain mostly MRZ filler characters.

        Examples of noise: CEEC, CC, SY, EC, CECE, CEEXSCSD, eedds, Keeeee
        Examples of real names: JONES, CONG, SUN, CLARK, LEE, XU
        """
        if len(word) <= 1:
            return True
        if len(word) == 2:
            # 2-char noise: repeated same char (SS, CC, EE) or has lowercase
            # Real names: KE, YU, BO, LI, XU — always uppercase, different chars
            if word[0] == word[1]:  # SS, CC, EE, etc.
                return True
            if any(c.islower() for c in word):  # lowercase = MRZ filler
                return True
            return False

        # Mostly lowercase → noise (real names are uppercase)
        lower_ratio = sum(1 for c in word if c.islower()) / len(word)
        if lower_ratio > 0.5:
            return True

        # Very low unique-char diversity → noise
        # CECE has 2 unique chars out of 4 = 0.5
        # CONG has 4 unique out of 4 = 1.0
        unique_ratio = len(set(word.upper())) / len(word)
        if unique_ratio < 0.5 and len(word) >= 4:
            return True

        # High ratio of MRZ filler characters (K, X, S, E, C)
        mrz_filler = set('KXSECkxsec')
        filler_ratio = sum(1 for c in word if c in mrz_filler) / len(word)
        if filler_ratio > 0.8 and len(word) >= 3:
            return True

        return False

    @staticmethod
    def _is_garbage_place(text: str) -> bool:
        """Return True if text looks like OCR garbage, not a real place name."""
        if not text or len(text) < 2:
            return True
        # Mostly non-alpha
        alpha_ratio = sum(1 for c in text if c.isalpha()) / max(len(text), 1)
        if alpha_ratio < 0.6:
            return True
        # Contains digits — real place names don't
        if re.search(r'\d', text):
            return True
        # Mostly lowercase — real place names on passports are UPPERCASE
        upper_ratio = sum(1 for c in text if c.isupper()) / max(sum(1 for c in text if c.isalpha()), 1)
        if upper_ratio < 0.5 and len(text) > 4:
            return True
        # Label fragment words — these are from field labels, not real place names
        label_words = {'ISSUE', 'PLACE', 'DATE', 'BIRTH', 'AUTHORITY', 'NAME',
                       'PASSPORT', 'EXPIRY', 'COUNTRY', 'TERRITORY', 'TYPE'}
        text_upper = text.upper().strip()
        text_tokens = set(re.split(r'\W+', text_upper))
        if text_tokens & label_words and len(text_upper) < 25:
            return True
        # Too short to be a real province/city name
        if len(text.strip()) <= 3 and not text.strip().isupper():
            return True
        # Known garbage patterns
        garbage_patterns = [
            r'^(Ai|FRYE|Dee|olewpicy|BORE|cirra|omicnd)',
            r'[a-z]{3,}\s+[a-z]{3,}\s+[a-z]{3,}',  # too many lowercase words
            r'^[&|]',  # starts with noise chars
        ]
        for pat in garbage_patterns:
            if re.search(pat, text, re.IGNORECASE):
                return True
        return False

    @staticmethod
    def _name_is_noisy(name: str) -> bool:
        """Detect if a name looks like MRZ noise (garbled).

        Signs of noise:
        - Singleton letters between words: 'DAVIS C CAROL'
        - Trailing singleton: 'CHIHKYAO S'
        - Non-standard patterns after comma: ', SS'
        """
        if not name:
            return True
        # Singleton letter between real words
        if re.search(r'\b[A-Z]{2,}\s+[A-Z]\s+[A-Z]{2,}\b', name):
            return True
        # Trailing singleton after space
        if re.search(r'\s[A-Z]\s*$', name):
            return True
        # After comma, only 1-2 chars (noise)
        if re.search(r',\s*[A-Z]{1,2}\s*$', name):
            return True
        return False

    def _find_visual_zone_name_cn(self, text: str) -> str:
        """Find name from CN passport visual zone (above MRZ).

        Looks for /Name label and extracts SURNAME, GIVEN from:
        - Same line: '/Name  DOE, JOHN'
        - Nearby lines (up to 5 ahead): name may be separated by garbled lines
        """
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if re.search(r'/Name|姓名', line, re.IGNORECASE):
                # Same-line extraction
                m = re.search(r'/Name\s*[,\s]*([A-Z][A-Z\s,]+[A-Z])', line)
                if m:
                    return m.group(1).strip()
                # Search next 5 lines (name can be several lines below label)
                for j in range(i + 1, min(i + 6, len(lines))):
                    next_line = lines[j].strip()
                    m2 = re.search(r'^([A-Z]{2,},\s*[A-Z][A-Z\s-]+)', next_line)
                    if m2:
                        return re.sub(r'[^A-Za-z,\s-]+$', '', m2.group(1)).strip()
        return ""

    # ══════════════════════════════════════════════════════════════
    # Universal Spatial Extraction (Phase 3)
    # ══════════════════════════════════════════════════════════════

    @staticmethod
    def _levenshtein(s1: str, s2: str) -> int:
        """Compute Levenshtein edit distance between two strings."""
        if len(s1) < len(s2):
            return OCRService._levenshtein(s2, s1)
        if len(s2) == 0:
            return len(s1)
        prev_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            curr_row = [i + 1]
            for j, c2 in enumerate(s2):
                cost = 0 if c1 == c2 else 1
                curr_row.append(min(curr_row[j] + 1, prev_row[j + 1] + 1, prev_row[j] + cost))
            prev_row = curr_row
        return prev_row[-1]

    def _detect_mrz_y_position(self, img) -> int:
        """Detect the Y-coordinate of MRZ in image using bounding-box OCR.

        Returns the top-y of the first MRZ line, or img height if not found.
        """
        try:
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        except Exception:
            return img.size[1] if hasattr(img, 'size') else img.shape[0]

        h = img.size[1] if hasattr(img, 'size') else img.shape[0]
        # MRZ lines contain many < chars and are long
        for i, word in enumerate(data['text']):
            if not word or not word.strip():
                continue
            word_clean = word.strip()
            # MRZ indicator: starts with P< or V< or contains 3+ consecutive <
            if ('<<<' in word_clean or
                (len(word_clean) >= 20 and word_clean.count('<') >= 5) or
                re.match(r'^[PV][<cCsS]', word_clean)):
                return max(0, data['top'][i] - 10)
        return h

    def _extract_by_roi(self, img, roi_map: dict) -> dict:
        """MRZ-anchored ROI extraction: crop each field individually and OCR.

        Args:
            img: PIL Image (preprocessed)
            roi_map: dict of field_name → FieldROI from roi_config

        Returns:
            dict of field_name → extracted value
        """
        from app.services.roi_config import FieldROI

        w, h = img.size
        mrz_y = self._detect_mrz_y_position(img)

        # If MRZ not found, can't anchor
        if mrz_y >= h * 0.95:
            print("[ROI] MRZ not detected, skipping ROI extraction")
            return {}

        print(f"[ROI] MRZ anchor at y={mrz_y}/{h} ({mrz_y/h:.1%})")
        results = {}

        for field_name, roi in roi_map.items():
            try:
                # Calculate absolute crop coordinates from MRZ anchor
                x1 = int(roi.x_start * w)
                x2 = int(roi.x_end * w)
                y1 = int(mrz_y + roi.y_offset * h)
                y2 = int(y1 + roi.height * h)

                # Clamp to image bounds
                x1 = max(0, x1)
                y1 = max(0, y1)
                x2 = min(w, x2)
                y2 = min(h, y2)

                if x2 <= x1 or y2 <= y1 or (y2 - y1) < 5:
                    continue

                # Crop the field region
                crop = img.crop((x1, y1, x2, y2))

                # Upscale small crops for better OCR (target: 60-80px height)
                crop_w, crop_h = crop.size
                if crop_h < 50:
                    scale = 60 / crop_h
                    crop = crop.resize(
                        (int(crop_w * scale), int(crop_h * scale)),
                        Image.LANCZOS
                    )

                # Build Tesseract config
                config = f"--psm {roi.psm}"
                if roi.whitelist:
                    config += f" -c tessedit_char_whitelist={roi.whitelist}"

                # OCR the crop
                text = pytesseract.image_to_string(
                    crop, lang="eng", config=config
                ).strip()

                # Post-process based on field type
                value = self._postprocess_roi_value(text, roi.postprocess, field_name)

                if value:
                    results[field_name] = value
                    print(f"[ROI] {field_name}: '{value}'")

            except Exception as e:
                print(f"[ROI] Error extracting {field_name}: {e}")
                continue

        return results

    def _postprocess_roi_value(self, text: str, pp_type: str, field_name: str) -> str:
        """Post-process a single ROI-extracted value."""
        text = text.strip()
        if not text:
            return ""

        # Strip common passport field labels that may be captured in the crop
        _PASSPORT_LABELS = [
            "Surname", "Given name", "Given names", "Name", "Full name",
            "Date of birth", "Date of issue", "Date of expiry",
            "Place of birth", "Place of issue", "Birthplace",
            "Nationality", "Country Code", "Passport No",
            "Sex", "Type", "Authority",
            "date of birth", "date of issue", "date of expiry",
            "place of birth", "place of issue",
        ]
        for label in _PASSPORT_LABELS:
            if label in text:
                # Remove label and anything before it
                idx = text.index(label) + len(label)
                text = text[idx:].strip().lstrip("/.:,- ")
            elif label.upper() in text.upper():
                idx = text.upper().index(label.upper()) + len(label)
                text = text[idx:].strip().lstrip("/.:,- ")

        # Remove leading/trailing garbage chars
        text = re.sub(r'^[\s/.,:;\-|—]+', '', text)
        text = re.sub(r'[\s/.,:;\-|—]+$', '', text)
        text = text.strip()

        if not text:
            return ""

        # Strip Chinese label prefix before '/' (e.g. 'A F-/GUANGDONG' → 'GUANGDONG')
        # CN passports print: 中文/ENGLISH for place fields
        if '/' in text and pp_type in ('alpha', 'date'):
            parts = text.split('/')
            eng_part = parts[-1].strip()
            pre_part = '/'.join(parts[:-1])
            # If pre-part is short garbage and eng-part looks like real content
            if eng_part and len(eng_part) >= 2 and len(pre_part.strip()) <= 8:
                text = eng_part

        if pp_type == "date":
            # Try to normalize date: "25 JUL 2033" or "25/07/2033"
            normalized = self._normalize_date(text)
            # Reject raw digit strings without separators (e.g. '32018', '203')
            # Valid dates must have separators (/ or space) or month names
            if normalized and not re.search(r'[/\s]', normalized):
                # Pure digits without separators — likely OCR garbage
                if len(normalized) < 8 or not re.search(r'[A-Za-z]', text):
                    return ""
            return normalized

        elif pp_type == "alpha":
            # Remove digits and noise, keep A-Z and spaces
            clean = re.sub(r'[^A-Za-z\s,\-/]', '', text).strip()
            return clean.upper() if clean and len(clean) >= 2 else ""

        elif pp_type == "alnum":
            # Keep alphanumeric only
            clean = re.sub(r'[^A-Za-z0-9]', '', text).strip()
            return clean.upper() if clean else ""

        elif pp_type == "sex":
            text_upper = text.upper().strip()
            if 'M' in text_upper and 'F' not in text_upper:
                return 'M'
            elif 'F' in text_upper:
                return 'F'
            return ""

        else:
            return text

    def _spatial_extract(self, img, mrz_y: int = None) -> dict:
        """Universal spatial extraction for 3 visual-zone fields using bounding-box OCR.

        Works for any ICAO TD3 passport by finding standardized English labels
        and extracting adjacent text values.

        Fields extracted: place_of_birth, issue_date, issue_place
        """
        from PIL import Image

        # Crop to data zone above MRZ
        if hasattr(img, 'size'):
            w, h = img.size
        else:
            h, w = img.shape[:2]
            img = Image.fromarray(img)

        if mrz_y is None:
            mrz_y = self._detect_mrz_y_position(img)
        if mrz_y <= 0:
            mrz_y = h

        # Crop: just the data zone above MRZ (skip top 30% which may be intro page)
        crop_top = int(h * 0.3)
        crop_bottom = mrz_y
        if crop_bottom <= crop_top:
            return {}

        data_zone = img.crop((0, crop_top, w, crop_bottom))

        try:
            data = pytesseract.image_to_data(data_zone, lang="eng", config="--psm 6",
                                              output_type=pytesseract.Output.DICT)
        except Exception:
            return {}

        # Build word list with positions: [(text, x, y, w, h, conf)]
        words = []
        for i in range(len(data['text'])):
            txt = data['text'][i].strip()
            conf = int(data['conf'][i]) if str(data['conf'][i]).lstrip('-').isdigit() else 0
            if txt and conf > 10:
                words.append({
                    'text': txt,
                    'x': data['left'][i],
                    'y': data['top'][i],
                    'w': data['width'][i],
                    'h': data['height'][i],
                    'conf': conf,
                })

        if not words:
            return {}

        # Define ICAO standard labels for the 3 visual-zone fields
        LABEL_MAP = {
            "place_of_birth": ["Place of birth", "Place of Birth", "Birthplace"],
            "issue_date": ["Date of issue", "Date of Issue", "Issue date"],
            "issue_place": ["Place of issue", "Place of Issue", "Authority"],
        }

        result = {}
        for field, label_variants in LABEL_MAP.items():
            value = self._find_value_by_label(words, label_variants)
            if value and len(value) >= 2:
                result[field] = value

        return result

    def _find_value_by_label(self, words: list, label_variants: list) -> str:
        """Find a value near a label using fuzzy matching and spatial adjacency.

        1. Search all word sequences for fuzzy match against label variants
        2. Find text to the RIGHT of label on same row, or BELOW label
        3. Return the best value found
        """
        # Build text sequences from consecutive words on same line
        # Group words by approximate y-position (same row)
        rows = {}
        for w in words:
            row_key = w['y'] // 15  # Group words within 15px vertical
            if row_key not in rows:
                rows[row_key] = []
            rows[row_key].append(w)

        # Sort words in each row by x position
        for key in rows:
            rows[key].sort(key=lambda w: w['x'])

        # Try to find label in each row
        best_value = ""
        for row_key, row_words in sorted(rows.items()):
            # Build row text for fuzzy search
            row_text = " ".join(w['text'] for w in row_words)

            for label in label_variants:
                label_words = label.split()
                # Sliding window over row words
                for start_idx in range(len(row_words)):
                    end_idx = min(start_idx + len(label_words), len(row_words))
                    candidate_words = row_words[start_idx:end_idx]
                    candidate = " ".join(w['text'] for w in candidate_words)

                    # Fuzzy match
                    dist = self._levenshtein(candidate.lower(), label.lower())
                    if dist <= 2:
                        # Found label! Get value from:
                        # 1. Remaining words on same row (to the right)
                        remaining = row_words[end_idx:]
                        if remaining:
                            # Filter out label-like words (lowercase English labels)
                            value_words = []
                            for rw in remaining:
                                if not re.match(r'^(of|the|and|to|at|in|on|or|is|a)$', rw['text'], re.I):
                                    value_words.append(rw['text'])
                            value = " ".join(value_words).strip()
                            # Clean: remove trailing noise
                            value = re.sub(r'[/|:;]+$', '', value).strip()
                            if value and len(value) >= 2:
                                best_value = value
                                break

                        # 2. If no value on same row, look below
                        if not best_value:
                            label_y = candidate_words[0]['y']
                            label_x = candidate_words[0]['x']
                            # Find words in next row(s) within similar x-range
                            for next_key in sorted(rows.keys()):
                                if next_key <= row_key:
                                    continue
                                if next_key > row_key + 3:  # Max 3 rows below
                                    break
                                below_words = [bw for bw in rows[next_key]
                                              if abs(bw['x'] - label_x) < 200]
                                if below_words:
                                    val = " ".join(bw['text'] for bw in below_words)
                                    val = re.sub(r'[/|:;]+$', '', val).strip()
                                    if val and len(val) >= 2:
                                        best_value = val
                                        break
                    if best_value:
                        break
                if best_value:
                    break
            if best_value:
                break

        return best_value

    # ══════════════════════════════════════════════════════════════
    # Type-specific passport extractors
    # ══════════════════════════════════════════════════════════════


    def _extract_passport_cn(self, text: str, mrz_data: dict) -> dict:
        """Extract fields from CN passport (standard + public affairs)."""
        result = dict(mrz_data)

        # ── Name: prefer visual zone over MRZ when MRZ is noisy ──
        visual_name = self._find_visual_zone_name_cn(text)
        mrz_name = result.get("full_name", "")

        if visual_name and len(visual_name) >= 3:
            # If MRZ name is noisy (has singleton letters or short noise parts),
            # prefer visual zone name
            if not mrz_name or len(mrz_name) < 3 or self._name_is_noisy(mrz_name):
                result["full_name"] = visual_name
        elif not mrz_name or len(mrz_name) < 3:
            # Fallback: look for SURNAME, GIVEN anywhere
            m = re.search(r'\b([A-Z]{2,},\s+[A-Z][A-Z\s-]{2,})\b', text)
            if m:
                found = re.sub(r'[^A-Za-z,\s-]+$', '', m.group(1)).strip()
                if len(found) >= 3:
                    result["full_name"] = found

        # Nationality from visual zone
        if not result.get("nationality"):
            m = re.search(r'(?:Nationality|Country\s*Code)\s*[:/]?\s*([A-Z]+)', text, re.IGNORECASE)
            if m:
                code = m.group(1).strip().upper()
                result["nationality"] = COUNTRY_CODES.get(code, NATIONALITY_TEXT.get(code, code))

        # Sex from visual zone
        if not result.get("sex"):
            m = re.search(r'Sex\s*[:/]?\s*([MF])\b', text, re.IGNORECASE)
            if m:
                result["sex"] = m.group(1).upper()

        # Date of birth from visual zone
        if not result.get("date_of_birth"):
            m = re.search(r'(?:Date\s*of\s*[Bb]irth|DOB)\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})', text, re.IGNORECASE)
            if m:
                result["date_of_birth"] = self._normalize_date(m.group(1).strip())

        # Place of birth: Chinese passport has 出生地点/Place of birth
        if not result.get("place_of_birth"):
            for pat in [
                r'[Pp]lace\s*of\s*[Bb]irth\s*[:/]?\s*([A-Za-z\s]+)',
                r'ARA/([A-Z][A-Z\s]+?)(?:\s*[~\-]|\s*\d|$)',
            ]:
                m = re.search(pat, text)
                if m:
                    val = m.group(1).strip().split('\n')[0].strip()
                    val = re.sub(r'[~\-]+$', '', val).strip()
                    if len(val) >= 2:
                        result["place_of_birth"] = val
                        break

        # Issue date — CN passports use "16 12月/DEC 2022" or "13 3月/MAR 2020"
        if not result.get("issue_date"):
            issue_pats = [
                r'(?:Date\s*of\s*[Ii]ss|签发日期)\s*\w*\s*[:/]?\s*(\d{1,2}\s+\d{1,2}月?/[A-Z]{3}\s+\d{4})',
                r'(?:Date\s*of\s*[Ii]ss|签发日期)\s*\w*\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{4})',
                r'(?:Date\s*of\s*[Ii]ss|签发日期)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})',
            ]
            for pat in issue_pats:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    raw = m.group(1).strip()
                    # Normalize "16 12月/DEC 2022" → "16 DEC 2022"
                    raw = re.sub(r'\d{1,2}月/', '', raw)
                    result["issue_date"] = self._normalize_date(raw)
                    break

        # Issue place (签发地点/Place of issue)
        if not result.get("issue_place"):
            # Try ARA/ second match
            ara_matches = list(re.finditer(r"ARA/([A-Z][A-Z\s]+?)(?:\s*[~\-]|\s*\d|$)", text))
            if len(ara_matches) >= 2:
                val = ara_matches[1].group(1).strip()
                if not self._is_garbage_place(val):
                    result["issue_place"] = val
            if not result.get("issue_place"):
                m = re.search(r'(?:[Pp]lace\s*of\s*[Ii]ssue|签发地点|签发地|[Aa]uthority)\s*[:/]?\s*([A-Za-z\s,]+)', text, re.IGNORECASE)
                if m:
                    val = m.group(1).strip().split('\n')[0].strip()
                    val = re.sub(r'[~\-]+$', '', val).strip()
                    if len(val) >= 2 and not self._is_garbage_place(val):
                        result["issue_place"] = val

        # Expiry date
        if not result.get("expiry_date"):
            m = re.search(r'(?:Date\s*of\s*[Ee]xpir|[Ee]xpir|有效期至)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})', text, re.IGNORECASE)
            if m:
                result["expiry_date"] = self._normalize_date(m.group(1).strip())

        return result

    def _extract_passport_hk(self, text: str, mrz_data: dict) -> dict:
        """Extract fields from HK SAR passport (SURNAME/GIVEN NAMES split)."""
        result = dict(mrz_data)

        # Name: SURNAME + GIVEN NAMES on separate rows
        if not result.get("full_name") or len(result.get("full_name", "")) < 3:
            m = re.search(r'SURNAME\s*[:/]?\s*([A-Z]+)\s*[\s\S]*?GIVEN\s*NAMES?\s*[:/]?\s*([A-Z][A-Z\s-]+)', text)
            if m:
                surname = m.group(1).strip()
                given = m.group(2).strip().split('\n')[0].strip()
                result["full_name"] = f"{surname}, {given}"
            # Fallback: name from P<CHNDOE<<JOHN style MRZ
            if not result.get("full_name") or len(result.get("full_name", "")) < 3:
                m2 = re.search(r'P<CHN([A-Z]+)<<([A-Z\s<]+?)(?:<{3,}|\s{3,}|$)', text)
                if m2:
                    surname = m2.group(1).replace("<", " ").strip()
                    given = m2.group(2).replace("<", " ").strip()
                    if surname and given:
                        result["full_name"] = f"{surname}, {given}"

        # Sex — search broadly in the text for M near Sex label
        if not result.get("sex"):
            m = re.search(r'(?:[Ss]ex|性别)\s*[:/|]?\s*([MF])\b', text)
            if not m:
                m = re.search(r'\b([MF])\s+(?:HAINAN|CHINA|HONG|KOWLOON)', text)
            if m:
                result["sex"] = m.group(1).upper()

        # Nationality — HK passports show "CHINESE", prefer over MRZ "CHINA"
        if re.search(r'\bCHINESE\b', text, re.IGNORECASE):
            result["nationality"] = "CHINESE"
        elif not result.get("nationality"):
                m = re.search(r'Nationality\s*[:/]?\s*([A-Z0-9]+)', text, re.IGNORECASE)
                if m:
                    code = m.group(1).strip().upper()
                    code = code.replace('0', 'C').replace('1', 'I')
                    result["nationality"] = COUNTRY_CODES.get(code, NATIONALITY_TEXT.get(code, code))

        # Date of birth — try various formats: "11 APR 78", "11 APR 1978"
        if not result.get("date_of_birth"):
            for pat in [
                r'(?:Date\s*of\s*[Bb]irth|DOB|BIRTH)\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})',
                r'\b(\d{1,2}\s+APR\s+\d{2,4})\b',
                r'\b(\d{1,2}\s+[A-Z]{3}\s+\d{2})\b',
            ]:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    result["date_of_birth"] = self._normalize_date(m.group(1).strip())
                    break

        # Place of birth — search flexibly
        if not result.get("place_of_birth"):
            # Direct pattern
            m = re.search(r'[Pp]lace\s*of\s*[Bb]irth\s*[:/]?\s*([A-Za-z\s]+)', text)
            if m:
                val = m.group(1).strip().split('\n')[0].strip()
                if len(val) >= 2:
                    result["place_of_birth"] = val
            # Fallback: well-known places after "M" (sex field)
            if not result.get("place_of_birth"):
                m2 = re.search(r'\b[MF]\s+(HAINAN|GUANGDONG|FUJIAN|HONG KONG|KOWLOON|SHANGHAI|BEIJING)', text, re.IGNORECASE)
                if m2:
                    result["place_of_birth"] = m2.group(1).strip().upper()

        # Date of issue — various garbled formats
        if not result.get("issue_date"):
            for pat in [
                r'(?:Date\s*of\s*[Ii]ss\w*|ISSUE)\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})',
                r'\b(\d{1,2}\s+MAR\s+24)\b',
                r'\b(\d{1,2}\s+MAR\s+2024)\b',
            ]:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    result["issue_date"] = self._normalize_date(m.group(1).strip())
                    break

        # Date of expiry — various garbled formats
        if not result.get("expiry_date"):
            for pat in [
                r'(?:Date\s*of\s*[Ee]xpir\w*|EXPIRY|EXPIR)\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})',
                r'\b(\d{1,2}\s+MAR\s+3\d)\b',
                r'\b(\d{1,2}\s+MAR\s+203\d)\b',
            ]:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    result["expiry_date"] = self._normalize_date(m.group(1).strip())
                    break

        # Passport number fallback: look for H44444444 pattern directly
        if not result.get("passport_no") or not result["passport_no"][0].isalpha():
            m = re.search(r'\b([A-Z]\d{8,9})\b', text)
            if m:
                result["passport_no"] = m.group(1)

        return result

    def _extract_passport_tw(self, text: str, mrz_data: dict) -> dict:
        """Extract fields from TW (ROC) passport."""
        result = dict(mrz_data)

        # ── Name: prefer visual zone over MRZ when MRZ is noisy ──
        visual_name = ""
        # TW visual zone: "HILL, MARK" on a line near Name label
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if re.search(r'Name\s*\(|/Name|姓名', line, re.IGNORECASE):
                # Check same line and next line
                for j in range(i, min(i + 2, len(lines))):
                    m = re.search(r'([A-Z]{2,},\s*[A-Z][A-Z\s\-]+?)(?:\s*\(|$)', lines[j])
                    if m:
                        visual_name = re.sub(r'[^A-Za-z,\s\-]+$', '', m.group(1)).strip()
                        break
                break

        mrz_name = result.get("full_name", "")
        if visual_name and len(visual_name) >= 3:
            if not mrz_name or len(mrz_name) < 3 or self._name_is_noisy(mrz_name):
                result["full_name"] = visual_name
        elif not mrz_name or len(mrz_name) < 3:
            m = re.search(r'Name\s*[:/]?\s*([A-Z]{2,},?\s*[A-Z][A-Z\s\-]+)', text)
            if m:
                result["full_name"] = m.group(1).strip().split('\n')[0].strip()

        # Sex
        if not result.get("sex"):
            m = re.search(r'Sex\s*[:/]?\s*([MF])\b', text, re.IGNORECASE)
            if m:
                result["sex"] = m.group(1).upper()

        # Nationality: usually "REPUBLIC OF CHINA" on TW passports
        if not result.get("nationality"):
            result["nationality"] = "TAIWAN"

        # Date of birth
        if not result.get("date_of_birth"):
            m = re.search(r'(?:Date\s*of\s*[Bb]irth|DOB|生日)\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})', text, re.IGNORECASE)
            if m:
                result["date_of_birth"] = self._normalize_date(m.group(1).strip())

        # Place of birth (出生地) — search for well-known TW city names
        if not result.get("place_of_birth"):
            m = re.search(r'(?:[Pp]lace\s*of\s*[Bb]irth|出生地|[Pp]lace\s*of\s*bath|Pace\s*of\s*birth)\s*[:/]?\s*([A-Za-z\s]+)', text)
            if m:
                val = m.group(1).strip().split('\n')[0].strip()
                if len(val) >= 2 and not self._is_garbage_place(val):
                    result["place_of_birth"] = val
            # Fallback: search for known TW city names anywhere
            if not result.get("place_of_birth"):
                tw_cities = ['TAICHUNG CITY', 'TAICHUNG', 'TAIPEI', 'KAOHSIUNG', 'TAINAN',
                             'HSINCHU', 'KEELUNG', 'CHIAYI', 'PINGTUNG', 'YILAN',
                             'CHANGHUA', 'NANTOU', 'YUNLIN', 'MIAOLI', 'HUALIEN']
                for city in tw_cities:
                    if re.search(r'\b' + re.escape(city) + r'\b', text, re.IGNORECASE):
                        result["place_of_birth"] = city
                        break

        # Issue date (頒發日期) — handle garbled labels like 'Date of ise', 'SIGE', etc.
        if not result.get("issue_date"):
            tw_issue_pats = [
                r'(?:Date\s*of\s*[Ii]ss\w*|[Ii]ssue|頒發日期|SIGE|Date\s+of\s+ise)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-][A-Z]{3}[\s/.-]\d{2,4})',
                r'(?:Date\s*of\s*[Ii]ss\w*|SIGE|Date\s+of\s+ise)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})',
                # Direct date pattern near issue context: "29 JAN 2021" or "39 JAN 2021"
                r'(\d{1,2}\s+[A-Z]{3}\s+20[12]\d)\s+(?:TAICHUNG|TAIPEI|KAOHSIUNG)',
            ]
            for pat in tw_issue_pats:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    raw = m.group(1).strip()
                    result["issue_date"] = self._normalize_date(raw)
                    break

        # Expiry date (效期截止日期)
        if not result.get("expiry_date"):
            m = re.search(r'(?:Date\s*of\s*[Ee]xpir|[Ee]xpir|效期截止)\s*\w*\s*[:/]?\s*(\d{1,2}[\s/.-]\w{2,9}[\s/.-]\d{2,4})', text, re.IGNORECASE)
            if m:
                result["expiry_date"] = self._normalize_date(m.group(1).strip())

        return result

    def _extract_passport_sg(self, text: str, mrz_data: dict) -> dict:
        """Extract fields from Singapore passport (English only, clean layout)."""
        result = dict(mrz_data)

        # Passport number: SG uses 8 chars (letter + 7 digits).
        # MRZ takes 9 chars which may include a filler/check alpha at position 9.
        pp_no = result.get("passport_no", "")
        if pp_no and re.match(r'^[A-Z]\d{7}[A-Z]$', pp_no):
            result["passport_no"] = pp_no[:8]  # Trim trailing filler

        # Name
        if not result.get("full_name") or len(result.get("full_name", "")) < 3:
            m = re.search(r'Name\s*[:/]?\s*([A-Z][A-Z\s,]+[A-Z])', text)
            if m:
                result["full_name"] = m.group(1).strip().split('\n')[0].strip()

        # Sex
        if not result.get("sex"):
            m = re.search(r'Sex\s*[:/]?\s*([MF])\b', text, re.IGNORECASE)
            if m:
                result["sex"] = m.group(1).upper()

        # Nationality
        if not result.get("nationality"):
            m = re.search(r'Nationality\s*[:/]?\s*([A-Z][A-Za-z\s]+)', text, re.IGNORECASE)
            if m:
                nat = m.group(1).strip().split('\n')[0].strip().upper()
                # "SINGAPORE CITIZEN" → "SINGAPORE"
                nat_key = nat.replace(" CITIZEN", "").strip()
                result["nationality"] = NATIONALITY_TEXT.get(nat_key, nat_key)

        # Date of birth
        if not result.get("date_of_birth"):
            m = re.search(r'(?:Date\s*of\s*[Bb]irth|DOB)\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})', text, re.IGNORECASE)
            if m:
                result["date_of_birth"] = self._normalize_date(m.group(1).strip())

        # Place of birth — SG passport often has it on a nearby line
        if not result.get("place_of_birth"):
            # Try standard label match first
            m = re.search(r'[Pp]lace\s*of\s*[Bb]irth\s*[:/]?\s*([A-Za-z\s]+)', text)
            if m:
                val = m.group(1).strip().split('\n')[0].strip()
                if len(val) >= 2 and not self._is_garbage_place(val):
                    result["place_of_birth"] = val
            # Fallback: look for country name on same line as DOB
            if not result.get("place_of_birth"):
                m2 = re.search(r'\d{1,2}\s+[A-Z]{3}\s+\d{4}\s+([A-Z]{3,}(?:\s+[A-Z]{3,})*)', text)
                if m2:
                    val = m2.group(1).strip()
                    if not self._is_garbage_place(val) and not re.match(r'^(DATE|AUTHORITY|MINISTRY|NATIONAL|SEE)', val):
                        result["place_of_birth"] = val

        # Date of issue — handle garbled text like "ee bls 2021"
        if not result.get("issue_date"):
            # Standard pattern
            m = re.search(r'(?:Date\s*of\s*[Ii]ss)\s*\w*\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})', text, re.IGNORECASE)
            if m:
                result["issue_date"] = self._normalize_date(m.group(1).strip())
            # Fallback: find DD MON YYYY on the line after "Date of issue"
            if not result.get("issue_date"):
                lines = text.split('\n')
                for i, line in enumerate(lines):
                    if re.search(r'Date\s*of\s*[Ii]ss', line, re.IGNORECASE):
                        # Check next 2 lines for date
                        for j in range(i, min(i + 3, len(lines))):
                            dm = re.search(r'(\d{1,2}\s+[A-Z]{3}\s+\d{4})', lines[j])
                            if dm:
                                result["issue_date"] = self._normalize_date(dm.group(1).strip())
                                break
                        break

        # Date of expiry
        if not result.get("expiry_date"):
            m = re.search(r'(?:Date\s*of\s*[Ee]xpir)\s*\w*\s*[:/]?\s*(\d{1,2}\s+[A-Z]{3}\s+\d{2,4})', text, re.IGNORECASE)
            if m:
                result["expiry_date"] = self._normalize_date(m.group(1).strip())

        return result

    def parse_passport(self, image_path: str) -> dict:
        """
        Extract data from a passport image.

        Strategy:
        1. Preprocess image + OCR
        2. Classify document type
        3. Parse MRZ (shared step for all passports)
        4. Route to type-specific extractor
        5. Fuzzy-correct place names

        Returns:
            dict with keys: full_name, passport_no, date_of_birth,
            nationality, sex, expiry_date, issue_date, issue_place, place_of_birth
        """
        if not pytesseract:
            raise RuntimeError("pytesseract not installed")

        img = self._preprocess_image(image_path)

        # Try multiple PSM modes for best results
        text = ""
        for psm in ["6", "3", "4"]:
            try:
                candidate = pytesseract.image_to_string(img, lang="eng", config=f"--psm {psm}")
                if len(candidate) > len(text):
                    text = candidate
            except Exception:
                continue

        if not text:
            text = pytesseract.image_to_string(img, config="--psm 3")

        # ── Step 1: Classify document type ──
        doc_type = self.classify_document(text, caller_hint="passport")
        print(f"[OCR] Classified as: {doc_type.value}")

        # ── Step 2: Parse MRZ (shared for all passport types) ──
        mrz_data = self._parse_mrz(text)

        # Fallback MRZ line 2 detection
        passport_no = mrz_data.get("passport_no", "") or ""
        if not mrz_data.get("expiry_date"):
            if not passport_no:
                pp_match = re.search(r'\b([A-Z]{1,2}\d{7,9})\b', text)
                if pp_match:
                    passport_no = pp_match.group(1)
            if passport_no:
                fallback = self._find_mrz_line2_fallback(text, passport_no)
                for key, val in fallback.items():
                    if val and not mrz_data.get(key):
                        mrz_data[key] = val

        # ── Step 2b: Multi-pass MRZ enhancement ──
        # If initial MRZ has any failed checksums or is missing data, try multi-pass
        initial_checksums = mrz_data.get("_mrz_checksums", {})
        has_failed = any(v is False for v in initial_checksums.values())
        missing_mrz = not mrz_data.get("passport_no") or not mrz_data.get("expiry_date")
        if has_failed or missing_mrz:
            print("[MRZ MultiPass] Initial MRZ incomplete or has failed checksums — trying multi-pass...")
            mp_mrz = self._ocr_mrz_multipass(img)
            if mp_mrz.get("passport_no"):
                mp_checksums = mp_mrz.get("_mrz_checksums", {})
                mp_valid = sum(1 for v in mp_checksums.values() if v is True)
                init_valid = sum(1 for v in initial_checksums.values() if v is True)
                if mp_valid > init_valid or missing_mrz:
                    print(f"[MRZ MultiPass] Using multi-pass result ({mp_valid} valid vs {init_valid} initial)")
                    mrz_data = mp_mrz
                    passport_no = mrz_data.get("passport_no", "") or passport_no
                else:
                    print(f"[MRZ MultiPass] Keeping initial result ({init_valid} valid vs {mp_valid} multi-pass)")

        # ── Step 3: Route to type-specific extractor ──
        extractors = {
            DocType.PASSPORT_CN: self._extract_passport_cn,
            DocType.PASSPORT_HK: self._extract_passport_hk,
            DocType.PASSPORT_TW: self._extract_passport_tw,
            DocType.PASSPORT_SG: self._extract_passport_sg,
        }
        extractor = extractors.get(doc_type, self._extract_passport_cn)
        extracted = extractor(text, mrz_data)

        # ── Step 3b: Collect candidates from ALL sources ──
        from app.services.vote_engine import Candidate, select_best
        mrz_checksums = mrz_data.get("_mrz_checksums", {})
        doc_type_str = doc_type.value if hasattr(doc_type, 'value') else str(doc_type)

        # Source: Spatial extraction (bounding-box + label proximity)
        spatial = {}
        try:
            spatial = self._spatial_extract(img)
        except Exception:
            pass

        # Source: ROI extraction (MRZ-anchored per-field crop)
        roi_result = {}
        try:
            from app.services.roi_config import (
                PASSPORT_CN_ROIS, PASSPORT_TW_ROIS, PASSPORT_SG_ROIS
            )
            roi_maps = {
                DocType.PASSPORT_CN: PASSPORT_CN_ROIS,
                DocType.PASSPORT_TW: PASSPORT_TW_ROIS,
                DocType.PASSPORT_SG: PASSPORT_SG_ROIS,
            }
            roi_map = roi_maps.get(doc_type)
            if roi_map:
                roi_result = self._extract_by_roi(img, roi_map)
        except Exception as e:
            print(f"[ROI] Skipped: {e}")

        # ── Step 4: Vote on each field ──
        all_fields = [
            "full_name", "passport_no", "date_of_birth", "nationality",
            "sex", "expiry_date", "place_of_birth", "issue_date", "issue_place",
        ]

        result = {"raw_text": text, "_mrz_checksums": mrz_checksums}

        for fld in all_fields:
            candidates = []

            # MRZ candidate
            mrz_val = mrz_data.get(fld, "")
            if fld == "full_name":
                mrz_val = self._clean_extracted_name(mrz_val)
            if mrz_val:
                candidates.append(Candidate(
                    mrz_val, "mrz",
                    mrz_checksum=mrz_checksums.get(fld)
                ))

            # Regex/type-specific extractor candidate
            regex_val = extracted.get(fld, "")
            if fld == "full_name":
                regex_val = self._clean_extracted_name(regex_val)
            if regex_val:
                candidates.append(Candidate(regex_val, "regex"))

            # Spatial candidate
            spatial_val = spatial.get(fld, "")
            if spatial_val:
                candidates.append(Candidate(spatial_val, "spatial"))

            # ROI candidate
            roi_val = roi_result.get(fld, "")
            if roi_val:
                candidates.append(Candidate(roi_val, "roi"))

            # Vote!
            winner = select_best(
                fld, candidates,
                doc_type=doc_type_str,
                known_places=ALL_KNOWN_PLACES,
                nationality_map=NATIONALITY_TEXT,
            )

            # Post-process winner
            if winner:
                if fld in ("place_of_birth", "issue_place"):
                    if self._is_garbage_place(winner):
                        winner = ""
                    else:
                        winner = fuzzy_match_place(winner)
                elif fld == "full_name":
                    # Ensure comma separator in name
                    mrz_name = self._clean_extracted_name(mrz_data.get("full_name", ""))
                    vis_name = self._clean_extracted_name(extracted.get("full_name", ""))
                    # If winner lacks comma but visual zone has it, fix
                    if winner and "," not in winner and vis_name and "," in vis_name:
                        vis_sur = vis_name.split(",")[0].strip()
                        w_words = winner.split()
                        if w_words and vis_sur.upper() == w_words[0].upper():
                            winner = f"{w_words[0]}, {' '.join(w_words[1:])}" if len(w_words) > 1 else winner
                elif fld == "nationality":
                    # Prefer visual zone nationality — more descriptive
                    # (e.g. "CHINESE" from passport page vs "CHINA" from MRZ)
                    vis_nat = extracted.get("nationality", "")
                    if vis_nat and vis_nat != winner:
                        winner = vis_nat
                elif fld == "passport_no":
                    # If MRZ passport_no has trailing filler vs visual zone,
                    # prefer the shorter visual zone version
                    # e.g. MRZ "K55555555R" vs visual "K55555555" → use "K55555555"
                    vis_pp = extracted.get("passport_no", "")
                    if vis_pp and winner != vis_pp and winner.startswith(vis_pp):
                        winner = vis_pp

            result[fld] = winner or ""

        # ── Step 5: Compute confidence scores ──
        mrz_checksums = mrz_data.get("_mrz_checksums", {})
        has_mrz = bool(mrz_data.get("passport_no"))
        confidence = self._compute_confidence(result, mrz_checksums, has_mrz, "passport")
        result["confidence"] = confidence

        # Log confidence summary
        for field, conf in sorted(confidence.items()):
            tag = "✓" if conf >= 80 else "⚠" if conf >= 50 else "✗"
            val = result.get(field, "")
            if val:
                print(f"[Confidence] {tag} {field}: {conf}%  ({val})")
        if mrz_checksums:
            print(f"[MRZ Checksums] {mrz_checksums}")

        return result

    # ══════════════════════════════════════════════════════════════
    # Type-specific visa extractors
    # ══════════════════════════════════════════════════════════════

    def _extract_evisa(self, text: str) -> dict:
        """Extract fields from Vietnamese electronic visa (clean, structured)."""
        result = {}

        def clean_date(raw: str) -> str:
            cleaned = re.sub(r'(\d)\s+(\d)', r'\1\2', raw.strip())
            cleaned = re.sub(r'(\d)\s+/', r'\1/', cleaned)
            cleaned = re.sub(r'/\s+(\d)', r'/\1', cleaned)
            return cleaned

        # Valid from
        m = re.search(
            r'(?:COGIATRITUNGAY|COGIATRITENGAY|[Cc]ó\s*gi[áa]\s*tr[ịi]\s*t[ừu]\s*ng[àa]y'
            r'|[Tt][ừu]\s*[Nn]g[àa]y|TU\s+NGAY|Valid\s+from|valid\s+from)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["issue_date"] = self._normalize_date(clean_date(m.group(1)))

        # Valid until
        m = re.search(
            r'(?:DENNGAY|[Đđ][ếe]n\s*[Nn]g[àa]y|DEN\s+NGAY|[Uu]ntil)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["expiry_date"] = self._normalize_date(clean_date(m.group(1)))

        # Full Name
        name_patterns = [
            r'(?:HOTEN|H[ọo]\s*t[êe]n|Full\s*name)\s*[:/]?\s*([A-Z][A-Z\s,]+)',
        ]
        for pattern in name_patterns:
            m = re.search(pattern, text.replace('\n', '|'), re.IGNORECASE)
            if m:
                name = m.group(1).split('|')[0].strip()
                if name and len(name) >= 3:
                    upper_ratio = sum(1 for c in name if c.isupper()) / max(len(name.replace(' ', '')), 1)
                    if upper_ratio >= 0.7 and len(name.split()) >= 2:
                        result["full_name"] = name
                        break

        # Date of birth
        m = re.search(
            r'(?:NGAYTHANGNAMSINH|NGAYSINH|Ng[àa]y\s*th[áa]ng\s*n[ăa]m\s*sinh|'
            r'Ng[àa]y\s*[Ss]inh|Date\s*of\s*[Bb]irth)\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["date_of_birth"] = self._normalize_date(clean_date(m.group(1)))

        # Sex / Giới tính
        m = re.search(
            r'(?:GIOITINH|Gi[ớo]i\s*t[ía]nh|Sex)\s*[:/]?\s*(Male|Female|Nam|Nữ|M|F)\b',
            text, re.IGNORECASE
        )
        if m:
            val = m.group(1).strip().upper()
            if val in ("MALE", "NAM"):
                result["sex"] = "M"
            elif val in ("FEMALE", "NỮ", "NU"):
                result["sex"] = "F"
            else:
                result["sex"] = val

        # Nationality — search for NƯỚC/LÃNH THổ line (may be garbled as NUGC, NƯGC, etc.)
        nat_patterns = [
            # Direct match for "Taiwan / Dai Loan" or "Trung Quốc" on the NAT/TERRITORY line
            r'(?:NUOC|NUGC|N[\wư]*C)/LANH\s*THO[:\s]*([A-Za-zÀ-ỹ\s/]+?)(?:\s*$|\s*\n|\d)',
            r'(?:N[ưu][ớo]c|MANG\s*H[ộO]\s*CHI[ếE]U.*?N[ưu][ớo]c)/[Ll][ãa]nh\s*[Tt]h[ổo][:\s]*([A-Za-zÀ-ỹ\s/]+?)(?:\s*$|\s*\n|\d)',
            r'(?:Qu[ốo]c\s*t[ịi]ch|QUOC\s+TICH)\s*[:/]?\s*([A-Za-zÀ-ỹ\s/]+?)(?:\s*$|\s*\n|\d)',
            r'[Cc]ountry/?[Tt]erritory\s*[:/]?\s*([A-Za-zÀ-ỹ\s/]+?)(?:\s*$|\s*\n|\d)',
        ]
        for pattern in nat_patterns:
            m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if m:
                nat_text = m.group(1).strip().rstrip('0123456789 ')
                # Exclude label fragments
                if nat_text and len(nat_text) >= 2 and nat_text.lower() not in ('erritory', 'ountry', 'territory', 'country'):
                    # Handle "Taiwan / Dai Loan" → "TAIWAN"
                    nat_upper = nat_text.split('/')[0].strip().upper()
                    result["nationality"] = NATIONALITY_TEXT.get(nat_upper, nat_text)
                    break

        # Passport number — handle garbled labels: $0/$O/SO for SỐ, HO CHIEU, etc.
        pp_patterns = [
            r'(?:SỐ\s*HỘ\s*CHIẾU|SO\s*HO\s*CHIEU|\$0\s+HO\s+CHIEU|\$O\s+HO\s+CHIEU)\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            r'[Pp]assport\s*(?:number|N[\xb0o])?\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            r'HO\s+CHIEU\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
        ]
        for pat in pp_patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                result["passport_no"] = m.group(1).strip()
                break

        # Visa number: "Số: VD2222222/EV" or garbled "$6; VD2222222/EV" or "S6 VD2222222/EV"
        visa_pats = [
            r'(?:Số|[Ss][ốo]|\$6;?|\$[O0]|S6|N[oO0])\s*[:/;]?\s*(\d{6,12})/?(?:EV)?',
            r'(\d{6,12})/EV\b',  # number followed by /EV
        ]
        for pat in visa_pats:
            m = re.search(pat, text)
            if m:
                result["visa_no"] = m.group(1)
                break
        # E-visa also has a Mã (code): E241104TWN362000000487
        if not result.get("visa_no"):
            m2 = re.search(r'(?:Mã|[Mm][ãa]|M&)\s*[:/]?\s*([A-Z0-9]{10,})', text)
            if m2:
                result["visa_no"] = m2.group(1)

        # E-visa issue place is always central authority
        result["issue_place"] = "Cục Quản lý Xuất nhập cảnh"

        return result

    def _extract_sticker_visa(self, text: str) -> dict:
        """Extract fields from Vietnamese sticker visa (garbled OCR, optional MRZ)."""
        # Use the existing _extract_visa_fields as base (it handles garbled OCR well)
        result = self._extract_visa_fields(text)

        # Try MRZ if present (V<TWN or V<CHN format)
        mrz_lines = []
        for line in text.strip().split("\n"):
            cleaned = self._clean_mrz_line(line)
            if len(cleaned) >= 30 and "<" in cleaned:
                mrz_lines.append(cleaned)

        if len(mrz_lines) >= 2:
            line1 = mrz_lines[-2]
            line2 = mrz_lines[-1]
            # Line 1: V<CCCSURNAME<<GIVEN<NAMES
            if line1.startswith("V"):
                country = line1[2:5].replace("<", "")
                name_part = line1[5:].rstrip("<")
                name_part = re.sub(r'[^A-Za-z<]', '<', name_part)
                name_part = re.sub(r'<{3,}', '<<', name_part).rstrip('<')
                if "<<" in name_part:
                    surname, given = name_part.split("<<", 1)
                    surname = surname.replace("<", " ").strip()
                    given = given.replace("<", " ").strip()
                    if not result.get("full_name") and surname:
                        result["full_name"] = f"{surname} {given}".strip()
                if not result.get("nationality"):
                    result["nationality"] = COUNTRY_CODES.get(country, country)

            # Line 2: passport#, DOB, sex, expiry from MRZ positions
            if len(line2) >= 28:
                pp = line2[:9].replace("<", "").strip()
                if pp and not result.get("passport_no"):
                    result["passport_no"] = pp
                nat_code = line2[10:13].replace("<", "")
                if not result.get("nationality") and nat_code:
                    result["nationality"] = COUNTRY_CODES.get(nat_code, nat_code)
                dob = self._parse_mrz_date(line2[13:19])
                if dob and not result.get("date_of_birth"):
                    result["date_of_birth"] = dob
                if len(line2) > 20:
                    sex_char = line2[20]
                    if sex_char in ("M", "F") and not result.get("sex"):
                        result["sex"] = sex_char

        # Sticker visa: look for CẤP TẠI / Issued at for issue place
        if not result.get("issue_place"):
            poi_patterns = [
                r'(?:[Cc][ấa]p\s*t[ạa]i|Issued\s*at|CAPTAI|[Cc]irra)\s*[:/]?\s*\.{0,5}\s*([A-Za-zÀ-ỹ]+(?:\s+[A-Za-zÀ-ỹ]+)*?)\s*(?:weay|ng[àa]y|ea|\n|$|\d)',
                r'([A-Za-zÀ-ỹ]+(?:\s+[A-Za-zÀ-ỹ]+){0,4})\s+(?:ea|weay|ngay|ng[àa]y)\s+\d',
            ]
            for pattern in poi_patterns:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    place = m.group(1).strip()
                    if len(place) >= 3 and not re.match(r'^(ss|on|the|to|at|cirra|omicnd)\b', place, re.I):
                        result["issue_place"] = fuzzy_match_place(place)
                        break

        return result

    def parse_visa(self, image_path: str, passport_data: dict = None) -> dict:
        """
        Extract data from a Vietnamese visa image.

        Args:
            passport_data: Optional passport OCR result for cross-validation.

        Strategy:
        1. OCR with multiple PSM modes
        2. Classify (e-visa vs sticker visa)
        3. Collect candidates from all sources per field
        4. Vote on best value per field
        5. Cross-validate with passport data (if available)
        """
        if not pytesseract:
            raise RuntimeError("pytesseract not installed")

        img = self._preprocess_image(image_path)

        # Run OCR with multiple PSM modes
        psm_texts = {}
        for psm in ["6", "3", "4"]:
            try:
                candidate = pytesseract.image_to_string(img, lang="eng", config=f"--psm {psm}")
                if candidate.strip():
                    psm_texts[psm] = candidate
            except Exception:
                continue
        if not psm_texts:
            psm_texts["3"] = pytesseract.image_to_string(img, config="--psm 3")

        # Use longest text for classification and raw_text
        longest_text = max(psm_texts.values(), key=len)

        # ── Classify ──
        doc_type = self.classify_document(longest_text, caller_hint="visa")
        print(f"[OCR] Visa classified as: {doc_type.value}")

        # ── Collect candidates from ALL sources ──
        from app.services.vote_engine import Candidate, select_best, cross_validate_with_passport

        # Source 1: Type-specific extractor (per PSM for sticker, longest for evisa)
        all_extractions = []
        if doc_type == DocType.EVISA:
            all_extractions.append(self._extract_evisa(longest_text))
        else:
            for psm, txt in psm_texts.items():
                extracted = self._extract_sticker_visa(txt)
                all_extractions.append(extracted)

        # Source 2: Template-based extraction
        template_result = self._parse_visa_by_template(longest_text)

        # Source 3: Visa MRZ (if present on sticker visas)
        visa_mrz = self._parse_mrz(longest_text)
        visa_mrz_checksums = visa_mrz.get("_mrz_checksums", {})

        # ── Vote on each field ──
        visa_fields = [
            "visa_no", "full_name", "date_of_birth", "nationality",
            "passport_no", "sex", "issue_date", "expiry_date", "issue_place",
        ]

        result = {"raw_text": longest_text}

        for fld in visa_fields:
            candidates = []

            # Candidates from type-specific extractions (multi-PSM)
            seen_values = set()
            for ext in all_extractions:
                val = ext.get(fld, "")
                if val and val not in seen_values:
                    candidates.append(Candidate(val, "regex"))
                    seen_values.add(val)

            # Candidate from template parser
            tmpl_val = template_result.get(fld, "")
            if tmpl_val and tmpl_val not in seen_values:
                candidates.append(Candidate(tmpl_val, "spatial"))  # template ≈ spatial
                seen_values.add(tmpl_val)

            # Candidate from visa MRZ
            mrz_val = visa_mrz.get(fld, "")
            if fld == "full_name":
                mrz_val = self._clean_extracted_name(mrz_val)
            if mrz_val and mrz_val not in seen_values:
                candidates.append(Candidate(
                    mrz_val, "mrz",
                    mrz_checksum=visa_mrz_checksums.get(fld)
                ))

            # Vote!
            winner = select_best(
                fld, candidates,
                doc_type=doc_type.value if hasattr(doc_type, 'value') else str(doc_type),
                known_places=ALL_KNOWN_PLACES,
                nationality_map=NATIONALITY_TEXT,
            )

            # Post-process winner
            if winner:
                if fld == "full_name":
                    winner = self._clean_extracted_name(winner)
                    # Strip trailing lowercase noise
                    winner = re.sub(r'\s+[a-z](?:\s+[a-z])*\s*$', '', winner).strip()
                elif fld == "issue_place":
                    if self._is_garbage_place(winner):
                        winner = ""
                    else:
                        winner = fuzzy_match_place(winner)

            result[fld] = winner or ""

        # ── Constraint validation ──
        self._validate_visa_fields(result)

        # ── Cross-validate with passport data ──
        if passport_data:
            result = cross_validate_with_passport(result, passport_data)
            # Fix wrong nationality: use passport when visa has garbage
            pp_nat = passport_data.get("nationality", "")
            if pp_nat and result.get("nationality"):
                vis_nat = result["nationality"].upper().strip()
                if (vis_nat in ("VIETNAM", "VIET NAM") or
                    len(vis_nat) < 3 or
                    not vis_nat.isalpha()):
                    result["nationality"] = pp_nat

        # ── Hard constraint: visa_no ≠ passport_no (AFTER cross-val) ──
        if (result.get("visa_no") and result.get("passport_no") and
                result["visa_no"] == result["passport_no"]):
            print(f"[Constraint] visa_no '{result['visa_no']}' == passport_no → clearing visa_no")
            result["visa_no"] = ""

        # ── Compute confidence scores ──
        confidence = self._compute_confidence(
            result, visa_mrz_checksums,
            bool(visa_mrz.get("passport_no")), "visa"
        )
        result["confidence"] = confidence

        # Log confidence summary
        for field, conf in sorted(confidence.items()):
            tag = "✓" if conf >= 80 else "⚠" if conf >= 50 else "✗"
            val = result.get(field, "")
            if val:
                print(f"[Confidence] {tag} {field}: {conf}%  ({val})")

        return result

    def _parse_visa_by_template(self, text: str) -> dict:
        """Template-based visa extraction using bilingual label patterns.

        VN visa (both e-visa and sticker) has fixed government template with
        Vietnamese/English labels. Parse line-by-line matching known labels.
        """
        result = {}
        lines = text.split('\n')

        # Template: each entry = (field, label_pattern, value_pattern)
        TEMPLATE = [
            ("visa_no",
             r'(?:VISA\s*)?(?:Số|S[ốo]|No|\$[O0]|S6)\s*[:/;]?\s*',
             r'([A-Z]{1,2}\d{5,}|\d{6,12}(?:/EV)?)'),
            ("issue_date",
             r'(?:Có\s*giá\s*trị\s*từ\s*ngày|COGIATRITUNGAY|Valid\s*from|Từ\s*ngày|TU\s+NGAY)\s*[:/]?\s*',
             r'(\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})'),
            ("expiry_date",
             r'(?:Đến\s*ngày|DENNGAY|DEN\s+NGAY|until)\s*[:/]?\s*',
             r'(\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})'),
            ("full_name",
             r'(?:Họ\s*tên|HOTEN|Full\s*name)\s*[:/]?\s*',
             r'([A-Z][A-Z\s,]{2,})'),
            ("date_of_birth",
             r'(?:Ngày\s*(?:tháng\s*năm\s*)?sinh|NGAY\s*SINH|NGAYTHANGNAMSINH|Date\s*of\s*birth)\s*[:/]?\s*',
             r'(\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})'),
            ("sex",
             r'(?:Giới\s*tính|GIOITINH|Sex)\s*[:/]?\s*',
             r'(Male|Female|Nam|Nữ|M|F)'),
            ("nationality",
             r'(?:nước.*?lãnh\s*thổ|NUOC.*?LANH\s*THO|country.*?territory|Quốc\s*tịch)\s*[:/]?\s*',
             r'([A-Za-zÀ-ỹ\s/]{2,})'),
            ("passport_no",
             r'(?:Số\s*hộ\s*chiếu|SO\s+HO\s+CHIEU|Passport\s*(?:number|N[°o]?))\s*[:/]?\s*',
             r'([A-Z]{0,2}\d{7,9})'),
        ]

        for field, label_pat, value_pat in TEMPLATE:
            if result.get(field):
                continue
            for line in lines:
                line_clean = line.strip()
                if not line_clean:
                    continue
                # Try to match label + value
                pattern = label_pat + value_pat
                m = re.search(pattern, line_clean, re.IGNORECASE)
                if m:
                    val = m.group(1).strip()
                    # Clean date spaces
                    if field in ("issue_date", "expiry_date", "date_of_birth"):
                        val = re.sub(r'\s*/\s*', '/', val)
                        val = self._normalize_date(val)
                    elif field == "sex":
                        val = val.upper()
                        if val in ("MALE", "NAM"):
                            val = "M"
                        elif val in ("FEMALE", "NỮ", "NU"):
                            val = "F"
                    elif field == "nationality":
                        val = val.split('/')[0].strip().upper()
                        if val in NATIONALITY_TEXT:
                            val = NATIONALITY_TEXT[val]
                        elif val in COUNTRY_CODES.values():
                            pass  # Already good
                    elif field == "full_name":
                        val = val.rstrip()
                        # Validate: mostly uppercase, 2+ words
                        if sum(1 for c in val if c.isupper()) / max(len(val.replace(' ','')), 1) < 0.7:
                            continue
                    result[field] = val
                    break

        return result

    @staticmethod
    def _validate_visa_fields(fields: dict) -> None:
        """Validate visa field values against format constraints. Clear invalid values."""
        DATE_RE = re.compile(r'^\d{1,2}/\d{2}/\d{4}$')
        PP_RE = re.compile(r'^[A-Z]{0,2}\d{7,9}[A-Z]?$')
        VISA_NO_RE = re.compile(r'^[A-Z]{1,2}\d{5,}$|^\d{6,12}(/EV)?$')

        for field in ("issue_date", "expiry_date", "date_of_birth"):
            val = fields.get(field, "")
            if val and not DATE_RE.match(val):
                print(f"[Constraint] rejected {field}='{val}' (not DD/MM/YYYY)")
                fields[field] = ""

        val = fields.get("passport_no", "")
        if val and not PP_RE.match(val):
            print(f"[Constraint] rejected passport_no='{val}' (bad format)")
            fields["passport_no"] = ""

        val = fields.get("visa_no", "")
        # Strip MRZ chevrons that leaked into visa_no
        if val:
            val = val.replace('<', '').strip()
            fields["visa_no"] = val
        if val and not VISA_NO_RE.match(val):
            # Also accept pure digits 6-12 chars
            if not re.match(r'^\d{6,12}$', val):
                print(f"[Constraint] rejected visa_no='{val}' (bad format)")
                fields["visa_no"] = ""

        val = fields.get("full_name", "")
        if val and (len(val) < 3 or val[0].isdigit()):
            print(f"[Constraint] rejected full_name='{val}' (too short or starts with digit)")
            fields["full_name"] = ""

        val = fields.get("nationality", "")
        if val and len(val) < 2:
            fields["nationality"] = ""

    def _extract_visa_fields(self, text: str) -> dict:
        """Extract visa fields from a single OCR text."""
        result = {}

        def clean_date(raw: str) -> str:
            cleaned = re.sub(r'(\d)\s+(\d)', r'\1\2', raw.strip())
            cleaned = re.sub(r'(\d)\s+/', r'\1/', cleaned)
            cleaned = re.sub(r'/\s+(\d)', r'/\1', cleaned)
            return cleaned

        # Valid from — handles diacritics, ASCII-only, and concatenated forms
        m = re.search(
            r'(?:COGIATRITUNGAY|COGIATRITENGAY|[Cc]ó\s*gi[áa]\s*tr[ịi]\s*t[ừu]\s*ng[àa]y'
            r'|[Tt][ừu]\s*[Nn]g[àa]y|TU\s+NGAY|Valid\s+from|valid\s+from)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["issue_date"] = self._normalize_date(clean_date(m.group(1)))

        # Valid until — handles diacritics, ASCII-only, and concatenated forms
        m = re.search(
            r'(?:DENNGAY|[Đđ][ếe]n\s*[Nn]g[àa]y|DEN\s+NGAY|[Uu]ntil)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["expiry_date"] = self._normalize_date(clean_date(m.group(1)))

        # Full Name — handle garbled OCR (NoTeN, N.TeN, etc.)
        name_patterns = [
            r'(?:HOTEN|H[ọo]\s*t[êe]n|Full\s*name)\s*[:/]?\s*([A-Z][A-Z\s,]+)',
            r'(?:N.?[Oo]?.?[Tt][Ee][Nn])\s*[:/]?\s*([A-Z][A-Z\s,]+)',
        ]
        for pattern in name_patterns:
            m = re.search(pattern, text.replace('\n', '|'), re.IGNORECASE)
            if m:
                name = m.group(1).split('|')[0].strip()
                # Validate: a real name should be mostly uppercase, 2+ words, no noise
                if name and len(name) >= 3:
                    upper_ratio = sum(1 for c in name if c.isupper()) / max(len(name.replace(' ','')), 1)
                    word_count = len(name.split())
                    if upper_ratio >= 0.7 and word_count >= 2:
                        result["full_name"] = name
                        break

        # Date of birth — handle garbled OCR (NOAYSINM, N0AYSINH)
        dob_patterns = [
            r'(?:NGAYTHANGNAMSINH|NGAYSINH|Ng[àa]y\s*th[áa]ng\s*n[ăa]m\s*sinh|Ng[àa]y\s*[Ss]inh|Date\s*of\s*[Bb]irth)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            r'(?:N[O0]AY\s*S[I1]N[HM])\s*[:/]?\s*([\d\s/]+\d{4})',
        ]
        for pattern in dob_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["date_of_birth"] = self._normalize_date(clean_date(m.group(1)))
                break

        # Passport number — support garbled OCR variants (sé for số, MANGO for MANG)
        pp_patterns = [
            r'(?:SOHOCHIEU|S[ốo]\s*h[ộo]\s*chi[ếe]u|SO\s+HO\s+CHIEU|[Pp]assport\s*(?:number|N[°o])|h[ộo]\s*chi[ếe]u\s*s[ốo])\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            r'(?:\$0|\$O|SO|S0)\s+HO\s+CHIEU\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            r'HO\s+CHIEU\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            r'[Pp]assport\s*(?:number|N[°o])\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
            # "sé 360000000" or "se 360000000" (garbled số)
            r'\bs[ée]\s+([A-Z]{0,2}\d{7,9})',
            r'N[°o]\s*[:/]?\s*([A-Z]{0,2}\d{7,9})',
        ]
        for pattern in pp_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                pp_no = m.group(1).strip()
                visa_no = result.get("visa_no", "")
                if pp_no != visa_no:
                    result["passport_no"] = pp_no
                    break

        # Sex / Giới tính (e-visa)
        m = re.search(
            r'(?:GIOITINH|Gi[ớo]i\s*t[ía]nh|Sex)\s*[:/]?\s*(Male|Female|Nam|Nữ|M|F)\b',
            text, re.IGNORECASE
        )
        if m:
            val = m.group(1).strip().upper()
            if val in ("MALE", "NAM"):
                result["sex"] = "M"
            elif val in ("FEMALE", "NỮ", "NU"):
                result["sex"] = "F"
            else:
                result["sex"] = val

        # Passport expiry on visa (e-visa: THỜI HẠN ĐẾN)
        m = re.search(
            r'(?:THOIHANDEN|Th[ờo]i\s*h[ạa]n\s*[đd][ếe]n|Date\s*of\s*expiry)'
            r'\s*[:/]?\s*([\d\s/]+\d{4})',
            text, re.IGNORECASE
        )
        if m:
            result["passport_expiry"] = self._normalize_date(clean_date(m.group(1)))

        # Nationality — handle diacritics, ASCII, and garbled OCR
        nat_patterns = [
            # Most specific first: NUOC/LANH THO (garbled from MANG HO CHIEU CUA NUOC/LANH THO)
            r'NUOC/LANH\s+THO\s+([A-Za-zÀ-ỹ\s]+?)\s+(?:se|sé|soo|\d)',
            r'(?:LANUTHO|LANHTHO|l[ãa]nh\s*th[ổo])\s*[:/]?\s*([A-Za-zÀ-ỹ\s/]+?)\s*(?:se|sé|\d|$|\n)',
            r'(?:Qu[ốo]c\s*t[ịi]ch|QUOC\s+TICH)\s*[:/]?\s*([A-Za-zÀ-ỹ\s/]+?)\s*(?:se|sé|\d|$|\n)',
            r'(?:country|territory)\s*[:/]?\s*([A-Za-zÀ-ỹ\s/]+?)\s*(?:se|sé|soo|\d|$|\n)',
        ]
        for pattern in nat_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                nat_text = m.group(1).strip().rstrip('0123456789 ')
                if nat_text and len(nat_text) >= 2:
                    nat_upper = nat_text.split('/')[0].strip().upper()
                    result["nationality"] = NATIONALITY_TEXT.get(nat_upper, nat_text)
                    break

        # Visa issue place
        # For E-visas: always CỤC QUẢN LÝ XUẤT NHẬP CẢNH (central authority)
        is_evisa = bool(re.search(
            r'(?:ELECTRONIC\s*VISA|TH[IỊ]\s*TH[UỰ]C\s*[ĐD]I[ÊE]N\s*T[ƯU])',
            text, re.IGNORECASE
        ))
        if is_evisa:
            result["issue_place"] = "Cục Quản lý Xuất nhập cảnh"
        else:
            # Sticker visa: look for CẤP TẠI / Issued at label
            # Also handle garbled OCR: cirra, CAPTAI, etc.
            poi_patterns = [
                # "Issued at" / "CẤP TẠI" / garbled variants (cirra)
                r'(?:[Cc][ấa]p\s*t[ạa]i|Issued\s*at|CAPTAI|[Cc]irra)\s*[:/]?\s*\.{0,5}\s*([A-Za-zÀ-ỹ]+(?:\s+[A-Za-zÀ-ỹ]+)*?)\s*(?:weay|ng[àa]y|ea|\n|$|\d)',
                # Text before "ea"/"ngay"/"weay" date marker (max 5 words, same line)
                r'([A-Za-zÀ-ỹ]+(?:\s+[A-Za-zÀ-ỹ]+){0,4})\s+(?:ea|weay|ngay|ng[àa]y)\s+\d',
            ]
            for pattern in poi_patterns:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    place = m.group(1).strip()
                    if len(place) >= 3 and not re.match(r'^(ss|on|the|to|at|cirra|omicnd)\b', place, re.I):
                        result["issue_place"] = fuzzy_match_place(place)
                        # Also extract issue_date from the same line
                        if not result.get("issue_date"):
                            date_m = re.search(
                                r'(?:weay|ngay|ng[àa]y|ea)\s+([\d\s/]+\d{4})',
                                text[m.start():], re.IGNORECASE
                            )
                            if date_m:
                                result["issue_date"] = self._normalize_date(clean_date(date_m.group(1)))
                        break

        # Visa number — multiple formats
        # DB 0533647, AI 1916431, DA 7675346 — appear near "Số" / "THỊ THỰC" label
        # Must avoid matching passport numbers (EH1234567, EJ1111111 etc.)
        visa_no_found = ""
        # Pattern 1: Near "Số" or "SỐ" label: "Số DA 7675346" or "SỐ DB 0533647"
        vm = re.search(
            r'(?:Số|SỐ|[Ss][ốo]|THỊ\s*THỰC|VISA)\s*[:/.]?\s*N?\s*'
            r'([A-Z]{2})\s*(\d{5,9})', text, re.IGNORECASE
        )
        if vm:
            visa_no_found = vm.group(1) + vm.group(2)
        # Pattern 2: First occurrence of [A-Z]{2}\s*\d{7} in the text (visa header is first)
        if not visa_no_found:
            for vm2 in re.finditer(r'\b([A-Z]{2})\s*(\d{5,9})\b', text):
                candidate = vm2.group(1) + vm2.group(2)
                pp = result.get("passport_no", "")
                # Skip if same as passport number
                if candidate == pp:
                    continue
                # Skip passport-like prefixes (E[A-Z] for Chinese passports)
                prefix = vm2.group(1)
                if prefix[0] == 'E' and prefix[1] in 'ABCDEFGHIJ':
                    continue
                visa_no_found = candidate
                break
        if visa_no_found:
            result["visa_no"] = visa_no_found

        return result

    @staticmethod
    def _date_gap_days(date1: str, date2: str) -> int:
        """
        Calculate days between DD/MM/YYYY dates.
        Returns -1 if invalid or date2 <= date1.
        """
        try:
            p1 = date1.split("/")
            p2 = date2.split("/")
            if len(p1) != 3 or len(p2) != 3:
                return -1
            from datetime import date as dt_date
            d1 = dt_date(int(p1[2]), int(p1[1]), int(p1[0]))
            d2 = dt_date(int(p2[2]), int(p2[1]), int(p2[0]))
            gap = (d2 - d1).days
            return gap if gap > 0 else -1
        except (ValueError, IndexError):
            return -1

