# -*- coding: utf-8 -*-
"""Kiem tra PDF: so trang, muc luc, danh muc hinh/bang co so trang that."""
# Đọc số trang và các danh mục trong PDF để xác minh trường số trang đã được điền.
import os
import re
import pymupdf

BASE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")

doc = pymupdf.open(PDF)
print("=" * 72)
print("TONG QUAN PDF")
print("=" * 72)
print(f"- So trang      : {doc.page_count}")
print(f"- Kich thuoc    : {os.path.getsize(PDF) / 1024 / 1024:.2f} MB")

# Trong biểu thức tạo pages, i lần lượt nhận từng phần tử của range(doc.page_count).
pages = [doc[i].get_text() for i in range(doc.page_count)]

# --- Tim trang muc luc
toc_page = None
for i, t in enumerate(pages):
    if "MỤC LỤC" in t:
        toc_page = i
        break
print(f"\n- Trang muc luc : {toc_page + 1 if toc_page is not None else 'KHONG TIM THAY'}")

if toc_page is not None:
    print("\n" + "=" * 72)
    print("NOI DUNG MUC LUC (trang %d)" % (toc_page + 1))
    print("=" * 72)
    print(pages[toc_page][:2600])

# --- Trang danh muc hinh/bang
for label, key in (("DANH MỤC CÁC HÌNH ẢNH", "Hình"),
                   ("DANH MỤC CÁC BẢNG BIỂU", "Bảng")):
    idx = None
    for i, t in enumerate(pages):
        if label in t:
            idx = i
            break
    if idx is None:
        print(f"\n[SAI] Khong tim thay trang: {label}")
        continue
    print("\n" + "=" * 72)
    print(f"{label} (trang {idx + 1})")
    print("=" * 72)
    print(pages[idx][:2200])

# --- Kiem tra so trang cuoi
print("\n" + "=" * 72)
print("TRANG CUOI")
print("=" * 72)
print(pages[-1][-1200:])

# --- Thong ke font
print("\n" + "=" * 72)
print("KIEM TRA DINH DANG")
print("=" * 72)
w, h = doc[0].rect.width, doc[0].rect.height
print(f"- Khoi giay A4 (595x842 pt): {w:.0f}x{h:.0f} -> {'OK' if 590 < w < 600 and 835 < h < 850 else 'SAI'}")

fonts = set()
for i in range(doc.page_count):
    for f in doc[i].get_fonts():
        fonts.add(f[3])
print(f"- Font trong PDF: {sorted(fonts)}")

# --- So chuong
print("\n" + "=" * 72)
print("CAC MUC CHINH")
print("=" * 72)
for i, t in enumerate(pages):
    for m in re.finditer(r"^(CHƯƠNG \d+:.*|PHẦN MỞ ĐẦU|PHẦN KẾT LUẬN|TÀI LIỆU THAM KHẢO|PHỤ LỤC)$", t, re.M):
        print(f"  trang {i + 1:>3}: {m.group(1)}")

doc.close()
