"""Fix the escaped TRUNG QUÉC in ocr_service.py"""
path = r'app\services\ocr_service.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

old = '"TRUNG QU\\u00c9C"'
new = '"TRUNG QU\u00c9C"'
if old in content:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Fixed: replaced {repr(old)} with {repr(new)}")
else:
    # Check what's there
    for i, line in enumerate(content.split('\n')):
        if 'TRUNG QU' in line:
            print(f"{i+1}: {repr(line)}")
