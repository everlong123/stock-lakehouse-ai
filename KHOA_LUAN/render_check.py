# -*- coding: utf-8 -*-
"""Render cac trang co hinh moi tu PDF de kiem tra truc quan."""
# Chọn các trang PDF có hình cần kiểm tra và kết xuất thành ảnh.
import os
import fitz

BASE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")
OUTD = os.path.join(BASE, "_preview")
os.makedirs(OUTD, exist_ok=True)

doc = fitz.open(PDF)
# Tim trang chua hinh moi: Hinh 6 (67), Hinh 10 (75), Hinh 11 (78)
targets = [33, 67, 75, 78]
for pno in targets:
    if pno - 1 < len(doc):
        pg = doc[pno - 1]
        pix = pg.get_pixmap(dpi=110)
        p = os.path.join(OUTD, f"page_{pno:03d}.png")
        pix.save(p)
        print("saved", os.path.basename(p))
doc.close()
