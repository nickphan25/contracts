"""Show paragraphs containing date placeholders to understand context."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates", "csi")

for fname in sorted(os.listdir(TEMPLATE_DIR)):
    if not fname.endswith(".docx"):
        continue
    path = os.path.join(TEMPLATE_DIR, fname)
    doc = Document(path)
    
    print(f"\n{'='*70}")
    print(f"  {fname}")
    print(f"{'='*70}")
    
    # Paragraphs
    for p in doc.paragraphs:
        if re.search(r'\{\{.+?\}\}', p.text):
            print(f"  P: {p.text.strip()!r}")
    
    # Tables
    for ti, table in enumerate(doc.tables):
        for ri, row in enumerate(table.rows):
            for ci, cell in enumerate(row.cells):
                for p in cell.paragraphs:
                    if re.search(r'\{\{.+?\}\}', p.text):
                        print(f"  T{ti}R{ri}C{ci}: {p.text.strip()!r}")
