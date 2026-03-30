"""
Multi-Source Voting Engine — select the best OCR value from multiple sources.

Replaces the ad-hoc priority chain with a scoring system that:
1. Collects candidates from all sources (MRZ, regex, spatial, ROI)
2. Pre-screens candidates (reject obvious garbage)
3. Scores each candidate (base weight × validation multiplier − penalties)
4. Cross-validates (consensus bonus, dict match bonus)
5. Abstains if all candidates score below threshold

Usage:
    candidates = [
        Candidate("SUN, TIANDONG", "mrz",     mrz_checksum=True),
        Candidate("SUN TIANDONG",  "regex"),
        Candidate("SUN, TIAN DONG","roi"),
    ]
    result = select_best("full_name", candidates, doc_type="passport_cn")
    # → "SUN, TIANDONG" (MRZ wins with checksum + consensus)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════
# Source reliability base weights
# ═══════════════════════════════════════════════════════════════
SOURCE_WEIGHTS = {
    "mrz":     1.0,   # Machine-readable, checksummed
    "roi":     0.7,   # MRZ-anchored crop, per-field OCR
    "regex":   0.6,   # Pattern matching on full-page OCR
    "spatial": 0.5,   # Label-proximity extraction
}

# Minimum score required to accept a candidate.
# If ALL candidates score below this → return "" (abstain).
ABSTAIN_THRESHOLD = 0.25

# Consensus bonus when 2+ sources produce the same normalized value
CONSENSUS_BONUS = 0.3

# Dict match bonus when value matches a known dictionary entry
DICT_MATCH_BONUS = 0.4

# Penalty weights
PENALTY_GARBAGE_CHARS = 0.3    # too many non-alphanumeric chars
PENALTY_LENGTH_ANOMALY = 0.2   # abnormally short or long
PENALTY_NON_ASCII = 0.15       # contains non-ASCII in ASCII-expected field
PENALTY_CHARSET_MISMATCH = 0.2 # digits in alpha field, etc.


# ═══════════════════════════════════════════════════════════════
# Passport number format regex per document type
# ═══════════════════════════════════════════════════════════════
PASSPORT_NO_FORMATS = {
    "passport_cn": r'^[EGDSPeKk]\w?\d{7,8}$',
    "passport_tw": r'^(\d{9}|[A-Z]\d{8})$',      # Old: 9 digits, New: letter+8
    "passport_sg": r'^[KSEM]\d{7}[A-Z]$',
    "passport_hk": r'^[A-Z]\d{7,8}\d?$',          # H44444444
}


@dataclass
class Candidate:
    """A single extraction result from one source."""
    value: str
    source: str           # "mrz", "regex", "spatial", "roi"
    mrz_checksum: Optional[bool] = None  # True/False/None for MRZ fields
    raw_score: float = 0.0  # computed by engine

    def __post_init__(self):
        self.value = (self.value or "").strip()


# ═══════════════════════════════════════════════════════════════
# Name normalization for consensus comparison
# ═══════════════════════════════════════════════════════════════

def _normalize_name(name: str) -> str:
    """Normalize name for cross-source comparison.

    >>> _normalize_name("SUN, TIANDONG")
    'SUNTIANDONG'
    >>> _normalize_name("SUN TIAN DONG")
    'SUNTIANDONG'
    """
    return re.sub(r'[,\s\-]+', '', name).upper()


def _normalize_date(date_str: str) -> str:
    """Normalize date for comparison (strip separators, keep digits+month)."""
    return re.sub(r'[\s/\-]', '', date_str).upper()


def _normalize_for_compare(value: str, field: str) -> str:
    """Normalize value for consensus comparison based on field type."""
    if field == "full_name":
        return _normalize_name(value)
    elif field in ("date_of_birth", "issue_date", "expiry_date"):
        return _normalize_date(value)
    elif field == "sex":
        v = value.upper().strip()
        if "M" in v and "F" not in v:
            return "M"
        elif "F" in v:
            return "F"
        return v
    else:
        return re.sub(r'\s+', '', value).upper()


# ═══════════════════════════════════════════════════════════════
# Pre-screening: reject obviously invalid candidates
# ═══════════════════════════════════════════════════════════════

def _prescreen(candidate: Candidate, field: str) -> bool:
    """Return True if candidate passes screening, False if disqualified."""
    val = candidate.value
    if not val:
        return False

    # ── Full name checks ──
    if field == "full_name":
        digit_ratio = sum(1 for c in val if c.isdigit()) / max(len(val), 1)
        if digit_ratio > 0.3:
            return False
        if len(val) < 3:
            return False

    # ── Date checks ──
    if field in ("date_of_birth", "issue_date", "expiry_date"):
        if not re.search(r'\d', val):
            return False

    # ── Sex checks ──
    if field == "sex":
        if val.upper().strip() not in ("M", "F", "MALE", "FEMALE"):
            return False

    # ── Place checks ──
    if field in ("place_of_birth", "issue_place"):
        if len(val) < 2:
            return False
        # Mostly non-alpha → garbage
        alpha_ratio = sum(1 for c in val if c.isalpha()) / max(len(val), 1)
        if alpha_ratio < 0.6:
            return False
        # Contains digits → not a real place
        if re.search(r'\d', val):
            return False

    return True


# ═══════════════════════════════════════════════════════════════
# Penalty calculation
# ═══════════════════════════════════════════════════════════════

def _compute_penalty(value: str, field: str) -> float:
    """Compute penalty score (0.0 = no penalty, higher = worse)."""
    penalty = 0.0
    if not value:
        return 1.0

    # ── Garbage chars ──
    # Ratio of non-alphanumeric, non-space, non-comma, non-slash chars
    valid_chars = sum(1 for c in value if c.isalnum() or c in ' ,/-.')
    garbage_ratio = 1.0 - (valid_chars / max(len(value), 1))
    if garbage_ratio > 0.3:
        penalty += PENALTY_GARBAGE_CHARS

    # ── Non-ASCII in ASCII-expected field ──
    if field in ("full_name", "passport_no", "sex"):
        non_ascii = sum(1 for c in value if ord(c) > 127)
        if non_ascii > 0:
            penalty += PENALTY_NON_ASCII

    # ── Length anomaly ──
    expected_lengths = {
        "full_name": (3, 60),
        "passport_no": (7, 12),
        "date_of_birth": (8, 15),
        "nationality": (3, 25),
        "sex": (1, 6),
        "expiry_date": (8, 15),
        "issue_date": (8, 15),
        "place_of_birth": (2, 40),
        "issue_place": (2, 40),
        "visa_no": (5, 15),
    }
    min_len, max_len = expected_lengths.get(field, (1, 100))
    if len(value) < min_len or len(value) > max_len:
        penalty += PENALTY_LENGTH_ANOMALY

    # ── Charset mismatch ──
    if field in ("full_name", "place_of_birth", "issue_place", "nationality"):
        digit_ratio = sum(1 for c in value if c.isdigit()) / max(len(value), 1)
        if digit_ratio > 0.2:
            penalty += PENALTY_CHARSET_MISMATCH

    if field in ("date_of_birth", "issue_date", "expiry_date"):
        # Dates should have digits
        digit_count = sum(1 for c in value if c.isdigit())
        if digit_count < 2:
            penalty += PENALTY_CHARSET_MISMATCH

    if field == "passport_no":
        # Passport numbers should have at least some digits
        digit_count = sum(1 for c in value if c.isdigit())
        if digit_count < 3:
            penalty += PENALTY_CHARSET_MISMATCH

    return min(penalty, 1.0)  # cap at 1.0


# ═══════════════════════════════════════════════════════════════
# Validation multiplier (dict match, format match, checksum)
# ═══════════════════════════════════════════════════════════════

def _validation_multiplier(
    value: str,
    field: str,
    doc_type: str,
    known_places: list[str] | None = None,
    nationality_map: dict | None = None,
) -> float:
    """Return a multiplier ≥ 1.0 for validated values, 1.0 for unvalidated."""
    multiplier = 1.0

    # ── Dict match for places ──
    if field in ("place_of_birth", "issue_place") and known_places:
        val_upper = value.upper().strip()
        for place in known_places:
            if place.upper() == val_upper:
                multiplier += DICT_MATCH_BONUS
                break
        else:
            # Fuzzy match: check if value is close to any known place
            from app.services.ocr_service import _char_similarity
            best = max((_char_similarity(val_upper, p) for p in known_places), default=0)
            if best >= 0.7:
                multiplier += DICT_MATCH_BONUS * 0.7  # partial bonus
            elif best >= 0.55:
                multiplier += DICT_MATCH_BONUS * 0.3

    # ── Dict match for nationality ──
    if field == "nationality" and nationality_map:
        if value.upper().strip() in nationality_map:
            multiplier += DICT_MATCH_BONUS

    # ── Format match for passport_no ──
    if field == "passport_no":
        fmt = PASSPORT_NO_FORMATS.get(doc_type, "")
        if fmt and re.match(fmt, value, re.IGNORECASE):
            multiplier += 0.3

    return multiplier


# ═══════════════════════════════════════════════════════════════
# Core voting function
# ═══════════════════════════════════════════════════════════════

def select_best(
    field: str,
    candidates: list[Candidate],
    doc_type: str = "",
    known_places: list[str] | None = None,
    nationality_map: dict | None = None,
) -> str:
    """Select the best value from multiple extraction candidates.

    Scoring formula:
        score = (source_weight × validation_multiplier) − penalty + consensus_bonus

    Special rules:
        - MRZ with valid checksum → auto-win for checksummed fields
        - Abstain (return "") if all candidates score < ABSTAIN_THRESHOLD

    Args:
        field: Field name (e.g. "full_name", "passport_no")
        candidates: List of Candidate objects from different sources
        doc_type: Document type string (e.g. "passport_cn")
        known_places: Optional list of known place names for dict matching
        nationality_map: Optional dict of nationality text → country

    Returns:
        Best value string, or "" if abstain
    """
    if not candidates:
        return ""

    # ── Step 1: Pre-screen ──
    valid = [c for c in candidates if _prescreen(c, field)]
    if not valid:
        return ""

    # ── Step 2: MRZ checksum auto-win ──
    # For checksummed fields, MRZ with valid checksum is ground truth
    checksummed_fields = {"passport_no", "date_of_birth", "expiry_date"}
    if field in checksummed_fields:
        for c in valid:
            if c.source == "mrz" and c.mrz_checksum is True:
                return c.value

    # ── Step 3: Score each candidate ──
    for c in valid:
        base_weight = SOURCE_WEIGHTS.get(c.source, 0.4)
        penalty = _compute_penalty(c.value, field)
        val_mult = _validation_multiplier(
            c.value, field, doc_type, known_places, nationality_map
        )
        c.raw_score = (base_weight * val_mult) - penalty

        # MRZ bonus even without checksum (still machine-readable)
        if c.source == "mrz" and c.mrz_checksum is not False:
            c.raw_score += 0.1

    # ── Step 4: Consensus bonus ──
    # Group candidates by normalized value
    norm_groups: dict[str, list[Candidate]] = {}
    for c in valid:
        norm = _normalize_for_compare(c.value, field)
        if norm:
            norm_groups.setdefault(norm, []).append(c)

    # Apply consensus bonus to groups with 2+ sources
    for norm_val, group in norm_groups.items():
        if len(group) >= 2:
            for c in group:
                c.raw_score += CONSENSUS_BONUS

    # ── Step 5: Select winner ──
    valid.sort(key=lambda c: c.raw_score, reverse=True)
    winner = valid[0]

    # ── Step 6: Abstain check ──
    if winner.raw_score < ABSTAIN_THRESHOLD:
        print(f"[Vote] Abstain on {field}: best score {winner.raw_score:.2f} < {ABSTAIN_THRESHOLD}")
        return ""

    # Log decision
    sources = ", ".join(f"{c.source}={c.raw_score:.2f}" for c in valid[:3])
    print(f"[Vote] {field}: '{winner.value}' from {winner.source} ({sources})")

    return winner.value


# ═══════════════════════════════════════════════════════════════
# Passport-Visa cross-validation (separate layer)
# ═══════════════════════════════════════════════════════════════

def cross_validate_with_passport(
    visa_result: dict,
    passport_data: dict | None,
) -> dict:
    """Cross-validate visa fields against passport data.

    If passport has high-confidence values for shared fields
    (passport_no, date_of_birth, full_name), use them to validate
    or override visa extraction.

    This is a separate layer, NOT part of the core voting engine.
    """
    if not passport_data:
        return visa_result

    result = dict(visa_result)

    # Fields that should match between passport and visa
    shared_fields = ("passport_no", "date_of_birth", "full_name")

    for field in shared_fields:
        passport_val = passport_data.get(field, "")
        visa_val = result.get(field, "")

        if not passport_val:
            continue

        # If visa is empty, use passport value
        if not visa_val:
            result[field] = passport_val
            print(f"[CrossVal] {field}: using passport value '{passport_val}'")
            continue

        # If both exist but differ, prefer passport (higher reliability)
        if field == "full_name":
            if _normalize_name(passport_val) != _normalize_name(visa_val):
                # Passport name is more reliable (MRZ-backed)
                result[field] = passport_val
                print(f"[CrossVal] {field}: passport '{passport_val}' vs visa '{visa_val}' → using passport")
        elif passport_val != visa_val:
            result[field] = passport_val
            print(f"[CrossVal] {field}: passport '{passport_val}' vs visa '{visa_val}' → using passport")

    return result
