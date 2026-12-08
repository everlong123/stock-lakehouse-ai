# -*- coding: utf-8 -*-
"""Render cac trang co bang 12pt thanh anh de kiem tra truc quan."""
# Kết xuất trang có bảng để xem bảng sau khi áp dụng cỡ chữ yêu cầu.
import sys

import pymupdf

PDF = 'KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf'

pages = [int(x) for x in sys.argv[1:]] or [45, 46]
d = pymupdf.open(PDF)
for pno in pages:
    pg = d[pno - 1]
    pix = pg.get_pixmap(dpi=110)
    out = 'preview_p%03d.png' % pno
    pix.save(out)
    print('Da luu:', out, pix.width, 'x', pix.height)
d.close()
