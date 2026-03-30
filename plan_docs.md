# CONTRACTS — Passport OCR → Auto-fill → Document Generation

**CONTRACTS** là ứng dụng Desktop (Windows) giúp tự động hóa quy trình mở tài khoản chứng khoán cho khách hàng nước ngoài. Ứng dụng sử dụng OCR (Tesseract) để đọc thông tin từ ảnh chụp Passport và Visa, sau đó tự động điền vào bộ hợp đồng `.docx` và hỗ trợ in ấn trực tiếp.

---

## Mục lục

- [Tính năng](#tính-năng)
- [Kiến trúc dự án](#kiến-trúc-dự-án)
- [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)
- [Cài đặt & Chạy (Development)](#cài-đặt--chạy-development)
- [Quy trình sử dụng](#quy-trình-sử-dụng)
- [Cấu trúc thư mục chi tiết](#cấu-trúc-thư-mục-chi-tiết)
- [Template hợp đồng](#template-hợp-đồng)
- [Build & Đóng gói (Production)](#build--đóng-gói-production)
- [Tùy chỉnh & Mở rộng](#tùy-chỉnh--mở-rộng)
- [Troubleshooting](#troubleshooting)

---

## Tính năng

| Tính năng | Mô tả |
|-----------|-------|
| **OCR Passport** | Đọc MRZ (Machine Readable Zone) từ hộ chiếu Trung Quốc, Đài Loan, Hồng Kông, Singapore và các loại khác. Tự động trích xuất: Họ tên, Số Passport, Ngày sinh, Quốc tịch, Giới tính, Ngày hết hạn, Nơi sinh, Nơi cấp. |
| **OCR Visa** | Đọc E-visa điện tử và Visa dán (Sticker Visa) Việt Nam. Trích xuất: Số visa, Ngày cấp/hết hạn, Nơi cấp. |
| **MRZ Checksum** | Xác thực dữ liệu bằng ICAO 9303 check digit. Auto-fix lỗi OCR phổ biến (O↔0, I↔1, S↔5...). |
| **Multi-pass OCR** | 4 biến thể tiền xử lý ảnh (standard, high-contrast, extra-sharp, adaptive threshold) → chọn kết quả tốt nhất. |
| **Image Quality Check** | Cảnh báo ảnh mờ, quá tối, quá sáng, hoặc độ phân giải thấp trước khi OCR. |
| **Fuzzy Place Matching** | Sửa lỗi OCR cho tên địa danh (ví dụ: "BEJING" → "BEIJING") dựa trên từ điển 100+ địa danh TQ, TW, VN. |
| **Confidence Scoring** | Điểm tin cậy (0-100%) cho từng trường dữ liệu, highlight màu trên UI: 🟢 ≥90%, 🟡 50-89%, 🔴 <50%. |
| **Auto-fill Form** | 20 trường dữ liệu tự động điền từ OCR, người dùng chỉnh sửa trước khi xuất. |
| **Document Generation** | Thay thế `{{PLACEHOLDER}}` trong template `.docx`, giữ nguyên định dạng gốc. |
| **Batch Generate** | Tạo nhiều hợp đồng cùng lúc từ danh sách template (BIDV, CSI). |
| **Print Service** | In trực tiếp qua Windows COM (pywin32), chọn máy in, hỗ trợ in hàng loạt. |
| **User Corrections** | Lưu các chỉnh sửa của người dùng vào `data/ocr_corrections.json` để cải thiện kết quả lần sau. |

---

## Kiến trúc dự án

```
CONTRACTS/
├── main.py                     # Entry point
├── app/
│   ├── models/
│   │   └── client_data.py      # ClientData dataclass (20 fields + placeholder mapping)
│   ├── services/
│   │   ├── ocr_service.py      # OCR engine (Tesseract + MRZ parsing + visa extraction)
│   │   ├── document_service.py # Template loading + {{PLACEHOLDER}} replacement
│   │   ├── print_service.py    # Windows COM printing (pywin32)
│   │   ├── correction_store.py # Persistent user correction learning
│   │   ├── vote_engine.py      # Multi-pass OCR result voting/merging
│   │   └── roi_config.py       # Region-of-Interest configuration for OCR zones
│   ├── ui/
│   │   ├── main_window.py      # PySide6 wizard (3 panels)
│   │   ├── upload_panel.py     # Panel 1: Upload + OCR
│   │   ├── form_panel.py       # Panel 2: Edit 20 fields
│   │   ├── generate_panel.py   # Panel 3: Generate + Print
│   │   ├── form_mapper.py      # OCR field → form field mapping
│   │   ├── style.qss           # Qt stylesheet (dark theme)
│   │   └── widgets/            # Custom UI widgets (SmartLineEdit, etc.)
│   └── utils/
│       └── __init__.py         # resource_path() for PyInstaller compatibility
├── templates/
│   ├── bidv/                   # BIDV bank contract templates (.docx)
│   └── csi/                    # CSI securities templates (.docx)
├── data/
│   ├── ocr_corrections.json    # User correction database
│   └── benchmark_report.json   # OCR benchmark results
├── scripts/                    # Development/test scripts
├── resources/
│   ├── samples/                # Sample images for testing
│   └── tesseract/              # Tesseract OCR data files
├── contracts.spec              # PyInstaller build spec
└── installer.iss               # Inno Setup installer script
```

---

## Yêu cầu hệ thống

| Thành phần | Yêu cầu |
|------------|----------|
| **OS** | Windows 10 / 11 (64-bit) |
| **Python** | 3.10+ |
| **Tesseract OCR** | 5.x ([Download](https://github.com/UB-Mannheim/tesseract/wiki)) |
| **RAM** | ≥ 4 GB |
| **Disk** | ≈ 500 MB (bao gồm venv + Tesseract) |

---

## Cài đặt & Chạy (Development)

### 1. Clone repository

```bash
git clone https://github.com/<your-username>/CONTRACTS.git
cd CONTRACTS
```

### 2. Tạo virtual environment

```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

**Danh sách thư viện chính:**

| Package | Chức năng |
|---------|-----------|
| `PySide6` | GUI framework (Qt6) |
| `pytesseract` | Python binding cho Tesseract OCR |
| `opencv-python-headless` | Tiền xử lý ảnh (deskew, threshold) |
| `python-docx` | Đọc/ghi file `.docx` |
| `Pillow` | Xử lý ảnh (resize, sharpen, contrast) |
| `numpy` | Hỗ trợ tính toán cho OpenCV |
| `pywin32` | In ấn qua Windows COM |
| `lxml` | XML parsing cho python-docx |

### 4. Cài đặt Tesseract OCR

1. Tải Tesseract từ: https://github.com/UB-Mannheim/tesseract/wiki
2. Cài đặt vào đường dẫn mặc định: `C:\Program Files\Tesseract-OCR\`
3. Đảm bảo file `eng.traineddata` có trong thư mục `tessdata/`

> **Lưu ý:** Ứng dụng tự động tìm Tesseract tại các đường dẫn phổ biến trên Windows. Nếu cài ở vị trí khác, bạn có thể truyền đường dẫn khi khởi tạo `OCRService(tesseract_cmd="...")`.

### 5. Chạy ứng dụng

```bash
python main.py
```

---

## Quy trình sử dụng

Ứng dụng hoạt động theo mô hình **3 bước (Wizard)**:

### Bước 1: Upload ảnh
- Kéo thả hoặc chọn ảnh chụp **Passport** (bắt buộc) và **Visa** (tùy chọn)
- Ứng dụng tự nhận diện loại tài liệu (CN/TW/HK/SG passport, E-visa, Sticker visa)
- OCR chạy tự động với multi-pass preprocessing

### Bước 2: Kiểm tra & Chỉnh sửa
- 20 trường dữ liệu được tự động điền từ kết quả OCR
- Mỗi trường hiển thị **điểm tin cậy** bằng màu sắc
- Người dùng kiểm tra và chỉnh sửa nếu cần
- Các chỉnh sửa được lưu lại để cải thiện OCR cho lần sau

### Bước 3: Tạo hợp đồng & In
- Chọn các template cần tạo (BIDV, CSI)
- Bấm **Tạo hợp đồng** → Hệ thống thay thế `{{PLACEHOLDER}}` bằng dữ liệu
- File `.docx` được lưu vào `contracts_output/<TÊN_KHÁCH>/`
- Hỗ trợ in trực tiếp từ ứng dụng

---

## Cấu trúc thư mục chi tiết

### `app/services/ocr_service.py` — OCR Engine
File lõi (~3000 dòng) xử lý toàn bộ logic OCR:

- **`classify_document()`** — Phân loại tài liệu (Passport CN/TW/HK/SG, E-visa, Sticker visa)
- **`_preprocess_image()`** — Pipeline tiền xử lý: EXIF → Resize → Grayscale → Deskew → Sharpen → Contrast
- **`_parse_mrz()`** — Parse MRZ theo chuẩn ICAO TD3 (44 ký tự × 2 dòng)
- **`_mrz_check_digit()`** — Tính và xác thực ICAO 9303 check digit
- **`_fix_field_by_checksum()`** — Auto-fix lỗi OCR bằng depth-1 substitution
- **`_ocr_mrz_multipass()`** — 4 biến thể ảnh → chọn kết quả MRZ tốt nhất
- **`parse_passport()`** — Trích xuất toàn bộ thông tin passport
- **`parse_visa()`** — Trích xuất thông tin visa (E-visa + Sticker)
- **`fuzzy_match_place()`** — Fuzzy matching tên địa danh với từ điển

### `app/models/client_data.py` — Data Model
Dataclass `ClientData` chứa 20+ trường:
- **Passport fields:** `full_name`, `date_of_birth`, `place_of_birth`, `nationality`, `sex`, `passport_no`, `passport_issue_date`, `passport_expiry_date`, `passport_issue_place`
- **Visa fields:** `visa_no`, `visa_issue_date`, `visa_expiry_date`, `visa_issue_place`
- **Contact fields:** `phone`, `email`, `contact_address`, `permanent_address`
- **Business fields:** `trading_code`, `matrix_card`, `ctv`, `bank_name`
- **`PLACEHOLDER_MAP`** — Ánh xạ tên placeholder `{{KEY}}` → attribute name
- **`to_placeholder_dict()`** — Xuất dict cho DocumentService
- **`from_ocr_result()`** — Factory method từ kết quả OCR

### `app/services/document_service.py` — Document Generation
- Quét thư mục `templates/` → liệt kê tất cả `.docx`
- Thay thế `{{PLACEHOLDER}}` trong paragraphs, tables, headers, footers
- Giữ nguyên định dạng (font, size, color, bold/italic)
- Tự động strip mail merge data source connection (tránh popup SQL khi mở file)

### `app/ui/` — Giao diện PySide6
- **`main_window.py`** — Cửa sổ chính dạng Wizard (3 panels + step bar + navigation)
- **`upload_panel.py`** — Drag & drop ảnh, hiển thị preview, chạy OCR
- **`form_panel.py`** — Form 20 trường, color-coded confidence, inline editing
- **`generate_panel.py`** — Checklist template, batch generate, print controls
- **`style.qss`** — Stylesheet (dark theme, ~500 dòng)

---

## Template hợp đồng

Templates nằm trong `templates/bidv/` và `templates/csi/`, sử dụng placeholder theo cú pháp:

```
{{FULL_NAME}}         → Họ tên đầy đủ (Latin, uppercase)
{{PASSPORT_NO}}       → Số hộ chiếu
{{DATE_OF_BIRTH}}     → Ngày sinh (DD/MM/YYYY)
{{NATIONALITY}}       → Quốc tịch
{{SEX}}               → Giới tính (Nam / Nữ)
{{PASSPORT_ISSUE_DATE}}   → Ngày cấp hộ chiếu
{{PASSPORT_EXPIRY_DATE}}  → Ngày hết hạn hộ chiếu
{{PASSPORT_ISSUE_PLACE}}  → Nơi cấp hộ chiếu
{{PLACE_OF_BIRTH}}    → Nơi sinh
{{VISA_NO}}           → Số visa
{{VISA_ISSUE_DATE}}   → Ngày cấp visa
{{VISA_EXPIRY_DATE}}  → Ngày hết hạn visa
{{VISA_ISSUE_PLACE}}  → Nơi cấp visa
{{PHONE}}             → Số điện thoại
{{EMAIL}}             → Email
{{CONTACT_ADDRESS}}   → Địa chỉ liên hệ tại VN
{{PERMANENT_ADDRESS}} → Địa chỉ thường trú
{{TRADING_CODE}}      → Mã số giao dịch (MSGD)
{{MATRIX_CARD}}       → Thẻ ma trận
{{CTV}}               → Cộng tác viên giới thiệu
{{BANK_NAME}}         → Tên ngân hàng
{{TODAY_DATE}}        → Ngày hiện tại (DD/MM/YYYY)
{{TODAY_DATE_VN}}     → Ngày hiện tại (dạng "ngày DD tháng MM năm YYYY")
```

### Tạo template mới

1. Tạo file `.docx` với nội dung hợp đồng
2. Đặt `{{PLACEHOLDER}}` tại vị trí cần điền dữ liệu
3. Lưu vào `templates/bidv/` hoặc `templates/csi/`
4. Ứng dụng tự động nhận diện template mới khi khởi động

> **Lưu ý:** Placeholder phải nằm trong cùng một paragraph. Nếu Word tự chia text thành nhiều `run`, ứng dụng sẽ tự động merge để thay thế đúng.

---

## Build & Đóng gói (Production)

### PyInstaller

```bash
pip install pyinstaller
pyinstaller contracts.spec
```

File `.spec` đã được cấu hình để:
- Bundle `templates/` (BIDV + CSI docx templates)
- Bundle Tesseract OCR engine + `tessdata/`
- Bundle `resources/` (app icon, samples)
- Chế độ `--onedir` (khởi động nhanh) + `--noconsole`

Output: `dist/contracts/contracts.exe`

### Inno Setup Installer

1. Cài đặt [Inno Setup](https://jrsoftware.org/isinfo.php)
2. Mở `installer.iss` trong Inno Setup Compiler
3. Bấm **Compile** → tạo file `installer_output/ContractsSetup.exe`

Installer sẽ:
- Cài ứng dụng vào `C:\Program Files\CSI\CONTRACTS`
- Tạo shortcut Start Menu
- Đăng ký uninstaller

---

## Tùy chỉnh & Mở rộng

### Thêm loại passport mới
1. Thêm entry trong `DocType` enum (`ocr_service.py`)
2. Thêm logic phân loại trong `classify_document()`
3. Tạo hàm `_extract_<country>_passport()` trong `OCRService`
4. Thêm địa danh vào `KNOWN_PLACES_<XX>`

### Thêm loại visa mới
1. Thêm entry trong `DocType` enum
2. Cập nhật `classify_document()` với pattern text mới
3. Tạo hàm extraction trong `_extract_<type>_visa()`

### Thêm trường dữ liệu mới
1. Thêm attribute vào `ClientData` dataclass
2. Thêm mapping vào `PLACEHOLDER_MAP`
3. Thêm widget vào `FormPanel` (trong `form_panel.py`)
4. Sử dụng `{{NEW_FIELD}}` trong template `.docx`

### Thêm nhà cung cấp template mới
1. Tạo thư mục `templates/<tên_nhà_cung_cấp>/`
2. Đặt các file `.docx` (có `{{PLACEHOLDER}}`) vào thư mục
3. Cập nhật `DocumentService._scan_templates()` để quét thư mục mới

---

## Troubleshooting

| Vấn đề | Giải pháp |
|--------|-----------|
| `ModuleNotFoundError: No module named 'PIL'` | `pip install Pillow` |
| `TesseractNotFoundError` | Cài Tesseract OCR và đảm bảo nó có trong PATH hoặc đường dẫn mặc định |
| OCR kết quả sai nhiều | Kiểm tra chất lượng ảnh (blur score, brightness). Ảnh nên rõ nét, đủ sáng, ≥1200px chiều rộng |
| Template không hiện trong danh sách | Đảm bảo file `.docx` nằm trong `templates/bidv/` hoặc `templates/csi/`, không bắt đầu bằng `~$` |
| Placeholder không được thay thế | Kiểm tra cú pháp `{{KEY}}` trong template. Thử xóa và gõ lại placeholder (Word có thể chia thành nhiều `run`) |
| In bị lỗi | Đảm bảo máy in mặc định đã được thiết lập trong Windows. Ứng dụng sử dụng `pywin32` COM |
| `pywin32` import error trên máy mới | Chạy `python Scripts\pywin32_postinstall.py -install` trong venv |

---

## Scripts phát triển

Thư mục `scripts/` chứa các công cụ hỗ trợ phát triển:

| Script | Mô tả |
|--------|-------|
| `ocr_benchmark.py` | Benchmark OCR accuracy trên bộ test (passport + visa) |
| `test_checksum.py` | Unit test cho MRZ checksum + confidence scoring |
| `test_classification.py` | Test phân loại document type |
| `test_all_12.py` | End-to-end test trên 12 document images |
| `calibrate_roi.py` | Calibrate ROI zones cho OCR |
| `scan_all_templates.py` | Quét và liệt kê placeholder trong tất cả templates |
| `inspect_templates.py` | Inspect cấu trúc docx template |

---

## License

MIT License — Xem file `LICENSE` để biết thêm chi tiết.
