# -*- coding: utf-8 -*-
"""Kiem tra tong do rong cua tat ca bang trong cac file sinh khoa luan.

Text width A4 = 21 - 3 (trai) - 2 (phai) = 16.0 cm.
Bang nao tong > 16.0 cm se tran ra ngoai khung chu -> vi pham Mau-5.
"""
# Cộng độ rộng cột của các bảng để kiểm tra bảng có vừa khổ nội dung.
import glob
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
TEXT_W = 16.0

PAT = re.compile(r'widths=\[([0-9.,\s]+)\]')

total_bad = 0
for f in sorted(glob.glob(os.path.join(BASE, 'part*.py'))) + \
        [os.path.join(BASE, 'build_thesis.py')]:
    src = open(f, encoding='utf-8').read()
    rows = []
    for m in PAT.finditer(src):
        vals = [float(x) for x in m.group(1).replace('\n', '').split(',') if x.strip()]
        if not vals:
            continue
        tot = sum(vals)
        line = src[:m.start()].count('\n') + 1
        rows.append((line, vals, tot))
    if not rows:
        continue
    bad = [r for r in rows if r[2] > TEXT_W + 0.05]
    name = os.path.basename(f)
    if bad:
        total_bad += len(bad)
        print('[TRAN] %s' % name)
        for line, vals, tot in bad:
            print('   line %-5d tong=%.2f cm  %s' % (line, tot, vals))
    else:
        print('[ OK ] %-24s %d bang, tat ca <= %.1f cm' % (name, len(rows), TEXT_W))

print()
if total_bad:
    print('=> %d bang bi TRAN. Can sua.' % total_bad)
else:
    print('=> KHONG co bang nao tran. OK.')
