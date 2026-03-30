"""Dump both CSI templates to a text file for analysis."""
import sys, os
sys.path.insert(0, '.')
os.environ['PYTHONUTF8'] = '1'
from docx import Document

templates = [
    ("TEMPLATE 1: HĐ mở TK CSI",
     r"templates\csi\01. HĐ mở tài khoản chứng khoán song ngữ việt - trung_sửa logo_12.12.2024_CÁ NHÂN.docx"),
    ("TEMPLATE 2: VSD_UQ trading code",
     r"templates\csi\5.VSD_UQ xin cap trading code new 17052019_in 1 mặt.docx"),
]

with open("scripts/template_dump.txt", "w", encoding="utf-8") as f:
    for title, fpath in templates:
        f.write(f"\n{'='*80}\n{title}\n{'='*80}\n")
        doc = Document(fpath)
        
        f.write("\n--- PARAGRAPHS ---\n")
        for i, p in enumerate(doc.paragraphs):
            text = p.text.strip()
            if text:
                f.write(f"P{i:03d}: {text}\n")
        
        f.write("\n--- TABLES ---\n")
        for ti, table in enumerate(doc.tables):
            f.write(f"\nTable {ti}: {len(table.rows)}r x {len(table.columns)}c\n")
            for ri, row in enumerate(table.rows):
                for ci, cell in enumerate(row.cells):
                    for pi, p in enumerate(cell.paragraphs):
                        text = p.text.strip()
                        if text:
                            runs = [r.text for r in p.runs]
                            f.write(f"  T{ti}R{ri}C{ci}P{pi}: {text}\n")
                            if any(kw in text for kw in ['LU', 'GA92', '06/01', 'BEL', 'Rue', 'MOUSC', '32475', 'di.lu', 'Nam', '24/03', 'N/A']):
                                f.write(f"    RUNS: {runs}\n")
        
        f.write("\n--- HEADERS/FOOTERS ---\n")
        for si, section in enumerate(doc.sections):
            for p in section.header.paragraphs:
                if p.text.strip():
                    f.write(f"  H{si}: {p.text.strip()}\n")
            for p in section.footer.paragraphs:
                if p.text.strip():
                    f.write(f"  F{si}: {p.text.strip()}\n")

print("Done! See scripts/template_dump.txt")
