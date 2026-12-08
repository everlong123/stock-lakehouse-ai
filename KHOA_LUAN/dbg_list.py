# -*- coding: utf-8 -*-
# -*- coding: utf-8 -*-
"""In 5 dong dau cua danh muc hinh (de so sanh voi caption body)."""
# In một đoạn ngắn danh mục hình để đối chiếu nhanh với chú thích trong thân tài liệu.
from docx import Document
from docx.oxml.ns import qn
import re

d = Document('KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx')
n = 0
for p in d.paragraphs:
    t = p.text.strip()
    has = any((it.text or '').strip().startswith('PAGEREF')
               for it in p._p.findall('.//' + qn('w:instrText')))
    if has and re.match(r'^(Hình|Bảng) \d+\.', t):
        print('LIST :', repr(t[:110]))
        n += 1
        if n >= 4:
            break
