"""Dump paragraphs and table cells from the two CSI templates to identify placeholder positions."""
import sys
sys.path.insert(0, '.')
from docx import Document

files = [
    r"templates\csi\01. HĐ mở tài khoản chứng khoán song ngữ việt - trung_sửa logo_12.12.2024_CÁ NHÂN.docx",
    r"templates\csi\5.VSD_UQ xin cap trading code new 17052019_in 1 mặt.docx",
]

for fpath in files:
    print("=" * 80)
    print(f"FILE: {fpath}")
    print("=" * 80)
    doc = Document(fpath)
    
    print("\n--- PARAGRAPHS ---")
    for i, p in enumerate(doc.paragraphs):
        text = p.text.strip()
        if text:
            # Show run-level detail for paragraphs with data fields
            runs_detail = " | ".join([f"R{j}:'{r.text}'" for j, r in enumerate(p.runs) if r.text])
            print(f"  P{i:03d}: {text[:120]}")
            if any(kw in text for kw in ['LU', 'GA92', '06/01', 'BEL', 'Rue', 'MOUSC', '32475', 'di.lu', 'Nam', 'ngày']):
                print(f"        RUNS: {runs_detail[:200]}")
    
    print("\n--- TABLES ---")
    for ti, table in enumerate(doc.tables):
        print(f"\n  Table {ti}: {len(table.rows)} rows x {len(table.columns)} cols")
        for ri, row in enumerate(table.rows):
            for ci, cell in enumerate(row.cells):
                text = cell.text.strip()
                if text:
                    # Show paragraph runs inside cells
                    for pi, p in enumerate(cell.paragraphs):
                        pt = p.text.strip()
                        if pt:
                            runs = " | ".join([f"R{j}:'{r.text}'" for j, r in enumerate(p.runs) if r.text])
                            print(f"    T{ti}R{ri}C{ci}P{pi}: {pt[:120]}")
                            if any(kw in pt for kw in ['LU', 'GA92', '06/01', 'BEL', 'Rue', 'MOUSC', '32475', 'di.lu', 'Nam', 'N/A']):
                                print(f"              RUNS: {runs[:200]}")
    print()
