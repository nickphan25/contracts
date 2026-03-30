"""
SmartLineEdit — Label-on-top input with confidence indicator.

Features:
- Label above input field
- Confidence-based border-left color + background tint + icon
- Read-only toggle
- QSS property-based styling via setProperty("confidence", level)
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
)
from PySide6.QtCore import Qt, Signal


class SmartLineEdit(QWidget):
    """Composite widget: label on top + QLineEdit with confidence indicator."""

    textChanged = Signal(str)
    editingFinished = Signal()

    def __init__(self, label: str = "", placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("smartField")
        self._confidence_level: str = ""  # "", "high", "medium", "low"
        self._confidence_value: int = -1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        # ── Top row: label + confidence icon ──
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(4)

        self._label = QLabel(label)
        self._label.setObjectName("smartLabel")
        top_row.addWidget(self._label)

        top_row.addStretch()

        self._icon = QLabel("")
        self._icon.setObjectName("smartIcon")
        self._icon.setFixedWidth(20)
        self._icon.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top_row.addWidget(self._icon)

        layout.addLayout(top_row)

        # ── Input field ──
        self._input = QLineEdit()
        self._input.setObjectName("smartInput")
        if placeholder:
            self._input.setPlaceholderText(placeholder)

        # Forward signals
        self._input.textChanged.connect(self.textChanged.emit)
        self._input.editingFinished.connect(self.editingFinished.emit)

        layout.addWidget(self._input)

    # ── Public API ──

    def text(self) -> str:
        return self._input.text()

    def setText(self, text: str) -> None:
        self._input.setText(text)

    def setPlaceholderText(self, text: str) -> None:
        self._input.setPlaceholderText(text)

    def blockSignals(self, block: bool) -> bool:
        return self._input.blockSignals(block)

    def clear(self) -> None:
        self._input.clear()
        self.set_confidence(-1)

    def set_readonly(self, readonly: bool) -> None:
        """Toggle read-only mode. High-confidence fields can be locked."""
        self._input.setReadOnly(readonly)
        self._input.setProperty("readonly", "true" if readonly else "false")
        self._input.style().unpolish(self._input)
        self._input.style().polish(self._input)

    def set_confidence(self, value: int) -> None:
        """
        Set confidence level (0-100) or -1 for no confidence data.

        Applies:
        - Border-left color via QSS property
        - Background tint
        - Status icon (✓ / ⚠ / ✗)
        - Tooltip
        """
        self._confidence_value = value

        if value < 0:
            level = ""
            self._icon.setText("")
            self._input.setToolTip("")
        elif value >= 80:
            level = "high"
            self._icon.setText("✓")
            self._input.setToolTip(f"Confidence: {value}% ✓")
        elif value >= 50:
            level = "medium"
            self._icon.setText("⚠")
            self._input.setToolTip(f"Confidence: {value}% ⚠ — Nên kiểm tra lại")
        elif value > 0:
            level = "low"
            self._icon.setText("✗")
            self._input.setToolTip(f"Confidence: {value}% ✗ — Cần kiểm tra kỹ")
        else:
            level = "empty"
            self._icon.setText("—")
            self._input.setToolTip("Không nhận diện được — nhập thủ công")

        self._confidence_level = level

        # Apply via QSS property
        self._input.setProperty("confidence", level)
        self._input.style().unpolish(self._input)
        self._input.style().polish(self._input)

        self._icon.setProperty("confidence", level)
        self._icon.style().unpolish(self._icon)
        self._icon.style().polish(self._icon)

    @property
    def confidence_level(self) -> str:
        return self._confidence_level

    @property
    def confidence_value(self) -> int:
        return self._confidence_value

    @property
    def input_widget(self) -> QLineEdit:
        """Direct access to underlying QLineEdit for advanced use."""
        return self._input
