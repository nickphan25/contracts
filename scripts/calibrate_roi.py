"""
ROI Calibration: classify all images, then run per-field crop OCR
on passports with detected MRZ. Saves crop images for visual verification.
"""
import sys, os, glob, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from PIL import Image
from app.services.ocr_service import OCRService, DocType
from app.services.roi_config import PASSPORT_CN_ROIS
import pytesseract

ocr = OCRService()
IMG_DIR = r'C:\Users\WE\Desktop\FREQ\PASSPORTVISA'
CROP_DIR = os.path.join(IMG_DIR, '_roi_crops')
os.makedirs(CROP_DIR, exist_ok=True)

files = sorted(glob.glob(os.path.join(IMG_DIR, '*.png')))
print(f"Found {len(files)} images\n")

passport_count = 0
for f in files:
    fname = os.path.basename(f)
    img = ocr._preprocess_image(f)
    w, h = img.size
    
    # Quick classify
    text_sample = pytesseract.image_to_string(img, config="--psm 6").strip()
    doc_type = ocr.classify_document(text_sample, "passport")
    
    mrz_y = ocr._detect_mrz_y_position(img)
    mrz_ratio = mrz_y / h
    
    is_passport = doc_type in (DocType.PASSPORT_CN, DocType.PASSPORT_TW, 
                                DocType.PASSPORT_SG, DocType.PASSPORT_HK)
    has_mrz = mrz_ratio < 0.95
    
    if not is_passport or not has_mrz:
        print(f"SKIP {fname}: type={doc_type.value if hasattr(doc_type,'value') else doc_type}, "
              f"mrz={'YES' if has_mrz else 'NO'} ({mrz_ratio:.3f})")
        continue
    
    passport_count += 1
    print(f"\n{'='*70}")
    print(f"PASSPORT #{passport_count}: {fname}")
    print(f"  Size: {w}x{h}, MRZ: y={mrz_y} ({mrz_ratio:.3f}), Type: {doc_type.value}")
    print(f"  {'Field':<20s} {'Y-ratio':>8s} {'H-px':>5s} {'OCR Result'}")
    print(f"  {'-'*65}")
    
    for name, roi in PASSPORT_CN_ROIS.items():
        x1 = int(roi.x_start * w)
        x2 = int(roi.x_end * w)
        y1 = int(mrz_y + roi.y_offset * h)
        y2 = int(y1 + roi.height * h)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        if x2 <= x1 or y2 <= y1:
            print(f"  {name:<20s} {'OOB':>8s}")
            continue
        
        crop = img.crop((x1, y1, x2, y2))
        cw, ch = crop.size
        
        # Save crop for visual inspection
        crop_name = f"p{passport_count}_{name}.png"
        crop.save(os.path.join(CROP_DIR, crop_name))
        
        # Upscale if needed
        if ch < 50:
            scale = 60 / ch
            crop = crop.resize((int(cw*scale), int(ch*scale)), Image.LANCZOS)
        
        # OCR without whitelist first (diagnostic)
        try:
            text_raw = pytesseract.image_to_string(crop, lang='eng', config='--psm 7').strip()
        except:
            text_raw = 'ERROR'
        
        y_ratio = y1 / h
        print(f"  {name:<20s} {y_ratio:>8.3f} {ch:>5d} \"{text_raw}\"")

print(f"\n\nTotal passports with MRZ: {passport_count}")
print(f"Crop images saved to: {CROP_DIR}")
