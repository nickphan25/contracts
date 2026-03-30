"""
SectionWidget — Form section with header and configurable column grid.

Features:
- Section title with icon
- Configurable column count (default 2)
- Grid layout for SmartLineEdit fields
- Distinct background per section via QSS
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QGridLayout, QLabel,
)
from PySide6.QtCore import Qt

from app.ui.widgets.smart_line_edit import SmartLineEdit


class SectionWidget(QFrame):
    """Form section with header and N-column grid of SmartLineEdit fields."""

    def __init__(
        self,
        title: str,
        fields: list[tuple[str, str, str]],
        columns: int = 2,
        section_id: str = "",
        parent=None,
    ):
        """
        Args:
            title: Section header text (e.g. "🛂 Passport Information")
            fields: List of (field_name, label, placeholder) tuples.
                    Use field_name="__full_width__" prefix to span full row.
            columns: Number of columns in the grid (default 2)
            section_id: CSS identifier for distinct styling
        """
        super().__init__(parent)
        self.setObjectName("section")
        if section_id:
            self.setProperty("sectionId", section_id)

        self._fields: dict[str, SmartLineEdit] = {}
        self._columns = columns

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # ── Section header ──
        header = QLabel(title)
        header.setObjectName("sectionHeader")
        layout.addWidget(header)

        # ── Field grid ──
        grid = QGridLayout()
        grid.setSpacing(12)
        grid.setContentsMargins(0, 4, 0, 0)

        row = 0
        col = 0
        for field_name, label, placeholder in fields:
            full_width = field_name.startswith("__full__")
            actual_name = field_name.replace("__full__", "") if full_width else field_name

            widget = SmartLineEdit(label=label, placeholder=placeholder)
            self._fields[actual_name] = widget

            if full_width:
                # Move to next row if we're mid-row
                if col > 0:
                    row += 1
                    col = 0
                grid.addWidget(widget, row, 0, 1, columns)
                row += 1
                col = 0
            else:
                grid.addWidget(widget, row, col)
                col += 1
                if col >= columns:
                    col = 0
                    row += 1

        layout.addLayout(grid)

    @property
    def fields(self) -> dict[str, SmartLineEdit]:
        """Access to SmartLineEdit widgets by field name."""
        return self._fields

    def get_field(self, name: str) -> Optional[SmartLineEdit]:
        return self._fields.get(name)
