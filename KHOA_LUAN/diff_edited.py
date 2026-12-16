# -*- coding: utf-8 -*-
"""So sanh noi dung doan van giua file .docx da sua (cua nguoi) va file build goc.

Muc dich: biet nguoi da sua gi de giu nguyen phan do, chi sua anh/bang.
"""
# So đoạn văn của tệp Word đã sửa với kết quả tạo tự động để nhận diện phần thay đổi.
import os
import re
import difflib
from docx import Document

BASE = os.path.dirname(os.path.abspath(__file__))
EDITED = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")   # file nguoi sua
ORIG = os.path.join(BASE, "_baseline.docx")                          # ban build goc

# --- Doc file da sua
d = Document(EDITED)
# Trong biểu thức tạo ed, p lần lượt nhận từng phần tử của d.paragraphs.
ed = [p.text.strip() for p in d.paragraphs]
# Trong biểu thức tạo ed, t lần lượt nhận từng phần tử của ed. Phần if giữ lại các phần tử thỏa điều kiện.
ed = [t for t in ed if t]

if not os.path.exists(ORIG):
    print("Chua co ban baseline. Hay chay: python build_full_thesis.py --baseline")
    raise SystemExit(0)

d2 = Document(ORIG)
# Trong biểu thức tạo orv, p lần lượt nhận từng phần tử của d2.paragraphs.
orv = [p.text.strip() for p in d2.paragraphs]
# Trong biểu thức tạo orv, t lần lượt nhận từng phần tử của orv. Phần if giữ lại các phần tử thỏa điều
# kiện.
orv = [t for t in orv if t]

print("=" * 78)
print("SO SANH DOAN VAN")
print("=" * 78)
print(f"- File da sua : {len(ed)} doan")
print(f"- Ban goc     : {len(orv)} doan")

sm = difflib.SequenceMatcher(None, orv, ed, autojunk=False)
changed = 0
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        continue
    changed += 1
    print(f"\n--- {tag.upper()} ---")
    if tag in ("delete", "replace"):
        for t in orv[i1:i2][:12]:
            print(f"  [GOC ] {t[:150]}")
    if tag in ("insert", "replace"):
        for t in ed[j1:j2][:12]:
            print(f"  [SUA ] {t[:150]}")

print()
print("=" * 78)
print(f"Tong so khoi khac nhau: {changed}")
print("=" * 78)
