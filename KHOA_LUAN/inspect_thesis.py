# -*- coding: utf-8 -*-
"""Kiem tra nhanh file khoa luan: so doan, so bang, so hinh, tu phong."""
# Đếm các đoạn, bảng, ảnh và các dấu hiệu liên quan đến định dạng trong bản khóa luận.
import os
import re
from docx import Document
from docx.shared import Pt

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs
tables = d.tables

print("=" * 70)
print("TONG QUAN TAI LIEU")
print("=" * 70)
print(f"- So doan van ban      : {len(paras)}")
print(f"- So bang              : {len(tables)}")
print(f"- So anh inline        : {len(d.inline_shapes)}")

# Do dai van ban
chars = sum(len(p.text) for p in paras)
words = sum(len(p.text.split()) for p in paras)
print(f"- Tong ky tu          : {chars:,}")
print(f"- Tuong duong tu       : {words:,}")

# Dem anh theo caption
# Trong biểu thức tạo figs, p lần lượt nhận từng phần tử của paras. Phần if giữ lại các phần tử thỏa điều
# kiện.
figs = [p.text for p in paras if re.match(r"^Hình \d+\.", p.text.strip())]
# Trong biểu thức tạo tabs, p lần lượt nhận từng phần tử của paras. Phần if giữ lại các phần tử thỏa điều
# kiện.
tabs = [p.text for p in paras if re.match(r"^Bảng \d+\.", p.text.strip())]
print(f"- So hinh (caption)    : {len(figs)}")
print(f"- So bang (caption)    : {len(tabs)}")

print()
print("=" * 70)
print("DANH SACH HINH")
print("=" * 70)
for f in figs:
    print("  " + f)

print()
print("=" * 70)
print("DANH SACH BANG")
print("=" * 70)
for t in tabs:
    print("  " + t)

print()
print("=" * 70)
print("CAU TRUC")
print("=" * 70)
for p in paras:
    txt = p.text.strip()
    if not txt:
        continue
    # Chapter headings are 14pt bold center
    if p.runs and p.runs[0].font.size == Pt(14) and p.runs[0].bold:
        print(f"[CHUONG] {txt}")
    elif p.runs and p.runs[0].font.size == Pt(13) and p.runs[0].bold:
        if re.match(r"^\d+\.", txt):
            print(f"    {txt}")

print()
print("=" * 70)
print("KIEM TRA DINH DANG")
print("=" * 70)
sec = d.sections[0]
from docx.shared import Cm
print(f"- Khong giay          : {sec.page_width.cm:.1f} x {sec.page_height.cm:.1f} cm")
print(f"- Le tren             : {sec.top_margin.cm:.1f} cm")
print(f"- Le duoi             : {sec.bottom_margin.cm:.1f} cm")
print(f"- Le trai             : {sec.left_margin.cm:.1f} cm")
print(f"- Le phai             : {sec.right_margin.cm:.1f} cm")

# Font check
bad_fonts = 0
body_count = 0
for p in paras:
    for r in p.runs:
        if r.text.strip():
            body_count += 1
            if r.font.name and r.font.name != "Times New Roman":
                bad_fonts += 1
print(f"- Run co font khac TNR: {bad_fonts} / {body_count}")

# Line spacing check
bad_spacing = 0
for p in paras:
    if p.paragraph_format.line_spacing not in (1.0, 1.5, None, 1.3, 1.15):
        bad_spacing += 1
print(f"- Doan co gian dong sai: {bad_spacing}")

print()
print("=" * 70)
print("TU VIET TAT / TAI LIEU THAM KHAO")
print("=" * 70)
# Trong biểu thức tạo refs, p lần lượt nhận từng phần tử của paras. Phần if giữ lại các phần tử thỏa điều
# kiện.
refs = [p.text for p in paras if re.match(r"^\[\d+\]\t", p.text)]
print(f"- So tai lieu tham khao: {len(refs)}")
for r in refs[:3]:
    print("  " + r[:100] + "...")
if refs:
    print("  ...")
    print("  " + refs[-1][:100] + "...")
