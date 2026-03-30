"""
form_mapper — Maps OCR result fields to form field names.

Decouples OCR output structure from UI field structure.
FormPanel only consumes the mapping output, never touches OCR internals.
"""
from __future__ import annotations

from app.models.client_data import ClientData


def map_client_to_fields(data: ClientData) -> dict[str, str]:
    """Map ClientData attributes to form field values."""
    return {
        # Passport
        "full_name": data.full_name,
        "date_of_birth": data.date_of_birth,
        "place_of_birth": data.place_of_birth,
        "nationality": data.nationality,
        "sex": data.sex,
        "passport_no": data.passport_no,
        "passport_issue_date": data.passport_issue_date,
        "passport_expiry_date": data.passport_expiry_date,
        "passport_issue_place": data.passport_issue_place,
        # Visa
        "visa_no": data.visa_no,
        "visa_issue_date": data.visa_issue_date,
        "visa_expiry_date": data.visa_expiry_date,
        "visa_issue_place": data.visa_issue_place,
        # Contact
        "phone": data.phone,
        "email": data.email,
        "contact_address": data.contact_address,
        "permanent_address": data.permanent_address,
        # Business
        "trading_code": data.trading_code,
        "matrix_card": data.matrix_card,
        "ctv": data.ctv,
        "bank_name": data.bank_name,
    }


def map_confidence(data: ClientData) -> dict[str, int]:
    """Extract confidence scores from ClientData."""
    return dict(getattr(data, "_confidence", {}))


def fields_to_client(field_values: dict[str, str]) -> ClientData:
    """Build ClientData from form field values dict."""
    data = ClientData()
    for field_name, value in field_values.items():
        if hasattr(data, field_name):
            setattr(data, field_name, value.strip())
    return data
