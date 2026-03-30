"""Check BB giao nhận table structure for MATRIX_CARD and TODAY_DATE insertion points."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

path = os.path.join(os.path.dirname(__file__), "..", "templates", "csi", 
                    "4.CSI_BB giao nhận thẻ ma trận.docx")
doc = Document(path)

print("=== PARAGRAPHS ===")
for i, p in enumerate(doc.paragraphs):
    if p.text.strip():
        print(f"  P{i}: {p.text.strip()!r}")

print("\n=== TABLES ===")
for ti, table in enumerate(doc.tables):
    print(f"\n  Table {ti}:")
    for ri, row in enumerate(table.rows):
        cells = [cell.text.strip()[:60] for cell in row.cells]
        # Remove duplicates from merged cells
        unique_cells = []
        for c in cells:
            if c not in unique_cells:
                unique_cells.append(c)
        print(f"    R{ri}: {unique_cells}")
