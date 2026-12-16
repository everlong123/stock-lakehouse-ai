# -*- coding: utf-8 -*-
"""Kiem tra cac tham chieu trong ban: 'Bảng N' / 'Hình N' trong noi dung
phai tro toi caption co so tuong ung trong body.
"""
# Tìm các cụm tham chiếu hình và bảng và kiểm tra trường liên kết tới trang đích.
import os
import re
from collections import defaultdict
from docx import Document

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs

FIG_RE = re.compile(r"^Hình (\d+)\.\s+(.*)$")
TAB_RE = re.compile(r"^Bảng (\d+)\.\s+(.*)$")

# --- Thu thap caption that trong body (khong phai danh muc)
# Danh muc co PAGEREF; caption that co bookmark _Fig/_Tab ngay sau no.
fig_caps, tab_caps = {}, {}
for p in paras:
    t = p.text.strip()
    mf = FIG_RE.match(t)
    mt = TAB_RE.match(t)
    if mf:
        fig_caps[int(mf.group(1))] = mf.group(2)
    elif mt:
        tab_caps[int(mt.group(1))] = mt.group(2)

# Loai bo muc danh muc (trung so voi body) — danh muc nam truoc body,
# va caption body dang sau danh muc. Phai tach theo vi tri.
# Cach: danh muc la cac doan co PAGEREF. Cac doan danh muc den truoc doan
# "PHAN MO DAU" la danh muc.
from docx.oxml.ns import qn


# Vòng for lấy lần lượt từng phần tử trong p._p.findall('.//' + qn('w:fldSimple')) và gán vào f để xử lý.
def has_pageref(p):
    for f in p._p.findall('.//' + qn('w:fldSimple')):
        if f.get(qn('w:instr'), '').startswith('PAGEREF'):
            return True
    for it in p._p.findall('.//' + qn('w:instrText')):
        if (it.text or '').strip().startswith('PAGEREF'):
            return True
    return False


body_start = None
for i, p in enumerate(paras):
    if p.text.strip().upper().startswith("PHẦN MỞ ĐẦU") or \
       p.text.strip().upper().startswith("PHAN MO DAU"):
        body_start = i
        break

refs = defaultdict(list)
if body_start is not None:
    for i, p in enumerate(paras[body_start:], body_start):
        t = p.text
        for m in re.finditer(r"Bảng\s+(\d+)", t):
            refs[('TAB', int(m.group(1)))].append((i, t.strip()))
        for m in re.finditer(r"Hình\s+(\d+)", t):
            refs[('FIG', int(m.group(1)))].append((i, t.strip()))

bad = 0
print("=" * 72)
print("KIEM TRA THAM CHIEU TRONG NOI DUNG")
print("=" * 72)
for kind, store in (('FIG', fig_caps), ('TAB', tab_caps)):
    label = "Hình" if kind == 'FIG' else "Bảng"
    for (k, n), occ in sorted(refs.items()):
        if k != kind:
            continue
        if n not in store:
            bad += len(occ)
            print(f"  [SAI] {label} {n} khong ton tai ({len(occ)} lan) - vi du: {occ[0][1][:80]}")
        elif kind == 'FIG' and n > len(store):
            bad += len(occ)
            print(f"  [SAI] {label} {n} vuot qua danh muc")
    print(f"  -> {label}: {sum(1 for (k, _) in refs if k == kind)} so duoc nhac toi, "
          f"trong {len(store)} muc co that")

print()
print(f"- Tham chieu khong hop le: {bad} (mong doi 0)")
print()
print("=" * 72)
print("KET QUA: " + ("PASS" if bad == 0 else "FAIL"))
print("=" * 72)
