"""Detailed inspection — writes UTF-8 report to scripts/report.txt."""
import os
from docx import Document

PAPERWORK = r"C:\Users\WE\Desktop\PAPERWORK"
REPORT = os.path.join(os.path.dirname(__file__), "report.txt")

with open(REPORT, "w", encoding="utf-8") as f:
    for folder in ["HĐ BIDV", "HĐ CSI"]:
        dirpath = os.path.join(PAPERWORK, folder)
        f.write(f"\n{'#'*80}\n# {folder}\n{'#'*80}\n")

        for fname in sorted(os.listdir(dirpath)):
            fpath = os.path.join(dirpath, fname)
            if fname.endswith(".docx") and not fname.startswith("~$"):
                doc = Document(fpath)
                f.write(f"\n{'='*70}\n{fname}\nTables: {len(doc.tables)}, Paragraphs: {len(doc.paragraphs)}\n{'='*70}\n")

                # Paragraphs
                for i, p in enumerate(doc.paragraphs):
                    txt = p.text.strip()
                    if txt:
                        f.write(f"P[{i:3d}] {txt}\n")

                # Tables
                for t_idx, table in enumerate(doc.tables):
                    f.write(f"\n--- Table[{t_idx}]: {len(table.rows)}r x {len(table.columns)}c ---\n")
                    for r_idx, row in enumerate(table.rows):
                        cells = []
                        for c_idx, cell in enumerate(row.cells):
                            t = cell.text.strip().replace("\n", " | ")
                            cells.append(f"[{c_idx}]={t}")
                        f.write(f"  R[{r_idx:2d}] {' '.join(cells)}\n")

            elif fname.endswith(".doc"):
                f.write(f"\n{'='*70}\n{fname} (SKIP: .doc)\n{'='*70}\n")

print(f"Report written to: {REPORT}")
