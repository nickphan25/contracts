"""Fix BB giao nhận table: MATRIX_CARD and TODAY_DATE placeholders."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from docx import Document

path = os.path.join(os.path.dirname(__file__), "..", "templates", "csi", 
                    "4.CSI_BB giao nhận thẻ ma trận.docx")
doc = Document(path)

table = doc.tables[0]

# R1C1: "Thẻ ma trận số/验证密码卡1612003361号" → "Thẻ ma trận số/验证密码卡{{MATRIX_CARD}}号"
cell1 = table.rows[1].cells[1]
old_text = cell1.text
print(f"R1C1 before: {old_text!r}")
# Replace the hardcoded number with placeholder
new_text = re.sub(r'(Thẻ ma trận số/验证密码卡)\d+(号)', r'\1{{MATRIX_CARD}}\2', old_text)
if old_text != new_text:
    if cell1.paragraphs[0].runs:
        cell1.paragraphs[0].runs[0].text = new_text
        for r in cell1.paragraphs[0].runs[1:]:
            r.text = ""
    print(f"R1C1 after: {new_text!r}")
    print("  ✓ MATRIX_CARD placeholder inserted")
else:
    print("  ⚠ Pattern not found, trying alternative...")
    # Try simpler pattern
    for p in cell1.paragraphs:
        full = p.text
        # The number is between Chinese chars
        m = re.search(r'\d{5,}', full)
        if m:
            new = full[:m.start()] + '{{MATRIX_CARD}}' + full[m.end():]
            if p.runs:
                p.runs[0].text = new
                for r in p.runs[1:]:
                    r.text = ""
            print(f"  ✓ MATRIX_CARD: replaced {m.group()!r}")
            break

# R1C3: "02/02/2026" → "{{TODAY_DATE}}"
cell3 = table.rows[1].cells[3]
old_text = cell3.text
print(f"\nR1C3 before: {old_text!r}")
new_text = re.sub(r'\d{2}/\d{2}/\d{4}', '{{TODAY_DATE}}', old_text)
if old_text != new_text:
    if cell3.paragraphs[0].runs:
        cell3.paragraphs[0].runs[0].text = new_text
        for r in cell3.paragraphs[0].runs[1:]:
            r.text = ""
    print(f"R1C3 after: {new_text!r}")
    print("  ✓ TODAY_DATE placeholder inserted")

# Also fix the hardcoded address line (P13)
# P13: 'Địa chỉ/地址: Unit 201, Building 43, ...' should NOT be hardcoded
# It's a duplicate of P12 which already has {{PERMANENT_ADDRESS}}
# We should remove or also make it use the placeholder
for p in doc.paragraphs:
    if 'Unit 201, Building 43' in p.text:
        print(f"\nRemoving hardcoded address paragraph: {p.text[:60]}...")
        p_elem = p._element
        p_elem.getparent().remove(p_elem)
        print("  ✓ Removed")
        break

doc.save(path)
print("\n→ Saved")
