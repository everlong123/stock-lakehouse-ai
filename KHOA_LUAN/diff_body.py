# -*- coding: utf-8 -*-
"""So sanh chi NOI DUNG VAN BAN (bo qua muc luc, danh muc, so trang)."""
# Lọc phần văn bản chính khỏi hai bản rồi so sánh các đoạn theo nội dung.
import os
import re
import difflib
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
EDITED = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")
ORIG = os.path.join(BASE, "_baseline.docx")


# Tìm mẫu dòng mục lục Word như dãy dấu chấm dẫn tới số trang.
def is_toc_line(t):
    """Cac dong sinh tu Word: muc luc, danh muc hinh/bang co so trang."""
    if re.match(r"^(Hình|Bảng) \d+\.\s", t) and re.search(r"\d+$", t):
        return True
    # Muc luc: "1. Tieu de...........23"
    if re.search(r"\.{4,}\s*\d+$", t):
        return True
    return False


# Biến out giữ kết quả được chuyển về nơi gọi.
def body_paras(path):
    d = Document(path)
    out = []
    for p in d.paragraphs:
        t = p.text.strip()
        if not t or is_toc_line(t):
            continue
        out.append(t)
    return out


ed = body_paras(EDITED)
orv = body_paras(ORIG)

print("=" * 78)
print("SO SANH NOI DUNG VAN BAN (bo qua muc luc / danh muc)")
print("=" * 78)
print(f"- File da sua : {len(ed)} doan")
print(f"- Ban goc     : {len(orv)} doan")

sm = difflib.SequenceMatcher(None, orv, ed, autojunk=False)
diffs = 0
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        continue
    diffs += 1
    print(f"\n--- {tag.upper()} (goc[{i1}:{i2}] -> sua[{j1}:{j2}]) ---")
    for t in orv[i1:i2][:15]:
        print(f"  [GOC ] {t[:160]}")
    for t in ed[j1:j2][:15]:
        print(f"  [SUA ] {t[:160]}")

print()
print("=" * 78)
print(f"Khoi khac nhau: {diffs}")
if diffs == 0:
    print("=> NOI DUNG VAN BAN KHONG DOI. File .docx chi khac o truong (muc luc) va anh/bang.")
print("=" * 78)
