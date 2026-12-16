# -*- coding: utf-8 -*-
"""In dung muc luc tu PDF (trang muc luc) de kiem tra."""
# Trích phần mục lục trực tiếp từ PDF để kiểm tra đoạn đã xuất.
import os
import re
import pymupdf

BASE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")

doc = pymupdf.open(PDF)
# Trong biểu thức tạo pages, i lần lượt nhận từng phần tử của range(doc.page_count).
pages = [doc[i].get_text() for i in range(doc.page_count)]

# Trang muc luc
toc_idx = None
for i, t in enumerate(pages):
    if "MỤC LỤC" in t and "DANH MỤC" not in t[:400]:
        toc_idx = i
        break

# Gom cac trang muc luc (tu trang 'MỤC LỤC' den truoc 'DANH MỤC CÁC HÌNH')
toc_text = ""
for i in range(toc_idx, doc.page_count):
    if "DANH MỤC CÁC HÌNH ẢNH" in pages[i]:
        break
    toc_text += pages[i]

print("=" * 78)
print(f"MUC LUC (trang {toc_idx + 1})")
print("=" * 78)
# Trong biểu thức tạo lines, l lần lượt nhận từng phần tử của toc_text.splitlines(). Phần if giữ lại các
# phần tử thỏa điều kiện.
lines = [l.strip() for l in toc_text.splitlines() if l.strip()]
for l in lines:
    if l.startswith("MỤC LỤC"):
        continue
    print(l)

print()
print("=" * 78)
print("TRANG DANH MUC HINH / BANG")
print("=" * 78)
for label in ("DANH MỤC CÁC HÌNH ẢNH", "DANH MỤC CÁC BẢNG BIỂU"):
    for i, t in enumerate(pages):
        if label in t:
            print(f"\n--- {label} (trang {i+1}) ---")
            started = False
            for l in t.splitlines():
                l = l.strip()
                if l == label:
                    started = True
                    continue
                if started and l:
                    print("  " + l)
            break

doc.close()
