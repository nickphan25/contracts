"""
UploadPanel — Drag & drop passport/visa images.

Features:
- Drag & drop zone
- File browser button
- Image preview
- OCR trigger with progress bar
"""
from __future__ import annotations

import os
import tempfile
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QProgressBar, QFileDialog, QScrollArea, QSizePolicy,
    QGroupBox,
)
from PySide6.QtCore import Qt, Signal, QThread, QObject
from PySide6.QtGui import QPixmap, QDragEnterEvent, QDropEvent, QKeyEvent
from PySide6.QtWidgets import QApplication

from app.models.client_data import ClientData


class OCRWorker(QObject):
    """Background OCR worker using QThread."""
    finished = Signal(object)  # ClientData
    progress = Signal(str)
    error = Signal(str)

    def __init__(self, passport_path: str, visa_path: str = ""):
        super().__init__()
        self.passport_path = passport_path
        self.visa_path = visa_path

    def run(self):
        try:
            from app.services.ocr_service import OCRService
            ocr = OCRService()

            self.progress.emit("Đang xử lý ảnh Passport...")
            print(f"[OCR] Processing passport: {self.passport_path}")
            passport_data = ocr.parse_passport(self.passport_path)

            # Debug: print what OCR extracted
            print(f"[OCR] === Passport Results ===")
            for k, v in passport_data.items():
                if k != "raw_text":
                    print(f"[OCR]   {k}: '{v}'")
            raw = passport_data.get("raw_text", "")
            print(f"[OCR] Raw text length: {len(raw)} chars")
            print(f"[OCR] Raw text (FULL):\n{raw}")
            print(f"[OCR] === End ===")

            visa_data = None
            if self.visa_path:
                self.progress.emit("Đang xử lý ảnh Visa...")
                print(f"[OCR] Processing visa: {self.visa_path}")
                visa_data = ocr.parse_visa(self.visa_path, passport_data=passport_data)
                print(f"[OCR] === Visa Results ===")
                for k, v in visa_data.items():
                    if k != "raw_text":
                        print(f"[OCR]   {k}: '{v}'")
                visa_raw = visa_data.get("raw_text", "")
                print(f"[OCR] Visa raw text ({len(visa_raw)} chars):\n{visa_raw}")
                print(f"[OCR] === End ===")

            client = ClientData.from_ocr_result(passport_data, visa_data)
            print(f"[OCR] ClientData: {client.full_name} | {client.passport_no}")
            self.finished.emit(client)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error.emit(str(e))


class DropZone(QFrame):
    """Drag & drop zone for image upload."""
    file_dropped = Signal(str)

    def __init__(self, label: str, accepted_exts=None):
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setMinimumSize(280, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)  # Allow keyboard focus for Ctrl+V

        self.accepted_exts = accepted_exts or {".jpg", ".jpeg", ".png", ".bmp", ".tiff"}
        self.file_path = ""

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(8)

        self.icon_label = QLabel("📷")
        self.icon_label.setObjectName("dropIcon")
        self.icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_label)

        self.text_label = QLabel(label)
        self.text_label.setObjectName("dropText")
        self.text_label.setAlignment(Qt.AlignCenter)
        self.text_label.setWordWrap(True)
        layout.addWidget(self.text_label)

        self.paste_hint = QLabel("hoặc Ctrl+V để dán ảnh")
        self.paste_hint.setObjectName("pasteHint")
        self.paste_hint.setAlignment(Qt.AlignCenter)
        self.paste_hint.setStyleSheet("color: #888; font-size: 11px; margin-top: -4px;")
        layout.addWidget(self.paste_hint)

        self.preview = QLabel()
        self.preview.setObjectName("dropPreview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMaximumSize(250, 180)
        self.preview.hide()
        layout.addWidget(self.preview)

        self.name_label = QLabel()
        self.name_label.setObjectName("dropName")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.hide()
        layout.addWidget(self.name_label)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                fpath = url.toLocalFile()
                ext = os.path.splitext(fpath)[1].lower()
                if ext in self.accepted_exts:
                    event.acceptProposedAction()
                    self.setProperty("dragOver", True)
                    self.style().unpolish(self)
                    self.style().polish(self)
                    return

    def dragLeaveEvent(self, event):
        self.setProperty("dragOver", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("dragOver", False)
        self.style().unpolish(self)
        self.style().polish(self)

        for url in event.mimeData().urls():
            fpath = url.toLocalFile()
            ext = os.path.splitext(fpath)[1].lower()
            if ext in self.accepted_exts:
                self._set_file(fpath)
                event.acceptProposedAction()
                return

    def _set_file(self, fpath: str):
        self.file_path = fpath
        # Show preview
        pixmap = QPixmap(fpath)
        if not pixmap.isNull():
            scaled = pixmap.scaled(240, 170, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.preview.setPixmap(scaled)
            self.preview.show()

        self.name_label.setText(os.path.basename(fpath))
        self.name_label.show()
        self.icon_label.hide()
        self.text_label.setText("✅ Đã tải")

        self.file_dropped.emit(fpath)

    def browse(self):
        fpath, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh",
            "", "Images (*.jpg *.jpeg *.png *.bmp *.tiff)"
        )
        if fpath:
            self._set_file(fpath)

    def keyPressEvent(self, event: QKeyEvent):
        """Handle Ctrl+V to paste image from clipboard."""
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_V:
            self.paste_from_clipboard()
        else:
            super().keyPressEvent(event)

    def paste_from_clipboard(self):
        """Paste image from clipboard: supports both image data and file URLs."""
        clipboard = QApplication.clipboard()
        mime = clipboard.mimeData()

        # Case 1: Clipboard has file URLs (e.g. copied file from explorer)
        if mime.hasUrls():
            for url in mime.urls():
                fpath = url.toLocalFile()
                ext = os.path.splitext(fpath)[1].lower()
                if ext in self.accepted_exts:
                    self._set_file(fpath)
                    return

        # Case 2: Clipboard has image data (e.g. screenshot, snipping tool)
        if mime.hasImage():
            pixmap = clipboard.pixmap()
            if not pixmap.isNull():
                # Save to temp file
                tmp = tempfile.NamedTemporaryFile(
                    suffix=".png", prefix="ocr_paste_", delete=False,
                    dir=tempfile.gettempdir()
                )
                tmp_path = tmp.name
                tmp.close()
                pixmap.save(tmp_path, "PNG")
                self._set_file(tmp_path)
                return

    def mousePressEvent(self, event):
        """Focus on click so Ctrl+V works."""
        self.setFocus()
        super().mousePressEvent(event)


class UploadPanel(QWidget):
    """Panel 1: Upload passport + visa images, trigger OCR."""
    ocr_completed = Signal(object)  # ClientData

    def __init__(self):
        super().__init__()
        self._thread: Optional[QThread] = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 16)
        layout.setSpacing(16)

        # Title
        title = QLabel("Bước 1: Tải ảnh Passport & Visa")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        desc = QLabel("Kéo thả hoặc nhấn nút để chọn ảnh. Ảnh sẽ được quét OCR tự động.")
        desc.setObjectName("panelDesc")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Drop zones
        zones_layout = QHBoxLayout()
        zones_layout.setSpacing(20)

        # Passport zone
        pp_group = QGroupBox("Passport *")
        pp_group.setObjectName("dropGroup")
        pp_layout = QVBoxLayout(pp_group)
        self.passport_zone = DropZone("Kéo thả ảnh Passport\nhoặc nhấn nút bên dưới")
        pp_layout.addWidget(self.passport_zone)
        browse_pp = QPushButton("📁 Chọn ảnh Passport")
        browse_pp.setObjectName("btnBrowse")
        browse_pp.clicked.connect(self.passport_zone.browse)
        pp_layout.addWidget(browse_pp)

        zones_layout.addWidget(pp_group)

        # Visa zone
        visa_group = QGroupBox("Visa (tùy chọn)")
        visa_group.setObjectName("dropGroup")
        visa_layout = QVBoxLayout(visa_group)
        self.visa_zone = DropZone("Kéo thả ảnh Visa\n(không bắt buộc)")
        visa_layout.addWidget(self.visa_zone)
        browse_visa = QPushButton("📁 Chọn ảnh Visa")
        browse_visa.setObjectName("btnBrowse")
        browse_visa.clicked.connect(self.visa_zone.browse)
        visa_layout.addWidget(browse_visa)

        zones_layout.addWidget(visa_group)
        layout.addLayout(zones_layout, 1)

        # OCR controls
        ocr_frame = QFrame()
        ocr_frame.setObjectName("ocrControls")
        ocr_layout = QHBoxLayout(ocr_frame)

        self.btn_ocr = QPushButton("🔍 Bắt đầu OCR")
        self.btn_ocr.setObjectName("btnOCR")
        self.btn_ocr.setFixedWidth(200)
        self.btn_ocr.clicked.connect(self._start_ocr)
        ocr_layout.addWidget(self.btn_ocr)

        self.progress = QProgressBar()
        self.progress.setObjectName("ocrProgress")
        self.progress.setRange(0, 0)  # Indeterminate
        self.progress.hide()
        ocr_layout.addWidget(self.progress)

        self.ocr_status = QLabel()
        self.ocr_status.setObjectName("ocrStatus")
        ocr_layout.addWidget(self.ocr_status)

        layout.addWidget(ocr_frame)

    def has_images(self) -> bool:
        return bool(self.passport_zone.file_path)

    def get_image_paths(self) -> tuple[str, str]:
        """Return (passport_path, visa_path) for forwarding to FormPanel."""
        return (self.passport_zone.file_path or "", self.visa_zone.file_path or "")

    def _start_ocr(self):
        if not self.has_images():
            self.ocr_status.setText("⚠ Vui lòng chọn ảnh passport trước")
            return

        self.btn_ocr.setEnabled(False)
        self.progress.show()
        self.ocr_status.setText("Đang quét OCR...")

        self._thread = QThread(self)  # parent prevents GC
        self._worker = OCRWorker(
            self.passport_zone.file_path,
            self.visa_zone.file_path,
        )
        self._worker.moveToThread(self._thread)

        # Use QueuedConnection for cross-thread signal safety
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_ocr_done, Qt.QueuedConnection)
        self._worker.error.connect(self._on_ocr_error, Qt.QueuedConnection)
        self._worker.progress.connect(self._on_ocr_progress, Qt.QueuedConnection)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _on_ocr_done(self, client_data: ClientData):
        self.progress.hide()
        self.btn_ocr.setEnabled(True)
        self.ocr_status.setText(f"✅ OCR hoàn tất: {client_data.full_name}")
        self.ocr_completed.emit(client_data)

    def _on_ocr_error(self, msg: str):
        self.progress.hide()
        self.btn_ocr.setEnabled(True)
        self.ocr_status.setText(f"❌ Lỗi OCR: {msg}")

    def _on_ocr_progress(self, msg: str):
        self.ocr_status.setText(msg)

