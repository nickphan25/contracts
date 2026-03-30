"""
Insert {{PLACEHOLDER}} tags into two CSI templates by replacing hardcoded data values
with placeholder text, working at the run level to preserve formatting.

Template 1: HĐ mở TK CSI — data in Table 1 cells (runs contain label + value)
Template 2: VSD_UQ trading code — data in paragraphs
"""
import sys, os, re, shutil
sys.path.insert(0, '.')
os.environ['PYTHONUTF8'] = '1'
from docx import Document

def replace_in_runs(paragraph, old_value, new_value):
    """Replace old_value with new_value in paragraph runs, preserving formatting."""
    replaced = False
    for run in paragraph.runs:
        if old_value in run.text:
            run.text = run.text.replace(old_value, new_value)
            replaced = True
    return replaced

def replace_in_paragraph_text(paragraph, old_value, new_value):
    """Replace across runs if split — rebuild first run with full text."""
    full = paragraph.text
    if old_value not in full:
        return False
    
    # Try run-level first
    if replace_in_runs(paragraph, old_value, new_value):
        return True
    
    # Split across runs — combine and replace
    combined = "".join(run.text for run in paragraph.runs)
    if old_value in combined:
        new_text = combined.replace(old_value, new_value)
        if paragraph.runs:
            paragraph.runs[0].text = new_text
            for run in paragraph.runs[1:]:
                run.text = ""
            return True
    return False


# =============================================================================
# Template 1: HĐ mở TK CSI
# =============================================================================
src1 = r"templates\csi\01. HĐ mở tài khoản chứng khoán song ngữ việt - trung_sửa logo_12.12.2024_CÁ NHÂN.docx"

# Backup
shutil.copy2(src1, src1 + ".bak")
doc1 = Document(src1)

# Data is in Table 1 (index 1), 18 rows x 2 cols
# The last run in each data cell contains the actual value
table1 = doc1.tables[1]
count = 0

# Mapping: (row, col, old_value, placeholder)
t1_replacements = [
    # Row 0: Name + Sex
    (0, 0, "LU, DI", "{{FULL_NAME}}"),
    (0, 1, "Nam", "{{SEX}}"),
    # Row 1: DOB + Nationality
    (1, 0, "06/01/1979", "{{DATE_OF_BIRTH}}"),
    (1, 1, "BEL", "{{NATIONALITY}}"),
    # Row 3: Passport number (spans both cols, same merged cell)
    (3, 0, "GA9293995", "{{PASSPORT_NO}}"),
    # Row 4: Issue date + Issue place
    (4, 0, "24/03/2023", "{{PASSPORT_ISSUE_DATE}}"),
    (4, 1, "MOUSCRON, BEL", "{{PASSPORT_ISSUE_PLACE}}"),
    # Row 5: Permanent address (both cols are same merged)
    (5, 0, "Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium", "{{PERMANENT_ADDRESS}}"),
    # Row 6: Contact address
    (6, 0, "Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium", "{{CONTACT_ADDRESS}}"),
    # Row 7: Phone + Email
    (7, 0, "+32475230668", "{{PHONE}}"),
    (7, 1, "di.lu@ubsupplychain.com", "{{EMAIL}}"),
]

for row_idx, col_idx, old_val, placeholder in t1_replacements:
    cell = table1.rows[row_idx].cells[col_idx]
    for para in cell.paragraphs:
        if replace_in_paragraph_text(para, old_val, placeholder):
            count += 1
            print(f"  ✅ T1 R{row_idx}C{col_idx}: '{old_val}' → {placeholder}")
            break
    else:
        print(f"  ❌ T1 R{row_idx}C{col_idx}: '{old_val}' NOT FOUND")

# Also handle Row 3 Col 1 (merged cell has duplicate passport_no)
cell_3_1 = table1.rows[3].cells[1]
for para in cell_3_1.paragraphs:
    if replace_in_paragraph_text(para, "GA9293995", "{{PASSPORT_NO}}"):
        count += 1
        print(f"  ✅ T1 R3C1 (merged): 'GA9293995' → {{{{PASSPORT_NO}}}}")
        break

# Handle Row 5 Col 1 (merged permanent address)
cell_5_1 = table1.rows[5].cells[1]
for para in cell_5_1.paragraphs:
    if replace_in_paragraph_text(para, "Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium", "{{PERMANENT_ADDRESS}}"):
        count += 1
        print(f"  ✅ T1 R5C1 (merged): address → {{{{PERMANENT_ADDRESS}}}}")
        break

# Handle Row 6 Col 1 (merged contact address)
cell_6_1 = table1.rows[6].cells[1]
for para in cell_6_1.paragraphs:
    if replace_in_paragraph_text(para, "Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium", "{{CONTACT_ADDRESS}}"):
        count += 1
        print(f"  ✅ T1 R6C1 (merged): address → {{{{CONTACT_ADDRESS}}}}")
        break

# Handle Row 8 col 0 and col 1 (merged tax number - leave as is, just mention)
# Tax number N/A — not a placeholder we need

doc1.save(src1)
print(f"\nTemplate 1: {count} replacements saved.\n")


# =============================================================================
# Template 2: VSD_UQ xin cap trading code
# =============================================================================
src2 = r"templates\csi\5.VSD_UQ xin cap trading code new 17052019_in 1 mặt.docx"

# Backup
shutil.copy2(src2, src2 + ".bak")
doc2 = Document(src2)

count2 = 0

# P005: TÊN NHÀ ĐẦU TƯ: LU, DI
# P007: CMND/Hộ chiếu số/Giấy CN ĐKKD: GA9293995     cấp bởi:MOUSCRON, BEL          ngày:  24/03/2023
# P008: Quốc tịch: BEL
# P010: Địa chỉ:Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium

t2_replacements = [
    (5, "LU, DI", "{{FULL_NAME}}"),
    (7, "GA9293995", "{{PASSPORT_NO}}"),
    (7, "MOUSCRON, BEL", "{{PASSPORT_ISSUE_PLACE}}"),
    (7, "24/03/2023", "{{PASSPORT_ISSUE_DATE}}"),
    (8, "BEL", "{{NATIONALITY}}"),
    (10, "Rue de l'aeropostale 11bis, 4460 Grace-Hollogne, Belgium", "{{PERMANENT_ADDRESS}}"),
]

for para_idx, old_val, placeholder in t2_replacements:
    para = doc2.paragraphs[para_idx]
    if replace_in_paragraph_text(para, old_val, placeholder):
        count2 += 1
        print(f"  ✅ T2 P{para_idx:03d}: '{old_val}' → {placeholder}")
    else:
        # Try all paragraphs as index might shift
        found = False
        for i, p in enumerate(doc2.paragraphs):
            if old_val in p.text:
                if replace_in_paragraph_text(p, old_val, placeholder):
                    count2 += 1
                    print(f"  ✅ T2 P{i:03d} (found by search): '{old_val}' → {placeholder}")
                    found = True
                    break
        if not found:
            print(f"  ❌ T2 P{para_idx:03d}: '{old_val}' NOT FOUND")

doc2.save(src2)
print(f"\nTemplate 2: {count2} replacements saved.\n")

# =============================================================================
# Verify
# =============================================================================
print("=" * 60)
print("VERIFICATION: Scanning for {{PLACEHOLDER}} tags")
print("=" * 60)

for name, path in [("Template 1 (HĐ mở TK CSI)", src1), ("Template 2 (VSD_UQ)", src2)]:
    doc = Document(path)
    pat = re.compile(r'\{\{(\w+)\}\}')
    all_text = []
    for p in doc.paragraphs:
        all_text.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    all_text.append(p.text)
    full = " ".join(all_text)
    found = pat.findall(full)
    print(f"\n{name}:")
    if found:
        for ph in sorted(set(found)):
            c = found.count(ph)
            print(f"  {{{{{ph}}}}} x{c}")
    else:
        print("  ❌ NO PLACEHOLDERS FOUND")
