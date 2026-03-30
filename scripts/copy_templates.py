"""Copy templates from PAPERWORK to project, handling Unicode paths."""
import shutil, os

SRC = r"C:\Users\WE\Desktop\PAPERWORK"
DST = r"C:\Users\WE\PyCharmMiscProject\CONTRACTS\templates"
FOLDER_MAP = {"HĐ BIDV": "bidv", "HĐ CSI": "csi"}

for src_folder, dst_folder in FOLDER_MAP.items():
    src_dir = os.path.join(SRC, src_folder)
    dst_dir = os.path.join(DST, dst_folder)
    os.makedirs(dst_dir, exist_ok=True)
    for f in os.listdir(src_dir):
        if f.endswith(".docx") and not f.startswith("~$"):
            src_path = os.path.join(src_dir, f)
            dst_path = os.path.join(dst_dir, f)
            shutil.copy2(src_path, dst_path)
            print(f"  Copied: {f} -> {dst_folder}/")

print("\nDone! Template files:")
for root, dirs, files in os.walk(DST):
    for f in files:
        rel = os.path.relpath(os.path.join(root, f), DST)
        print(f"  {rel}")
