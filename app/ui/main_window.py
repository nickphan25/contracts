"""
MainWindow — PySide6 wizard-style 3-panel layout.

Panel 1: Upload passport/visa images
Panel 2: Form with 20 editable fields (auto-filled from OCR)
Panel 3: Generate documents & print
"""
from __future__ import annotations

import os
import sys

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QStackedWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFrame, QApplication, QMessageBox,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QFont

from app.models.client_data import ClientData
from app.ui.upload_panel import UploadPanel
from app.ui.form_panel import FormPanel
from app.ui.generate_panel import GeneratePanel


class MainWindow(QMainWindow):
    """Main application window with wizard-style navigation."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("CONTRACTS — Hợp đồng mở TKCK")
        self.setMinimumSize(1100, 750)
        self.resize(1200, 800)

        # State
        self.client_data = ClientData()

        self._setup_ui()
        self._apply_stylesheet()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Header ──
        header = self._create_header()
        layout.addWidget(header)

        # ── Step indicators ──
        self.step_bar = self._create_step_bar()
        layout.addWidget(self.step_bar)

        # ── Stacked panels ──
        self.stack = QStackedWidget()
        self.upload_panel = UploadPanel()
        self.form_panel = FormPanel()
        self.generate_panel = GeneratePanel()

        self.stack.addWidget(self.upload_panel)
        self.stack.addWidget(self.form_panel)
        self.stack.addWidget(self.generate_panel)
        layout.addWidget(self.stack, 1)

        # ── Bottom navigation ──
        nav = self._create_navigation()
        layout.addWidget(nav)

        # Connect signals
        self.upload_panel.ocr_completed.connect(self._on_ocr_completed)
        self.form_panel.data_changed.connect(self._on_data_changed)

    def _create_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(70)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(24, 0, 24, 0)

        title = QLabel("CONTRACTS")
        title.setObjectName("headerTitle")
        layout.addWidget(title)

        subtitle = QLabel("Hợp đồng mở tài khoản chứng khoán • Passport OCR → Auto-fill → Print")
        subtitle.setObjectName("headerSubtitle")
        layout.addStretch()
        layout.addWidget(subtitle)

        return header

    def _create_step_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("stepBar")
        bar.setFixedHeight(52)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 8, 24, 8)

        self.step_labels = []
        steps = [
            ("① UPLOAD", "Tải ảnh Passport / Visa"),
            ("② FORM", "Kiểm tra & chỉnh sửa dữ liệu"),
            ("③ GENERATE", "Tạo hợp đồng & In"),
        ]
        for i, (title, desc) in enumerate(steps):
            step_widget = QFrame()
            step_widget.setObjectName(f"step_{i}")
            step_layout = QHBoxLayout(step_widget)
            step_layout.setContentsMargins(12, 4, 12, 4)

            lbl = QLabel(f"{title}")
            lbl.setObjectName("stepTitle")
            step_layout.addWidget(lbl)

            desc_lbl = QLabel(desc)
            desc_lbl.setObjectName("stepDesc")
            step_layout.addWidget(desc_lbl)

            self.step_labels.append(step_widget)
            layout.addWidget(step_widget)

            if i < len(steps) - 1:
                arrow = QLabel("→")
                arrow.setObjectName("stepArrow")
                layout.addWidget(arrow)

        layout.addStretch()
        self._update_step_indicators(0)
        return bar

    def _create_navigation(self) -> QWidget:
        nav = QFrame()
        nav.setObjectName("navBar")
        nav.setFixedHeight(60)
        layout = QHBoxLayout(nav)
        layout.setContentsMargins(24, 8, 24, 8)

        self.btn_prev = QPushButton("← Quay lại")
        self.btn_prev.setObjectName("btnPrev")
        self.btn_prev.setFixedWidth(140)
        self.btn_prev.clicked.connect(self._go_prev)
        layout.addWidget(self.btn_prev)

        layout.addStretch()

        # Status label
        self.status_label = QLabel("Sẵn sàng")
        self.status_label.setObjectName("statusLabel")
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.btn_next = QPushButton("Tiếp tục →")
        self.btn_next.setObjectName("btnNext")
        self.btn_next.setFixedWidth(140)
        self.btn_next.clicked.connect(self._go_next)
        layout.addWidget(self.btn_next)

        self._update_nav_buttons(0)
        return nav

    def _update_step_indicators(self, current_index: int):
        for i, step in enumerate(self.step_labels):
            if i == current_index:
                step.setProperty("state", "active")
            elif i < current_index:
                step.setProperty("state", "done")
            else:
                step.setProperty("state", "pending")
            step.style().unpolish(step)
            step.style().polish(step)

    def _update_nav_buttons(self, index: int):
        self.btn_prev.setEnabled(index > 0)
        if index == 2:
            self.btn_next.setText("Hoàn tất ✓")
        else:
            self.btn_next.setText("Tiếp tục →")

    def _go_prev(self):
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self._update_step_indicators(idx - 1)
            self._update_nav_buttons(idx - 1)

    def _go_next(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            # Validate upload before proceeding
            if not self.upload_panel.has_images():
                QMessageBox.warning(self, "Thiếu ảnh", "Vui lòng tải lên ít nhất 1 ảnh passport.")
                return
        elif idx == 1:
            # Save form data
            self.client_data = self.form_panel.get_client_data()
            self.generate_panel.set_client_data(self.client_data)

        if idx < 2:
            self.stack.setCurrentIndex(idx + 1)
            self._update_step_indicators(idx + 1)
            self._update_nav_buttons(idx + 1)

    def _on_ocr_completed(self, client_data: ClientData):
        """Called when OCR finishes and produces data."""
        self.client_data = client_data
        self.form_panel.set_client_data(client_data)

        # Forward image paths: UploadPanel → MainWindow → FormPanel
        pp_path, visa_path = self.upload_panel.get_image_paths()
        self.form_panel.set_image_paths(pp_path, visa_path)

        self.status_label.setText(f"OCR: {client_data.full_name}")

        # Auto-advance to Form panel
        self.stack.setCurrentIndex(1)
        self._update_step_indicators(1)
        self._update_nav_buttons(1)

    def _on_data_changed(self, client_data: ClientData):
        """Called when form data is edited."""
        self.client_data = client_data

    def _apply_stylesheet(self):
        from app.utils import resource_path
        qss_path = resource_path(os.path.join("app", "ui", "style.qss"))
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())
