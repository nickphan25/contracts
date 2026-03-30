"""
Fix all template .docx files:
1. Replace hardcoded issue_place (SHANGHAI/ZHEJIANG + {{NATIONALITY}}) → {{PASSPORT_ISSUE_PLACE}}
2. Add missing placeholders where needed
"""
import sys, os, re, copy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "..", "templates")


def replace_in_paragraph(paragraph, old_text, new_text):
    """Replace text in a paragraph while preserving formatting."""
    full_text = paragraph.text
    if old_text not in full_text:
        return False
    
    # Try run-level replacement first
    for run in paragraph.runs:
        if old_text in run.text:
            run.text = run.text.replace(old_text, new_text)
            return True
    
    # If split across runs, rebuild
    new_full = full_text.replace(old_text, new_text)
    if len(paragraph.runs) > 0:
        # Keep first run's formatting, clear the rest
        first_run = paragraph.runs[0]
        first_run.text = new_full
        for run in paragraph.runs[1:]:
            run.text = ""
        return True
    return False


def replace_in_cell(cell, old_text, new_text):
    """Replace text in a table cell."""
    count = 0
    for paragraph in cell.paragraphs:
        if replace_in_paragraph(paragraph, old_text, new_text):
            count += 1
    return count


def replace_in_doc(doc, old_text, new_text):
    """Replace text throughout entire document."""
    count = 0
    for p in doc.paragraphs:
        if replace_in_paragraph(p, old_text, new_text):
            count += 1
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                count += replace_in_cell(cell, old_text, new_text)
    return count


def add_paragraph_after(doc, search_text, new_text):
    """Add a new paragraph right after the paragraph containing search_text."""
    for i, p in enumerate(doc.paragraphs):
        if search_text in p.text:
            # Insert after this paragraph
            new_p = copy.deepcopy(p._element)
            # Clear runs and set new text
            from docx.oxml.ns import qn
            for r in new_p.findall(qn('w:r')):
                new_p.remove(r)
            run = copy.deepcopy(p.runs[0]._element) if p.runs else None
            if run is not None:
                for t in run.findall(qn('w:t')):
                    run.remove(t)
                t_elem = run.makeelement(qn('w:t'), {})
                t_elem.text = new_text
                run.append(t_elem)
                new_p.append(run)
            else:
                from lxml import etree
                run = new_p.makeelement(qn('w:r'), {})
                t_elem = run.makeelement(qn('w:t'), {})
                t_elem.text = new_text
                run.append(t_elem)
                new_p.append(run)
            p._element.addnext(new_p)
            return True
    return False


def add_text_to_cell_row(table, row_idx, col_idx, text):
    """Set text in a specific table cell."""
    try:
        cell = table.rows[row_idx].cells[col_idx]
        if cell.paragraphs:
            cell.paragraphs[0].text = text
        return True
    except (IndexError, AttributeError):
        return False


def process_template(filepath, fixes, label):
    """Apply fixes to a template file."""
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    
    doc = Document(filepath)
    changes = 0
    
    for fix_type, *args in fixes:
        if fix_type == "replace":
            old_text, new_text = args
            n = replace_in_doc(doc, old_text, new_text)
            if n > 0:
                print(f"  ✓ Replaced '{old_text}' → '{new_text}' ({n} occurrences)")
                changes += n
            else:
                print(f"  ⚠ NOT FOUND: '{old_text}'")
        
        elif fix_type == "add_para_after":
            search_text, new_text = args
            if add_paragraph_after(doc, search_text, new_text):
                print(f"  ✓ Added paragraph after '{search_text[:40]}...'")
                changes += 1
            else:
                print(f"  ⚠ Insert point not found: '{search_text[:40]}...'")
    
    if changes > 0:
        doc.save(filepath)
        print(f"  → Saved ({changes} changes)")
    else:
        print(f"  → No changes needed")
    
    return changes


def main():
    total = 0
    
    # ── CSI Templates ──
    csi_dir = os.path.join(TEMPLATE_ROOT, "csi")
    
    # 4. BB giao nhận: hardcoded issue_place + missing placeholders
    total += process_template(
        os.path.join(csi_dir, "4.CSI_BB giao nhận thẻ ma trận.docx"),
        [
            ("replace", "SHANGHAI, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[CSI] 4. BB giao nhận thẻ ma trận"
    )
    
    # 6. GIẤY ĐĂNG KÝ MSGD: hardcoded issue_place + missing SEX, PLACE_OF_BIRTH
    total += process_template(
        os.path.join(csi_dir, "6.VSD_GIẤY ĐĂNG KÝ MÃ SỐ GIAO DỊCH CHỨNG KHOÁN (cá nhân) new 2021_in 1 mặt.docx"),
        [
            ("replace", "ZHEJIANG, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[CSI] 6. GIẤY ĐĂNG KÝ MSGD"
    )
    
    # 9. GIẤY XÁC NHẬN CTV: hardcoded issue_place
    total += process_template(
        os.path.join(csi_dir, "9. GIẤY XÁC NHẬN CTV NEW.docx"),
        [
            ("replace", "SHANGHAI, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[CSI] 9. GIẤY XÁC NHẬN CTV"
    )
    
    # ── BIDV Templates ──
    bidv_dir = os.path.join(TEMPLATE_ROOT, "bidv")
    
    # BM01C: hardcoded ZHEJIANG
    total += process_template(
        os.path.join(bidv_dir, "Song ngu.BM01C Mo tai khoan cho nguoi nuoc ngoai.docx"),
        [
            ("replace", "ZHEJIANG, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[BIDV] BM01C Mở TK"
    )
    
    # BM07: hardcoded SHANGHAI + missing fields
    total += process_template(
        os.path.join(bidv_dir, "Song ngu.BM07. Dang ky thay doi cham dut su dung dich vu security.docx"),
        [
            ("replace", "SHANGHAI, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[BIDV] BM07 ĐK thay đổi"
    )
    
    # UYQUYEN1TO: hardcoded ZHEJIANG
    total += process_template(
        os.path.join(bidv_dir, "UYQUYEN1TO.docx"),
        [
            ("replace", "ZHEJIANG, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[BIDV] UYQUYEN1TO"
    )
    
    # UYQUYEN2TO: hardcoded SHANGHAI
    total += process_template(
        os.path.join(bidv_dir, "UYQUYEN2TO.docx"),
        [
            ("replace", "SHANGHAI, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[BIDV] UYQUYEN2TO"
    )
    
    # COMMITMENT: hardcoded SHANGHAI
    total += process_template(
        os.path.join(bidv_dir, "4. COMMITMENT (2 ban) (2).docx"),
        [
            ("replace", "SHANGHAI, {{NATIONALITY}}", "{{PASSPORT_ISSUE_PLACE}}"),
        ],
        "[BIDV] COMMITMENT"
    )
    
    print(f"\n{'='*60}")
    print(f"  TOTAL: {total} changes across all templates")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
