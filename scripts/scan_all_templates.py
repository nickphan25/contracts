"""Scan ALL template placeholders (both CSI and BIDV)."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "..", "templates")

for category in ["csi", "bidv"]:
    cat_dir = os.path.join(TEMPLATE_ROOT, category)
    if not os.path.isdir(cat_dir):
        continue
    for fname in sorted(os.listdir(cat_dir)):
        if not fname.endswith(".docx"):
            continue
        path = os.path.join(cat_dir, fname)
        doc = Document(path)

        print(f"\n{'='*70}")
        print(f"  [{category.upper()}] {fname}")
        print(f"{'='*70}")

        # Collect text with placeholders
        for p in doc.paragraphs:
            if re.search(r'\{\{.+?\}\}', p.text):
                print(f"  P: {p.text.strip()!r}")

        for ti, table in enumerate(doc.tables):
            for ri, row in enumerate(table.rows):
                for ci, cell in enumerate(row.cells):
                    for p in cell.paragraphs:
                        if re.search(r'\{\{.+?\}\}', p.text):
                            print(f"  T{ti}R{ri}C{ci}: {p.text.strip()!r}")

        for section in doc.sections:
            for part_name, part in [("Header", section.header), ("Footer", section.footer)]:
                if part and not part.is_linked_to_previous:
                    for p in part.paragraphs:
                        if re.search(r'\{\{.+?\}\}', p.text):
                            print(f"  {part_name}: {p.text.strip()!r}")
