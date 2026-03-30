"""Scan all CSI template placeholders."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates", "csi")
import re

for fname in sorted(os.listdir(TEMPLATE_DIR)):
    if not fname.endswith(".docx"):
        continue
    path = os.path.join(TEMPLATE_DIR, fname)
    doc = Document(path)
    
    placeholders = set()
    
    # Paragraphs
    for p in doc.paragraphs:
        text = p.text
        found = re.findall(r'\{\{(\w+)\}\}', text)
        placeholders.update(found)
    
    # Tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    text = p.text
                    found = re.findall(r'\{\{(\w+)\}\}', text)
                    placeholders.update(found)
    
    # Headers/footers
    for section in doc.sections:
        for header in [section.header, section.first_page_header]:
            if header and header.is_linked_to_previous is False:
                for p in header.paragraphs:
                    found = re.findall(r'\{\{(\w+)\}\}', p.text)
                    placeholders.update(found)
        for footer in [section.footer, section.first_page_footer]:
            if footer and footer.is_linked_to_previous is False:
                for p in footer.paragraphs:
                    found = re.findall(r'\{\{(\w+)\}\}', p.text)
                    placeholders.update(found)
    
    print(f"\n=== {fname} ===")
    print(f"  Placeholders ({len(placeholders)}):")
    for ph in sorted(placeholders):
        print(f"    {{{{ {ph} }}}}")
