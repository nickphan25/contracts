"""
ImagePreviewWidget — Scaled image preview with rounded corners.

Features:
- Scaled image display (aspect ratio preserved)
- Title label
- Click to open full-size modal
- Hover cursor change
- Placeholder when no image loaded
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QDialog, QScrollArea,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QCursor


class ImagePreviewWidget(QFrame):
    """Image preview with rounded corners, shadow, and click-to-zoom."""

    def __init__(self, title: str = "Preview", parent=None):
        super().__init__(parent)
        self.setObjectName("imagePreview")
        self._image_path: str = ""
        self._title = title

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Title
        self._title_label = QLabel(title)
        self._title_label.setObjectName("previewTitle")
        self._title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._title_label)

        # Image container
        self._image_label = QLabel()
        self._image_label.setObjectName("previewImage")
        self._image_label.setAlignment(Qt.AlignCenter)
        self._image_label.setMinimumSize(240, 160)
        self._image_label.setCursor(QCursor(Qt.PointingHandCursor))
        self._image_label.setScaledContents(False)
        layout.addWidget(self._image_label, 1)

        # Status text
        self._status = QLabel("Chưa có ảnh")
        self._status.setObjectName("previewStatus")
        self._status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._status)

        # Show placeholder
        self._show_placeholder()

    def set_image(self, path: str) -> None:
        """Load and display image from path."""
        if not path:
            self.clear()
            return

        self._image_path = path
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self._show_placeholder()
            self._status.setText("⚠ Không thể đọc ảnh")
            return

        # Scale to fit while keeping aspect ratio
        scaled = pixmap.scaled(
            self._image_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self._image_label.setPixmap(scaled)
        self._status.setText(f"{pixmap.width()}×{pixmap.height()} px")

    def clear(self) -> None:
        """Reset to placeholder state."""
        self._image_path = ""
        self._show_placeholder()
        self._status.setText("Chưa có ảnh")

    def _show_placeholder(self) -> None:
        self._image_label.setText("📷")
        self._image_label.setStyleSheet(
            "#previewImage { font-size: 48px; color: #444466; }"
        )

    def mousePressEvent(self, event) -> None:
        """Click to open full-size preview in modal dialog."""
        if event.button() == Qt.LeftButton and self._image_path:
            self._show_fullsize()
        super().mousePressEvent(event)

    def _show_fullsize(self) -> None:
        """Open modal dialog with scrollable full-size image."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{self._title} — Full Size Preview")
        dialog.resize(900, 700)
        dialog.setObjectName("imageModal")

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        img_label = QLabel()
        img_label.setAlignment(Qt.AlignCenter)
        pixmap = QPixmap(self._image_path)
        img_label.setPixmap(pixmap)

        scroll.setWidget(img_label)
        layout.addWidget(scroll)

        dialog.exec()

    def resizeEvent(self, event) -> None:
        """Re-scale image when widget is resized."""
        super().resizeEvent(event)
        if self._image_path:
            pixmap = QPixmap(self._image_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    self._image_label.size(),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
                self._image_label.setPixmap(scaled)
