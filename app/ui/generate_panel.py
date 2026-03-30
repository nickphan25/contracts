"""
GeneratePanel — Template selection, generation, and printing.

Features:
- Template checklist (select which contracts to generate)
- Per-template duplex toggle (1 mặt / 2 mặt)
- Per-template copy count with smart defaults
- Output folder chooser
- Generate button with progress
- Print selected button (respects checkbox selection)
"""
from __future__ import annotations

import os
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QFrame, QProgressBar, QFileDialog, QGroupBox,
    QScrollArea, QLineEdit, QMessageBox, QComboBox, QSpinBox,
)
from PySide6.QtCore import Qt, Signal, QThread, QObject

from app.models.client_data import ClientData


# ──────────────────────────────────────────────
# Default print settings per template
# ──────────────────────────────────────────────

# Templates that should default to 1 mặt (simplex)
_SIMPLEX_DEFAULTS = {
    "5.VSD_UQ xin cap",       # matches partial filename
    "GIẤY ĐĂNG KÝ MÃ SỐ",   # matches partial filename
}

# Templates that default to 1 copy (all others = 2 copies)
_SINGLE_COPY_DEFAULTS = {
    "BB giao nhận",           # matches partial filename
    "GIẤY XÁC NHẬN CTV",     # matches partial filename
}


def _should_default_simplex(template_name: str) -> bool:
    """Check if a template should default to 1 mặt."""
    for pattern in _SIMPLEX_DEFAULTS:
        if pattern in template_name:
            return True
    return False


def _should_default_single_copy(template_name: str) -> bool:
    """Check if a template should default to 1 copy."""
    for pattern in _SINGLE_COPY_DEFAULTS:
        if pattern in template_name:
            return True
    return False


class GenerateWorker(QObject):
    """Background document generation worker."""
    finished = Signal(list)  # list of generated file paths
    progress = Signal(int, int)  # current, total
    error = Signal(str)

    def __init__(self, template_dir, template_indices, placeholder_dict, output_dir, client_name):
        super().__init__()
        self.template_dir = template_dir
        self.template_indices = template_indices
        self.placeholder_dict = placeholder_dict
        self.output_dir = output_dir
        self.client_name = client_name

    def run(self):
        try:
            from app.services.document_service import DocumentService
            doc_svc = DocumentService(self.template_dir)
            results = doc_svc.generate_batch(
                self.template_indices,
                self.placeholder_dict,
                self.output_dir,
                self.client_name,
                progress_callback=lambda c, t: self.progress.emit(c, t),
            )
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))


class PrintWorker(QObject):
    """Background printing worker using Word COM automation."""
    finished = Signal(list)  # list of success booleans
    progress = Signal(int, int)
    error = Signal(str)

    def __init__(self, print_jobs):
        """
        Args:
            print_jobs: list of PrintJob (file_path, duplex, copies)
        """
        super().__init__()
        self.print_jobs = print_jobs

    def run(self):
        try:
            from app.services.print_service import PrintService
            svc = PrintService()
            results = svc.print_batch_com(
                self.print_jobs,
                progress_callback=lambda c, t: self.progress.emit(c, t),
            )
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))


class GeneratePanel(QWidget):
    """Panel 3: Select templates, generate docs, print."""

    def __init__(self):
        super().__init__()
        self._client_data: Optional[ClientData] = None
        self._template_rows: list[dict] = []  # {checkbox, duplex_combo, copies_spin, filepath}
        self._generated_files: list[str] = []  # paths of successfully generated files
        self._thread: Optional[QThread] = None
        self._template_dir = None
        try:
            from app.utils import resource_path
            self._template_dir = resource_path("templates")
        except Exception:
            self._template_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "templates"
            )
        self._setup_ui()
        self._load_templates()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 16)
        layout.setSpacing(16)

        title = QLabel("Bước 3: Tạo Hợp đồng & In")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        desc = QLabel("Chọn các mẫu hợp đồng cần tạo, chọn thư mục lưu, sau đó nhấn Tạo.")
        desc.setObjectName("panelDesc")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Template selection
        tmpl_group = QGroupBox("📋 Chọn mẫu hợp đồng")
        tmpl_group.setObjectName("templateGroup")
        tmpl_layout = QVBoxLayout(tmpl_group)

        # Select all / deselect all
        select_row = QHBoxLayout()
        btn_all = QPushButton("✅ Chọn tất cả")
        btn_all.setObjectName("btnSmall")
        btn_all.clicked.connect(lambda: self._toggle_all(True))
        select_row.addWidget(btn_all)

        btn_none = QPushButton("❌ Bỏ chọn tất cả")
        btn_none.setObjectName("btnSmall")
        btn_none.clicked.connect(lambda: self._toggle_all(False))
        select_row.addWidget(btn_none)
        select_row.addStretch()
        tmpl_layout.addLayout(select_row)

        # Column headers (inside a row that mirrors the checklist row structure)
        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        header_row.setContentsMargins(24, 0, 0, 0)  # align with checkbox text
        h_name = QLabel("Tên mẫu")
        h_name.setStyleSheet("color: #8892b0; font-size: 11px; font-weight: bold;")
        header_row.addWidget(h_name, 1)
        h_duplex = QLabel("Kiểu in")
        h_duplex.setStyleSheet("color: #8892b0; font-size: 11px; font-weight: bold;")
        h_duplex.setFixedWidth(90)
        h_duplex.setAlignment(Qt.AlignCenter)
        header_row.addWidget(h_duplex)
        h_copies = QLabel("Số bản")
        h_copies.setStyleSheet("color: #8892b0; font-size: 11px; font-weight: bold;")
        h_copies.setFixedWidth(56)
        h_copies.setAlignment(Qt.AlignCenter)
        header_row.addWidget(h_copies)
        tmpl_layout.addLayout(header_row)

        # Scrollable checklist
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMaximumHeight(300)
        self.checklist_widget = QWidget()
        self.checklist_layout = QVBoxLayout(self.checklist_widget)
        self.checklist_layout.setSpacing(4)
        self.checklist_layout.setContentsMargins(0, 0, 0, 0)
        self.checklist_layout.addStretch()
        scroll.setWidget(self.checklist_widget)
        tmpl_layout.addWidget(scroll)

        layout.addWidget(tmpl_group, 1)

        # Output folder
        folder_row = QHBoxLayout()
        folder_label = QLabel("📂 Thư mục lưu:")
        folder_label.setObjectName("folderLabel")
        folder_row.addWidget(folder_label)

        self.folder_edit = QLineEdit()
        self.folder_edit.setObjectName("folderEdit")
        self.folder_edit.setPlaceholderText("Chọn thư mục lưu file đầu ra...")
        self.folder_edit.setText(os.path.join(os.path.expanduser("~"), "Desktop", "CONTRACTS_OUTPUT"))
        folder_row.addWidget(self.folder_edit, 1)

        btn_browse = QPushButton("📁 Chọn")
        btn_browse.setObjectName("btnBrowse")
        btn_browse.clicked.connect(self._browse_folder)
        folder_row.addWidget(btn_browse)
        layout.addLayout(folder_row)

        # Action buttons
        actions = QHBoxLayout()
        actions.setSpacing(16)

        self.btn_generate = QPushButton("📄 Tạo Hợp đồng")
        self.btn_generate.setObjectName("btnGenerate")
        self.btn_generate.setFixedHeight(44)
        self.btn_generate.clicked.connect(self._start_generate)
        actions.addWidget(self.btn_generate)

        self.btn_print = QPushButton("🖨 In theo lựa chọn")
        self.btn_print.setObjectName("btnPrint")
        self.btn_print.setFixedHeight(44)
        self.btn_print.setEnabled(False)
        self.btn_print.clicked.connect(self._start_print)
        actions.addWidget(self.btn_print)

        self.btn_open_folder = QPushButton("📂 Mở thư mục")
        self.btn_open_folder.setObjectName("btnOpenFolder")
        self.btn_open_folder.setFixedHeight(44)
        self.btn_open_folder.setEnabled(False)
        self.btn_open_folder.clicked.connect(self._open_output_folder)
        actions.addWidget(self.btn_open_folder)

        layout.addLayout(actions)

        # Progress
        self.progress = QProgressBar()
        self.progress.setObjectName("genProgress")
        self.progress.hide()
        layout.addWidget(self.progress)

        self.status_label = QLabel()
        self.status_label.setObjectName("genStatus")
        layout.addWidget(self.status_label)

    def _load_templates(self):
        """Load available templates from template directory."""
        try:
            from app.services.document_service import DocumentService
            svc = DocumentService(self._template_dir)
            templates = svc.get_available_templates()

            for i, tmpl in enumerate(templates):
                row_layout = QHBoxLayout()
                row_layout.setSpacing(12)
                row_layout.setContentsMargins(0, 2, 0, 2)

                # Checkbox with template name
                cb = QCheckBox(tmpl.display_name)
                cb.setChecked(True)
                cb.setToolTip(tmpl.filepath)
                row_layout.addWidget(cb, 1)

                # Duplex combo
                duplex_combo = QComboBox()
                duplex_combo.addItems(["2 mặt", "1 mặt"])
                duplex_combo.setFixedWidth(90)
                duplex_combo.setToolTip("Chọn in 1 mặt hoặc 2 mặt")
                # Check filename for default
                if _should_default_simplex(tmpl.filename):
                    duplex_combo.setCurrentIndex(1)  # "1 mặt"
                row_layout.addWidget(duplex_combo)

                # Copies spin
                copies_spin = QSpinBox()
                copies_spin.setRange(1, 10)
                copies_spin.setFixedWidth(56)
                copies_spin.setToolTip("Số bản in")
                # Default: 1 for BB giao nhận, 2 for everything else
                if _should_default_single_copy(tmpl.filename):
                    copies_spin.setValue(1)
                else:
                    copies_spin.setValue(2)
                row_layout.addWidget(copies_spin)

                # Container widget for the row
                row_widget = QWidget()
                row_widget.setLayout(row_layout)
                self.checklist_layout.insertWidget(i, row_widget)

                self._template_rows.append({
                    "checkbox": cb,
                    "duplex_combo": duplex_combo,
                    "copies_spin": copies_spin,
                    "filepath": tmpl.filepath,
                    "filename": tmpl.filename,
                    "index": i,
                })

        except Exception as e:
            error_label = QLabel(f"⚠ Không thể tải templates: {e}")
            self.checklist_layout.insertWidget(0, error_label)

    def _toggle_all(self, checked: bool):
        for row in self._template_rows:
            row["checkbox"].setChecked(checked)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu", self.folder_edit.text())
        if folder:
            self.folder_edit.setText(folder)

    def set_client_data(self, data: ClientData):
        self._client_data = data

    def _get_selected_indices(self) -> list[int]:
        return [row["index"] for row in self._template_rows if row["checkbox"].isChecked()]

    def _get_selected_rows(self) -> list[dict]:
        """Get rows that are checked."""
        return [row for row in self._template_rows if row["checkbox"].isChecked()]

    def _start_generate(self):
        if not self._client_data:
            QMessageBox.warning(self, "Thiếu dữ liệu", "Chưa có dữ liệu khách hàng. Vui lòng quay lại bước 2.")
            return

        selected = self._get_selected_indices()
        if not selected:
            QMessageBox.warning(self, "Chưa chọn mẫu", "Vui lòng chọn ít nhất 1 mẫu hợp đồng.")
            return

        output_dir = self.folder_edit.text().strip()
        if not output_dir:
            QMessageBox.warning(self, "Thiếu thư mục", "Vui lòng chọn thư mục lưu.")
            return

        self.btn_generate.setEnabled(False)
        self.progress.setRange(0, len(selected))
        self.progress.setValue(0)
        self.progress.show()
        self.status_label.setText("Đang tạo hợp đồng...")

        self._thread = QThread()
        placeholder_dict = self._client_data.to_placeholder_dict()
        self._gen_worker = GenerateWorker(
            self._template_dir, selected, placeholder_dict,
            output_dir, self._client_data.full_name,
        )
        self._gen_worker.moveToThread(self._thread)
        self._thread.started.connect(self._gen_worker.run)
        self._gen_worker.finished.connect(self._on_generate_done)
        self._gen_worker.error.connect(self._on_generate_error)
        self._gen_worker.progress.connect(lambda c, t: self.progress.setValue(c))
        self._gen_worker.finished.connect(self._thread.quit)
        self._gen_worker.error.connect(self._thread.quit)
        self._thread.start()

    def _on_generate_done(self, results: list[str]):
        self.progress.hide()
        self.btn_generate.setEnabled(True)

        errors = [r for r in results if r.startswith("ERROR:")]
        success = [r for r in results if not r.startswith("ERROR:")]
        self._generated_files = success

        # Build mapping from template index → generated file path
        # results order matches selected indices order
        selected_rows = self._get_selected_rows()
        self._generated_map = {}  # index → file_path
        success_idx = 0
        for row in selected_rows:
            if success_idx < len(results):
                result = results[success_idx]
                if not result.startswith("ERROR:"):
                    self._generated_map[row["index"]] = result
                success_idx += 1

        if errors:
            self.status_label.setText(f"✅ {len(success)} tạo thành công, ❌ {len(errors)} lỗi")
        else:
            self.status_label.setText(f"✅ Đã tạo {len(success)} hợp đồng thành công!")

        self.btn_print.setEnabled(len(success) > 0)
        self.btn_open_folder.setEnabled(len(success) > 0)

    def _on_generate_error(self, msg: str):
        self.progress.hide()
        self.btn_generate.setEnabled(True)
        self.status_label.setText(f"❌ Lỗi: {msg}")

    def _start_print(self):
        if not self._generated_files:
            return

        # Build print jobs from CHECKED templates that have generated files
        from app.services.print_service import PrintJob

        selected_rows = self._get_selected_rows()
        print_jobs = []

        for row in selected_rows:
            idx = row["index"]
            file_path = self._generated_map.get(idx)
            if not file_path:
                continue

            duplex = row["duplex_combo"].currentIndex() == 0  # 0 = "2 mặt", 1 = "1 mặt"
            copies = row["copies_spin"].value()

            print_jobs.append(PrintJob(
                file_path=file_path,
                duplex=duplex,
                copies=copies,
            ))

        if not print_jobs:
            QMessageBox.warning(self, "Không có file", "Không có file nào được chọn để in.")
            return

        # Build confirmation message with details
        details = []
        for job in print_jobs:
            name = os.path.basename(job.file_path)
            side = "2 mặt" if job.duplex else "1 mặt"
            details.append(f"  • {name} ({side}, {job.copies} bản)")

        reply = QMessageBox.question(
            self, "Xác nhận in",
            f"In {len(print_jobs)} file:\n" + "\n".join(details) +
            f"\n\n(MS Word sẽ mở và in tự động)",
        )
        if reply != QMessageBox.Yes:
            return

        self.btn_print.setEnabled(False)
        self.progress.setRange(0, len(print_jobs))
        self.progress.setValue(0)
        self.progress.show()
        self.status_label.setText("Đang in...")

        self._thread = QThread()
        self._print_worker = PrintWorker(print_jobs)
        self._print_worker.moveToThread(self._thread)
        self._thread.started.connect(self._print_worker.run)
        self._print_worker.finished.connect(self._on_print_done)
        self._print_worker.error.connect(self._on_print_error)
        self._print_worker.progress.connect(lambda c, t: self.progress.setValue(c))
        self._print_worker.finished.connect(self._thread.quit)
        self._print_worker.error.connect(self._thread.quit)
        self._thread.start()

    def _on_print_done(self, results: list[bool]):
        self.progress.hide()
        self.btn_print.setEnabled(True)
        success = sum(1 for r in results if r)
        self.status_label.setText(f"🖨 Đã gửi in {success}/{len(results)} file")

    def _on_print_error(self, msg: str):
        self.progress.hide()
        self.btn_print.setEnabled(True)
        self.status_label.setText(f"❌ Lỗi in: {msg}")

    def _open_output_folder(self):
        folder = self.folder_edit.text().strip()
        if os.path.isdir(folder):
            os.startfile(folder)
