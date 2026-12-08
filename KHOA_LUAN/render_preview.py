# -*- coding: utf-8 -*-
"""Render mot so trang PDF ra PNG de kiem tra hinh thuc."""
# Chuyển các trang PDF được chọn thành PNG dùng để xem nhanh hình thức.
import os
import pymupdf

BASE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")
OUT = os.path.join(BASE, "preview")
os.makedirs(OUT, exist_ok=True)

doc = pymupdf.open(PDF)
print("Tong so trang:", doc.page_count)

# Chon cac trang mau: bia, muc luc, mot trang noi dung co hinh, phu luc
targets = [0, 12, 32, 45, 95]
for i in targets:
    if i >= doc.page_count:
        continue
    page = doc[i]
    pix = page.get_pixmap(dpi=110)
    path = os.path.join(OUT, f"trang_{i + 1:03d}.png")
    pix.save(path)
    print("Da render:", path)

doc.close()
