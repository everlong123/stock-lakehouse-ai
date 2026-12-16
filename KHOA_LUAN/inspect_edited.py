# -*- coding: utf-8 -*-
"""So sanh tai lieu hien tai voi ban goc (do lai tu file .docx da sua)."""
# Đọc các đoạn và tham chiếu trong bản đã sửa để kiểm tra khác biệt với bản gốc.
import os
import re
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs

print("=" * 78)
print("TONG QUAN TAI LIEU (sau khi sua)")
print("=" * 78)
print(f"- So doan      : {len(paras)}")
print(f"- So bang      : {len(d.tables)}")
print(f"- So anh inline: {len(d.inline_shapes)}")

figs = []
tabs = []
for p in paras:
    t = p.text.strip()
    mf = re.match(r"^Hình (\d+)\.\s+(.*)$", t)
    mt = re.match(r"^Bảng (\d+)\.\s+(.*)$", t)
    if mf:
        figs.append((int(mf.group(1)), mf.group(2)))
    elif mt:
        tabs.append((int(mt.group(1)), mt.group(2)))

# Loai danh muc (co PAGEREF) - giu lai body
# Vòng for lấy lần lượt từng phần tử trong p._p.findall('.//' + qn('w:instrText')) và gán vào it để xử lý.
def has_pageref(p):
    for it in p._p.findall('.//' + qn('w:instrText')):
        if (it.text or '').strip().startswith('PAGEREF'):
            return True
    return False

# Trong biểu thức tạo body_figs, f lần lượt nhận từng phần tử của figs. Phần if giữ lại các phần tử thỏa
# điều kiện.
body_figs = [f for f in figs if f not in []]
print(f"\n- Caption hinh (tat ca): {len(figs)}")
print(f"- Caption bang (tat all): {len(tabs)}")

# Danh muc hinh/bang: cac muc co PAGEREF
print("\n" + "=" * 78)
print("DANH MUC HINH (co so trang)")
print("=" * 78)
n = 0
for p in paras:
    t = p.text.strip()
    if re.match(r"^Hình \d+\.", t) and has_pageref(p):
        n += 1
        print(f"  {t[:100]}")
print(f"  -> {n} muc")

print("\n" + "=" * 78)
print("DANH MUC BANG (co so trang)")
print("=" * 78)
n = 0
for p in paras:
    t = p.text.strip()
    if re.match(r"^Bảng \d+\.", t) and has_pageref(p):
        n += 1
        print(f"  {t[:100]}")
print(f"  -> {n} muc")

# Anh nao duoc dung
print("\n" + "=" * 78)
print("ANH NHUNG TRONG TAI LIEU")
print("=" * 78)
from docx.oxml.ns import qn as _qn
imgs = []
for i, sh in enumerate(d.inline_shapes, 1):
    blip = sh._inline.findall('.//' + _qn('a:blip'))
    rid = blip[0].get(_qn('r:embed')) if blip else None
    part = d.part.related_parts.get(rid)
    name = part.partname if part else "?"
    imgs.append((i, str(name), round(sh.width.cm, 1), round(sh.height.cm, 1)))
for i, n, w, h in imgs:
    print(f"  [{i:>2}] {n:<55} {w}cm x {h}cm")

# Do phu bi tap
print("\n" + "=" * 78)
print("DO PHU BI TAP (Word co the ghi chu do khi sua)")
print("=" * 78)
n = 0
for p in paras:
    if p.text.strip():
        continue
    if p._p.findall('.//' + _qn('w:commentReference')):
        n += 1
print(f"- Doan co comment: {n}")

# So doan rong / bat thuong
print("\n" + "=" * 78)
print("DOAN RONG (co the do sua xoa)")
print("=" * 78)
empties = sum(1 for p in paras if not p.text.strip())
print(f"- So doan rong: {empties} / {len(paras)}")
