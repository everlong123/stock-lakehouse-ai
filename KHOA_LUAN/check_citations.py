# -*- coding: utf-8 -*-
"""Kiem tra chinh xac trich dan trong phan NOI DUNG chinh.

Phan noi dung chinh bat dau tu tieu de muc 14pt canh giua 'PHAN MO DAU'
va ket thuc truoc tieu de 14pt 'TAI LIEU THAM KHAO'. Cac lan xuat hien
trong 'De cuong chi tiet' va 'Muc luc' khong duoc tinh.
"""
# Giới hạn phạm vi ở nội dung các chương để soát trích dẫn mà không tính lại mục lục.
import os
import re
from docx import Document

BASE = os.path.dirname(os.path.abspath(__file__))
d = Document(os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx"))
paras = d.paragraphs


# Nhận diện tiêu đề chương qua đoạn chữ đầu tiên in đậm và có cỡ chữ 14 điểm.
def is_chapter_heading(p):
    """Tieu de muc cap 1: 14pt, dam, canh giua (theo Mau-5)."""
    if not p.runs:
        return False
    r = p.runs[0]
    return (r.font.size is not None and r.font.size.pt == 14
            and bool(r.bold))


start = end = None
for i, p in enumerate(paras):
    t = p.text.strip().upper()
    if not is_chapter_heading(p):
        continue
    if start is None and t.startswith("PHẦN MỞ ĐẦU"):
        start = i
    elif start is not None and t.startswith("TÀI LIỆU THAM KHẢO"):
        end = i
        break

print(f"Phan noi dung chinh: doan {start} .. {end} ({end - start} doan)")
print(f"Tieu de: {paras[start].text.strip()}")

body = paras[start:end]
hits = []
for i, p in enumerate(body):
    for m in re.finditer(r"\[(\d+)\]", p.text):
        hits.append((start + i, int(m.group(1)), p.text.strip()[:110]))

print(f"\nTrich dan [n] trong phan noi dung (chi doan van ban): {len(hits)}")
for h in hits:
    print(f"   doan {h[0]}: [{h[1]}]  {h[2]}")

tab_hits = 0
for tb in d.tables:
    for r in tb.rows:
        for c in r.cells:
            tab_hits += len(re.findall(r"\[\d+\]", c.text))
print(f"\nTrich dan [n] trong o bang cua toan tai lieu: {tab_hits}")

allbody = "\n".join(p.text for p in body)
pat_paren = re.compile(r"\([A-Z][A-Za-zÀ-ỹ]+(?: et al\.)?, \d{4}\)")
pat_name = re.compile(r"[A-Z][A-Za-zÀ-ỹ]+(?: et al\.)? \(\d{4}\)")
print("\nHinh thuc trich dan khac trong noi dung:")
print("   (Ten, nam) :", len(pat_paren.findall(allbody)))
print("   Ten (nam)  :", len(pat_name.findall(allbody)))

# Trong biểu thức tạo refs, p lần lượt nhận từng phần tử của paras. Phần if giữ lại các phần tử thỏa điều
# kiện.
refs = [p.text for p in paras if re.match(r"^\[\d+\]\t", p.text)]
print(f"\nMuc trong 'TAI LIEU THAM KHAO': {len(refs)}")
print(f"=> So muc duoc trich dan trong noi dung: {len(set(h[1] for h in hits))}")
# Trong biểu thức tạo never, i lần lượt nhận từng phần tử của range(1, len(refs) + 1). Phần if giữ lại các
# phần tử thỏa điều kiện.
never = [i for i in range(1, len(refs) + 1) if i not in {h[1] for h in hits}]
print(f"=> Muc chua duoc trich dan lan nao: {len(never)}")
if never:
    print("   ", never)
