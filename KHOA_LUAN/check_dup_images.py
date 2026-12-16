# -*- coding: utf-8 -*-
"""Kiem tra khong co anh nao bi dung trung trong tai lieu."""
# Duyệt các khối Word theo thứ tự và kiểm tra tài liệu dùng lại cùng ảnh ở nhiều vị trí.
import os
import hashlib
from collections import defaultdict
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)

# Lay danh sach anh theo thu tu xuat hien + caption ngay sau
h = {}
for r in d.part.rels.values():
    if "image" in r.reltype:
        h[r.rId] = r.target_part.blob

# Duyet body lay (inline shape, caption)
from docx.table import Table
from docx.text.paragraph import Paragraph


# Vòng for lấy lần lượt từng phần tử trong parent_elm.iterchildren() và gán vào child để xử lý.
def iter_block_items(parent):
    if isinstance(parent, docx.document.Document):
        parent_elm = parent.element.body
    else:
        parent_elm = parent._tc
    for child in parent_elm.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


import docx.document

seq = []
for block in iter_block_items(d):
    if isinstance(block, Paragraph):
        blips = block._p.findall(".//" + qn("a:blip"))
        for b in blips:
            rid = b.get(qn("r:embed"))
            seq.append((rid, block.text.strip()))
    else:
        for row in block.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    blips = p._p.findall(".//" + qn("a:blip"))
                    for b in blips:
                        rid = b.get(qn("r:embed"))
                        seq.append((rid, p.text.strip()))

# Ghep anh voi caption gan nhat
imgs = []
for i, (rid, _) in enumerate(seq):
    cap = ""
    for j in range(i, min(i + 4, len(seq))):
        t = seq[j][1]
        if t.startswith("Hình "):
            cap = t
            break
    imgs.append((rid, cap))

# Dem theo hash
by_hash = defaultdict(list)
for rid, cap in imgs:
    by_hash[hashlib.md5(h[rid]).hexdigest()].append(cap)

print("=" * 78)
print("KIEM TRA ANH DUNG TRUNG")
print("=" * 78)
print(f"- Tong so anh nhung: {len(imgs)}")
print(f"- So anh duy nhat  : {len(by_hash)}")
dup = 0
# items() lấy từng cặp khóa và giá trị của by_hash để gán vào (k, caps).
for k, caps in by_hash.items():
    if len(caps) > 1:
        dup += 1
        print(f"\n  [TRUNG] x{len(caps)}:")
        for c in caps:
            print(f"     - {c[:110]}")
if dup == 0:
    print("\n  OK - KHONG CO ANH NAO DUNG TRUNG.")

print()
print("=" * 78)
print("DANH SACH HINH THEO THU TU")
print("=" * 78)
for rid, cap in imgs:
    print(f"  {cap[:120]}")
