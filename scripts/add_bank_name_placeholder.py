"""
Final cleanup: Remove ALL {{BANK_NAME}} from the template, then place exactly ONE
in the correct cell (Tên ngân hàng/银行名称) by replacing dots.
"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ['PYTHONUTF8'] = '1'
from docx import Document

src = os.path.join(
    os.path.dirname(__file__), "..",
    "templates", "csi",
    "01. HĐ mở tài khoản chứng khoán song ngữ việt - trung_sửa logo_12.12.2024_CÁ NHÂN.docx"
)

doc = Document(src)
table1 = doc.tables[1]

# === Pass 1: Remove ALL {{BANK_NAME}} from entire table ===
print("Pass 1: Removing all existing {{BANK_NAME}}")
for ri, row in enumerate(table1.rows):
    for ci, cell in enumerate(row.cells):
        for para in cell.paragraphs:
            for run in para.runs:
                if "{{BANK_NAME}}" in run.text:
                    run.text = run.text.replace(". {{BANK_NAME}}", "").replace("{{BANK_NAME}}", "")
                    print(f"  Cleaned R{ri}C{ci}: run now = {run.text!r}")

# === Pass 2: Restore dots in Số tài khoản NH cell if needed ===
print("\nPass 2: Check tài khoản NH cell")
for ri, row in enumerate(table1.rows):
    for ci, cell in enumerate(row.cells):
        for para in cell.paragraphs:
            if "tài khoản" in para.text.lower() and "银行账号" in para.text:
                print(f"  R{ri}C{ci}: {para.text!r}")
                # Check if dots are present, if not restore them
                if not re.search(r'\.{5,}', para.text):
                    # Find the colon run or last run and add dots
                    for run in para.runs:
                        if run.text.strip() == ':' or run.text.strip() == '：':
                            run.text = ':' + '.' * 40
                            print(f"  Restored dots after colon")
                            break

# === Pass 3: Place {{BANK_NAME}} in Tên ngân hàng cell ===
print("\nPass 3: Place {{BANK_NAME}} in correct cell")
for ri, row in enumerate(table1.rows):
    for ci, cell in enumerate(row.cells):
        for pi, para in enumerate(cell.paragraphs):
            pt = para.text
            if "tên ngân hàng" in pt.lower() or "银行名称" in pt:
                if "tài khoản" in pt.lower():
                    continue  # Skip the bank account cell
                print(f"  Target: R{ri}C{ci}P{pi}: {pt!r}")
                for rj, run in enumerate(para.runs):
                    print(f"    Run{rj}: {run.text!r}")
                
                # Replace dots with placeholder in the run that has dots
                placed = False
                for run in para.runs:
                    if re.search(r'\.{3,}', run.text):
                        run.text = re.sub(r'[:\.\s]*\.{3,}[:\.\s]*', ' {{BANK_NAME}}', run.text)
                        placed = True
                        print(f"    -> Replaced dots with placeholder")
                        break
                
                if not placed:
                    # No dots found, append to last run
                    para.runs[-1].text += ' {{BANK_NAME}}'
                    print(f"    -> Appended to last run")
                
                print(f"\n  Final: {para.text!r}")
                for rj, run in enumerate(para.runs):
                    print(f"    Run{rj}: {run.text!r}")
                break

doc.save(src)
print(f"\n✅ Done")
