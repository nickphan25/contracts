"""
Inspect all .docx template files — print text content and table structure.
Used to determine where to insert placeholders.

Usage:
    python scripts/inspect_templates.py
"""
import os
import sys
from docx import Document


PAPERWORK_DIR = r"C:\Users\WE\Desktop\PAPERWORK"

SUBDIRS = ["HĐ BIDV", "HĐ CSI"]


def inspect_document(filepath: str) -> None:
    """Print structured content of a single .docx file."""
    basename = os.path.basename(filepath)
    print(f"\n{'='*80}")
    print(f"FILE: {basename}")
    print(f"PATH: {filepath}")
    print(f"{'='*80}")

    try:
        doc = Document(filepath)
    except Exception as e:
        print(f"  ❌ Cannot open: {e}")
        return

    # ── Paragraphs ──
    print(f"\n  ── PARAGRAPHS ({len(doc.paragraphs)}) ──")
    for i, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if text:
            style = para.style.name if para.style else "None"
            print(f"  P[{i:3d}] [{style:20s}] {text[:120]}")

    # ── Tables ──
    print(f"\n  ── TABLES ({len(doc.tables)}) ──")
    for t_idx, table in enumerate(doc.tables):
        print(f"\n  TABLE[{t_idx}] — {len(table.rows)} rows × {len(table.columns)} cols")
        for r_idx, row in enumerate(table.rows):
            cells = []
            for c_idx, cell in enumerate(row.cells):
                text = cell.text.strip().replace("\n", " | ")
                if text:
                    cells.append(f"C[{c_idx}]={text[:60]}")
            if cells:
                print(f"    R[{r_idx:2d}] {' │ '.join(cells)}")

    # ── Headers / Footers ──
    for section in doc.sections:
        header_text = " ".join(p.text.strip() for p in section.header.paragraphs if p.text.strip())
        footer_text = " ".join(p.text.strip() for p in section.footer.paragraphs if p.text.strip())
        if header_text:
            print(f"\n  ── HEADER ── {header_text[:200]}")
        if footer_text:
            print(f"\n  ── FOOTER ── {footer_text[:200]}")


def main():
    for subdir in SUBDIRS:
        dirpath = os.path.join(PAPERWORK_DIR, subdir)
        if not os.path.isdir(dirpath):
            print(f"⚠ Directory not found: {dirpath}")
            continue

        print(f"\n\n{'#'*80}")
        print(f"# FOLDER: {subdir}")
        print(f"{'#'*80}")

        for fname in sorted(os.listdir(dirpath)):
            fpath = os.path.join(dirpath, fname)
            if fname.endswith(".docx") and not fname.startswith("~$"):
                inspect_document(fpath)
            elif fname.endswith(".doc"):
                print(f"\n  ⚠ SKIP .doc (old format): {fname}")
                print(f"    → Need win32com conversion to .docx first")


if __name__ == "__main__":
    main()
