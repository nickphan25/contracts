"""
Add missing placeholders to templates that need them.
This handles the more nuanced insertions where we need to find the right location.
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document
from copy import deepcopy
from docx.oxml.ns import qn

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "..", "templates")


def find_and_replace_cell_text(doc, search_pattern, new_content):
    """Find a cell matching pattern and replace its full text."""
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                text = cell.text
                if re.search(search_pattern, text):
                    for p in cell.paragraphs:
                        if re.search(search_pattern, p.text):
                            # Preserve formatting from first run
                            if p.runs:
                                p.runs[0].text = new_content
                                for r in p.runs[1:]:
                                    r.text = ""
                            else:
                                p.text = new_content
                            return True
    return False


def insert_paragraph_after_match(doc, search_text, new_text):
    """Insert a new paragraph after the one containing search_text."""
    body = doc.element.body
    for p_elem in body.findall(qn('w:p')):
        texts = [t.text or '' for t in p_elem.findall('.//' + qn('w:t'))]
        full = ''.join(texts)
        if search_text in full:
            # Create new paragraph element
            new_p = deepcopy(p_elem)
            # Clear all runs
            for r in list(new_p.findall(qn('w:r'))):
                new_p.remove(r)
            # Create a simple run with the new text
            r_elem = new_p.makeelement(qn('w:r'), {})
            # Copy formatting from original first run if available
            orig_runs = p_elem.findall(qn('w:r'))
            if orig_runs:
                rPr = orig_runs[0].find(qn('w:rPr'))
                if rPr is not None:
                    r_elem.append(deepcopy(rPr))
            t_elem = r_elem.makeelement(qn('w:t'), {})
            t_elem.text = new_text
            t_elem.set(qn('xml:space'), 'preserve')
            r_elem.append(t_elem)
            new_p.append(r_elem)
            p_elem.addnext(new_p)
            return True
    return False


def add_placeholder_to_table_row(doc, table_idx, row_idx, col_idx, text):
    """Add text to a specific table cell, replacing existing content."""
    try:
        cell = doc.tables[table_idx].rows[row_idx].cells[col_idx]
        if cell.paragraphs:
            p = cell.paragraphs[0]
            if p.runs:
                p.runs[0].text = text
                for r in p.runs[1:]:
                    r.text = ""
            else:
                p.text = text
        return True
    except (IndexError, AttributeError):
        return False


def process(filepath, label, actions):
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    
    doc = Document(filepath)
    changes = 0
    
    for action_type, *args in actions:
        if action_type == "insert_after":
            search, new_text = args
            if insert_paragraph_after_match(doc, search, new_text):
                print(f"  ✓ Inserted after '{search[:50]}...'")
                changes += 1
            else:
                print(f"  ⚠ Not found: '{search[:50]}...'")
        
        elif action_type == "replace_cell":
            pattern, new_text = args
            if find_and_replace_cell_text(doc, pattern, new_text):
                print(f"  ✓ Replaced cell matching '{pattern}'")
                changes += 1
            else:
                print(f"  ⚠ Cell not found: '{pattern}'")
        
        elif action_type == "table_cell":
            ti, ri, ci, text = args
            if add_placeholder_to_table_row(doc, ti, ri, ci, text):
                print(f"  ✓ Set T{ti}R{ri}C{ci} = '{text}'")
                changes += 1
            else:
                print(f"  ⚠ Cell T{ti}R{ri}C{ci} not found")

    if changes > 0:
        doc.save(filepath)
        print(f"  → Saved ({changes} changes)")
    else:
        print(f"  → No changes needed")
    return changes


def main():
    total = 0
    csi_dir = os.path.join(TEMPLATE_ROOT, "csi")
    bidv_dir = os.path.join(TEMPLATE_ROOT, "bidv")
    
    # ── CSI 4. BB giao nhận ──
    # Need: PASSPORT_ISSUE_PLACE (already done), PERMANENT_ADDRESS, MATRIX_CARD, TODAY_DATE
    # Looking at template layout from scan:
    #   P: 'Họ và tên: {{FULL_NAME}}'
    #   P: 'Số CMND/hộ chiếu: {{PASSPORT_NO}}   Ngày cấp: {{PASSPORT_ISSUE_DATE}}'
    #   P: 'Nơi cấp: {{PASSPORT_ISSUE_PLACE}}'  (already fixed)
    # Need to add after these: address line and others
    total += process(
        os.path.join(csi_dir, "4.CSI_BB giao nhận thẻ ma trận.docx"),
        "[CSI] 4. BB giao nhận - add missing fields",
        [
            # Add PERMANENT_ADDRESS after issue_place line
            ("insert_after", "{{PASSPORT_ISSUE_PLACE}}", 
             "Địa chỉ/地址: {{PERMANENT_ADDRESS}}"),
        ]
    )
    
    # ── CSI 6. GIẤY ĐĂNG KÝ ──
    # Table T0: need SEX (in row after FULL_NAME row) and PLACE_OF_BIRTH (after DOB)
    # T0R0: Họ và tên: {{FULL_NAME}} | (need Giới tính: {{SEX}} in same or adjacent cell)
    # T0R1: Ngày sinh: {{DATE_OF_BIRTH}} | (need Nơi sinh: {{PLACE_OF_BIRTH}})
    # From the scan, T0R0 has cols 0-1, T0R1 has cols 0-1
    # We need to check the actual row structure
    fname_6 = "6.VSD_GIẤY ĐĂNG KÝ MÃ SỐ GIAO DỊCH CHỨNG KHOÁN (cá nhân) new 2021_in 1 mặt.docx"
    total += process(
        os.path.join(csi_dir, fname_6),
        "[CSI] 6. GIẤY ĐĂNG KÝ - add SEX + PLACE_OF_BIRTH",
        [
            # Replace the "Giới tính: Nam" text in the cell with placeholder
            ("replace_cell", r"Gi(ớ|ới)i? t(í|i)nh", "Giới tính: {{SEX}}"),
            # Replace "Nơi sinh" cell with placeholder
            ("replace_cell", r"N(ơ|oi)i sinh", "Nơi sinh: {{PLACE_OF_BIRTH}}"),
            # Add "Địa chỉ tại nước ngoài" row (row 5 in the screenshot)
            ("replace_cell", r"(Đ|D)(ị|i)a ch(ỉ|i) t(ạ|a)i n(ướ|uo)c ngo(à|a)i", 
             "Địa chỉ tại nước ngoài: {{PERMANENT_ADDRESS}}"),
        ]
    )
    
    # ── BIDV BM07 ──
    # Has {{FULL_NAME}}, {{PASSPORT_NO}}, {{PASSPORT_ISSUE_DATE}}, {{PASSPORT_ISSUE_PLACE}} (fixed)
    # Need to add: PHONE, EMAIL, PERMANENT_ADDRESS
    # From scan, table T0 has rows:
    #   R2: Full name
    #   R3: Passport No
    #   R4: Issue date + Issue place
    # After R4, need to add phone/email/address rows
    # But these are in TABLE cells, looking at the screenshot more carefully...
    # The screenshot shows: after issue place (SHANGHAI) row, there's:
    #   "Số điện thoại/ Tel:" and "Email:" lines
    #   "Địa chỉ/ Address:" line
    # These look like they're in subsequent table rows that already exist but are empty/not mapped
    total += process(
        os.path.join(bidv_dir, "Song ngu.BM07. Dang ky thay doi cham dut su dung dich vu security.docx"),
        "[BIDV] BM07 - add PHONE, EMAIL, PERMANENT_ADDRESS",
        [
            ("replace_cell", r"(S|s)(ố|o) (đ|d)i(ệ|e)n tho(ạ|a)i", 
             "Số điện thoại/ Tel: {{PHONE}}                           Email: {{EMAIL}}"),
            ("replace_cell", r"(Đ|D)(ị|i)a ch(ỉ|i).*[Aa]ddress", 
             "Địa chỉ/ Address: {{PERMANENT_ADDRESS}}"),
        ]
    )
    
    # ── BIDV UYQUYEN1TO ──
    # Has all fields except PLACE_OF_BIRTH
    # Need to add after DOB line: Nơi sinh (Place of birth): {{PLACE_OF_BIRTH}}
    total += process(
        os.path.join(bidv_dir, "UYQUYEN1TO.docx"),
        "[BIDV] UYQUYEN1TO - add PLACE_OF_BIRTH",
        [
            ("insert_after", "Date of birth", 
             "Nơi sinh (Place of birth): {{PLACE_OF_BIRTH}}"),
        ]
    )
    
    # ── BIDV UYQUYEN2TO ──
    # Has: FULL_NAME, PASSPORT_NO, PASSPORT_ISSUE_DATE, PASSPORT_ISSUE_PLACE (fixed), NATIONALITY
    # Need: PERMANENT_ADDRESS, EMAIL
    total += process(
        os.path.join(bidv_dir, "UYQUYEN2TO.docx"),
        "[BIDV] UYQUYEN2TO - add PERMANENT_ADDRESS, EMAIL",
        [
            ("insert_after", "{{PASSPORT_ISSUE_PLACE}}", 
             "Địa chỉ (Address): {{PERMANENT_ADDRESS}}"),
            ("insert_after", "{{PERMANENT_ADDRESS}}", 
             "Email: {{EMAIL}}"),
        ]
    )
    
    print(f"\n{'='*60}")
    print(f"  TOTAL: {total} additional changes")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
