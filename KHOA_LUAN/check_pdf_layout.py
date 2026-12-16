# -*- coding: utf-8 -*-
"""Kiem tra PDF: font, tran khung chu, so trang."""
# Đọc thông tin khối chữ trong PDF để kiểm tra font và nội dung nằm ngoài khung.
import re
import sys

import pymupdf

PDF = 'KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf'

d = pymupdf.open(PDF)
print('So trang:', d.page_count)

# --- Font duoc su dung
fonts = {}
for i in range(d.page_count):
    for f in d[i].get_fonts(full=True):
        fonts[f[3]] = fonts.get(f[3], 0) + 1
print()
print('=== FONT ===')
for name, cnt in sorted(fonts.items()):
    print('  %-40s %d' % (name, cnt))

# Trong biểu thức tạo non_tnr, n lần lượt nhận từng phần tử của fonts. Phần if giữ lại các phần tử thỏa
# điều kiện.
non_tnr = [n for n in fonts if 'TimesNewRoman' not in n.replace(' ', '')]
if non_tnr:
    print('  !! Co font khong phai Times New Roman:', non_tnr)
else:
    print('  [OK] 100%% Times New Roman (moi ten deu la subset TimesNewRoman)')

# --- Tran khung chu: do rong text > khung chu (16cm = 453.5pt)
# Le: trai 3cm = 85.04pt, phai 2cm = 56.69pt -> vung text [85.04, 538.58]
# Tu cho phep 4pt cho dau cham/space cuoi span (bbox thuong keo het dau
# space trailing), tuong duong ~0.14 cm - khong phai tran thuc su.
LEFT = 85.04
RIGHT = 538.58
TOL = 4.0
print()
print('=== TRAN KHUNG CHU (vung text %.2f - %.2f pt, dung sai %d pt) ==='
      % (LEFT, RIGHT, TOL))
bad_pages = {}
for i in range(d.page_count):
    pg = d[i]
    for b in pg.get_text('dict')['blocks']:
        if b['type'] != 0:
            continue
        for ln in b['lines']:
            for sp in ln['spans']:
                x0, y0, x1, y1 = sp['bbox']
                txt = sp['text']
                # Bo qua dau space cuoi span
                stripped = txt.rstrip()
                if not stripped:
                    continue
                if x1 > RIGHT + TOL or x0 < LEFT - TOL:
                    key = (i + 1, round(x0, 1), round(x1, 1))
                    bad_pages[key] = txt[:50]
if bad_pages:
    # Gom theo trang
    bypage = {}
    for (pgno, x0, x1), txt in bad_pages.items():
        bypage.setdefault(pgno, []).append((x0, x1, txt))
    for pgno in sorted(bypage):
        items = bypage[pgno][:3]
        for x0, x1, txt in items:
            print('  trang %3d  x=[%.1f, %.1f]  %r' % (pgno, x0, x1, txt))
else:
    print('  [OK] Khong co text nao tran ngoai khung chu')

d.close()
sys.exit(0)
