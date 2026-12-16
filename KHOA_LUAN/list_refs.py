# -*- coding: utf-8 -*-
"""In bang ke tham chieu 'Hinh N' / 'Bang N' kem noi dung muc dich,
de doi chieu thu cong xem co tro dung muc khong.
"""
# Liệt kê tham chiếu hình và bảng kèm phần văn bản chứa tham chiếu để tiện đối chiếu.
import os
import re
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs

FIG_RE = re.compile(r"^Hình (\d+)\.\s+(.*)$")
TAB_RE = re.compile(r"^Bảng (\d+)\.\s+(.*)$")


# Vòng for lấy lần lượt từng phần tử trong p._p.findall('.//' + qn('w:fldSimple')) và gán vào f để xử lý.
def has_pageref(p):
    for f in p._p.findall('.//' + qn('w:fldSimple')):
        if f.get(qn('w:instr'), '').startswith('PAGEREF'):
            return True
    for it in p._p.findall('.//' + qn('w:instrText')):
        if (it.text or '').strip().startswith('PAGEREF'):
            return True
    return False


fig_caps, tab_caps = {}, {}
for p in paras:
    t = p.text.strip()
    if has_pageref(p):
        continue
    mf = FIG_RE.match(t)
    mt = TAB_RE.match(t)
    if mf:
        fig_caps[int(mf.group(1))] = mf.group(2)
    elif mt:
        tab_caps[int(mt.group(1))] = mt.group(2)

body_start = 0
for i, p in enumerate(paras):
    if p.text.strip().upper().startswith("PHẦN MỞ ĐẦU"):
        body_start = i
        break

print("#" * 90)
print("# THAM CHIEU HINH")
print("#" * 90)
for i, p in enumerate(paras[body_start:], body_start):
    t = p.text.strip()
    for m in re.finditer(r"Hình\s+(\d+)", t):
        n = int(m.group(1))
        s = max(0, m.start() - 90)
        e = min(len(t), m.end() + 110)
        print(f"\n[Hinh {n} -> muc dich: {fig_caps.get(n, 'KHONG TON TAI')}]")
        print(f"  ...{t[s:e]}...")

print()
print("#" * 90)
print("# THAM CHIEU BANG")
print("#" * 90)
for i, p in enumerate(paras[body_start:], body_start):
    t = p.text.strip()
    for m in re.finditer(r"Bảng\s+(\d+)", t):
        n = int(m.group(1))
        s = max(0, m.start() - 90)
        e = min(len(t), m.end() + 110)
        print(f"\n[Bang {n} -> muc dich: {tab_caps.get(n, 'KHONG TON TAI')}]")
        print(f"  ...{t[s:e]}...")
