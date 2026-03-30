"""
Convert .doc files to .docx using win32com (requires Microsoft Word).

Usage:
    python scripts/convert_doc.py
"""
import os
import sys
import win32com.client


PAPERWORK_DIR = r"C:\Users\WE\Desktop\PAPERWORK"

# Files to convert
DOC_FILES = [
    os.path.join(PAPERWORK_DIR, "HĐ BIDV", "Song ngu.BM07. Dang ky thay doi cham dut su dung dich vu security.doc"),
    os.path.join(PAPERWORK_DIR, "HĐ BIDV", "UYQUYEN2TO.doc"),
]


def convert_doc_to_docx(doc_path: str, docx_path: str | None = None) -> str:
    """
    Convert a .doc file to .docx using Word COM automation.

    Args:
        doc_path: Path to source .doc file
        docx_path: Optional output path. If None, replaces .doc with .docx

    Returns:
        Path to the created .docx file
    """
    if docx_path is None:
        docx_path = doc_path.rsplit(".", 1)[0] + ".docx"

    doc_path = os.path.abspath(doc_path)
    docx_path = os.path.abspath(docx_path)

    print(f"  Converting: {os.path.basename(doc_path)}")
    print(f"  Output:     {os.path.basename(docx_path)}")

    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    try:
        doc = word.Documents.Open(doc_path)
        # 16 = wdFormatDocumentDefault (.docx)
        doc.SaveAs2(docx_path, FileFormat=16)
        doc.Close()
        print(f"  ✅ Success!")
    except Exception as e:
        print(f"  ❌ Failed: {e}")
        raise
    finally:
        word.Quit()

    return docx_path


def main():
    print("=" * 60)
    print("Converting .doc → .docx")
    print("=" * 60)

    for doc_file in DOC_FILES:
        if not os.path.exists(doc_file):
            print(f"\n⚠ File not found: {doc_file}")
            continue

        print(f"\n{'─'*60}")
        try:
            result = convert_doc_to_docx(doc_file)
            print(f"  Created: {result}")
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\n{'='*60}")
    print("Done!")


if __name__ == "__main__":
    main()
