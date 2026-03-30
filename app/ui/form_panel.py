"""
FormPanel — Modern 2-column layout with image previews and sectioned form.

Left column: Passport + Visa image previews
Right column: 4 form sections (Passport, Visa, Contact, Business)

Uses SmartLineEdit for confidence-aware fields and SectionWidget for grouping.
All OCR mapping goes through form_mapper.py — this panel only renders and emits.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QPushButton,
)
from PySide6.QtCore import Qt, Signal

from app.models.client_data import ClientData
from app.ui.widgets.smart_line_edit import SmartLineEdit
from app.ui.widgets.image_preview import ImagePreviewWidget
from app.ui.widgets.section_widget import SectionWidget
from app.ui.form_mapper import map_client_to_fields, map_confidence, fields_to_client


# Fields where user corrections should be learned
_LEARNABLE_FIELDS = {
    "place_of_birth", "passport_issue_place",
    "visa_issue_place", "nationality",
}


class FormPanel(QWidget):
    """Panel 2: Two-column layout with image previews and form sections."""

    data_changed = Signal(object)  # ClientData

    def __init__(self):
        super().__init__()
        self._all_fields: dict[str, SmartLineEdit] = {}
        self._ocr_originals: dict[str, str] = {}
        self._sections: list[SectionWidget] = []
        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 8)
        outer.setSpacing(12)

        # ── Header ──
        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("Kiểm tra & Chỉnh sửa Thông tin")
        title.setObjectName("panelTitle")
        header.addWidget(title)
        header.addStretch()

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("formSummary")
        header.addWidget(self.summary_label)

        outer.addLayout(header)

        desc = QLabel("Dữ liệu được tự động điền từ OCR. Các trường có viền màu cần kiểm tra lại.")
        desc.setObjectName("panelDesc")
        desc.setWordWrap(True)
        outer.addWidget(desc)

        # ── Two-column layout ──
        two_col = QHBoxLayout()
        two_col.setSpacing(16)

        # LEFT: Image previews
        left_panel = QVBoxLayout()
        left_panel.setSpacing(12)

        self.passport_preview = ImagePreviewWidget(title="🛂 Passport")
        left_panel.addWidget(self.passport_preview)

        self.visa_preview = ImagePreviewWidget(title="📋 Visa")
        left_panel.addWidget(self.visa_preview)

        left_panel.addStretch()

        left_wrapper = QWidget()
        left_wrapper.setObjectName("imageColumn")
        left_wrapper.setFixedWidth(300)
        left_wrapper.setLayout(left_panel)
        two_col.addWidget(left_wrapper)

        # RIGHT: Scrollable form sections
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("formScroll")

        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(20)
        scroll_layout.setContentsMargins(0, 0, 12, 0)

        # ── Section 1: Passport ──
        passport_section = SectionWidget(
            title="🛂 Thông tin Passport",
            fields=[
                ("full_name", "Họ và tên / Full Name *", "Nhập họ và tên..."),
                ("passport_no", "Số hộ chiếu / Passport No. *", "VD: EH1234567"),
                ("date_of_birth", "Ngày sinh / DOB", "DD/MM/YYYY"),
                ("nationality", "Quốc tịch / Nationality", "VD: CHINA"),
                ("sex", "Giới tính / Sex", "M / F"),
                ("passport_expiry_date", "Hết hạn HC / Expiry", "DD/MM/YYYY"),
                ("passport_issue_date", "Ngày cấp HC / Issue Date", "DD/MM/YYYY"),
                ("passport_issue_place", "Nơi cấp HC / Issue Place", "VD: GUANGDONG"),
                ("place_of_birth", "Nơi sinh / Place of Birth", "VD: SHANGHAI"),
            ],
            columns=2,
            section_id="passport",
        )
        scroll_layout.addWidget(passport_section)
        self._sections.append(passport_section)

        # ── Section 2: Visa ──
        visa_section = SectionWidget(
            title="📋 Thông tin Visa",
            fields=[
                ("visa_no", "Số Visa / Visa No.", "VD: DA1234567"),
                ("visa_expiry_date", "Hết hạn Visa / Expiry", "DD/MM/YYYY"),
                ("visa_issue_date", "Ngày cấp Visa / Issue Date", "DD/MM/YYYY"),
                ("visa_issue_place", "Nơi cấp Visa / Issue Place", "VD: HÀ NỘI"),
            ],
            columns=2,
            section_id="visa",
        )
        scroll_layout.addWidget(visa_section)
        self._sections.append(visa_section)

        # ── Section 3: Contact ──
        contact_section = SectionWidget(
            title="📞 Thông tin Liên hệ",
            fields=[
                ("phone", "Số điện thoại / Phone", "VD: 0912345678"),
                ("email", "Email", "VD: name@email.com"),
                ("__full__contact_address", "Địa chỉ liên hệ tại VN", "Nhập địa chỉ tại Việt Nam..."),
                ("__full__permanent_address", "Địa chỉ thường trú (nước ngoài)", "Nhập địa chỉ thường trú..."),
            ],
            columns=2,
            section_id="contact",
        )
        scroll_layout.addWidget(contact_section)
        self._sections.append(contact_section)

        # ── Section 4: Business ──
        biz_section = SectionWidget(
            title="💼 Thông tin Giao dịch",
            fields=[
                ("trading_code", "Mã số giao dịch / MSGD", "Nhập MSGD..."),
                ("matrix_card", "Thẻ ma trận / Matrix Card", "Nhập số thẻ..."),
                ("ctv", "CTV giới thiệu / Referral", "Nhập tên CTV..."),
                ("bank_name", "Tên ngân hàng / Bank Name", "BIDV - NKKN"),
            ],
            columns=2,
            section_id="business",
        )
        scroll_layout.addWidget(biz_section)
        self._sections.append(biz_section)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        two_col.addWidget(scroll, 1)

        outer.addLayout(two_col, 1)

        # ── Bottom action bar ──
        bottom = QHBoxLayout()
        btn_clear = QPushButton("🗑 Xóa tất cả")
        btn_clear.setObjectName("btnClear")
        btn_clear.clicked.connect(self._clear_all)
        bottom.addWidget(btn_clear)
        bottom.addStretch()
        outer.addLayout(bottom)

        # ── Collect all fields from sections ──
        for section in self._sections:
            for name, widget in section.fields.items():
                self._all_fields[name] = widget
                widget.textChanged.connect(self._on_field_changed)
                # Learnable fields: save correction on edit finish
                if name in _LEARNABLE_FIELDS:
                    widget.editingFinished.connect(
                        lambda fn=name: self._on_learnable_edited(fn)
                    )

    # ── Public API ──

    def set_client_data(self, data: ClientData) -> None:
        """Populate form from ClientData via form_mapper."""
        values = map_client_to_fields(data)
        confidence = map_confidence(data)

        for field_name, widget in self._all_fields.items():
            value = values.get(field_name, "")
            widget.blockSignals(True)
            widget.setText(value)
            widget.blockSignals(False)

            # Store OCR originals for learnable fields
            if field_name in _LEARNABLE_FIELDS and value:
                self._ocr_originals[field_name] = value

            # Apply confidence
            conf = confidence.get(field_name)
            if conf is not None:
                widget.set_confidence(conf if value else 0)
            else:
                widget.set_confidence(-1)

        self._update_summary()

    def set_image_paths(self, passport_path: str = "", visa_path: str = "") -> None:
        """Set image previews from file paths."""
        if passport_path:
            self.passport_preview.set_image(passport_path)
        if visa_path:
            self.visa_preview.set_image(visa_path)

    def get_client_data(self) -> ClientData:
        """Read form fields into a ClientData object via form_mapper."""
        field_values = {name: w.text() for name, w in self._all_fields.items()}
        return fields_to_client(field_values)

    # ── Internal ──

    def _on_field_changed(self):
        self._update_summary()
        data = self.get_client_data()
        self.data_changed.emit(data)

    def _on_learnable_edited(self, field_name: str):
        """Called when user finishes editing a learnable field."""
        original = self._ocr_originals.get(field_name, "")
        if not original:
            return
        current = self._all_fields[field_name].text().strip()
        if not current or current.upper() == original.upper():
            return
        try:
            from app.services.correction_store import CorrectionStore
            store = CorrectionStore.get_instance()
            store.learn(original, current)
        except Exception as e:
            print(f"[FormPanel] Correction save error: {e}")

    def _update_summary(self):
        filled = sum(1 for w in self._all_fields.values() if w.text().strip())
        total = len(self._all_fields)
        name_widget = self._all_fields.get("full_name")
        name_text = name_widget.text().strip() if name_widget else ""
        if name_text:
            self.summary_label.setText(f"👤 {name_text} — {filled}/{total} fields")
        else:
            self.summary_label.setText(f"{filled}/{total} fields")

    def _clear_all(self):
        for widget in self._all_fields.values():
            widget.clear()
