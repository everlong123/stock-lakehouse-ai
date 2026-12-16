# -*- coding: utf-8 -*-
"""Doi co chu noi dung bang tu 11pt/10pt len 12pt theo Mau-5 HCMUTE.

Mau-5 - TrinhBay-KLTN.docx, bang "Kich thuoc Font chu":
    Bang (table) | 12 | Normal | Giua

Chi sua tham so `size=` cua lenh T.table(...) - KHONG sua `size=` cua
lenh T.p / T.h1 / caption (nhan do voi mau).
"""
# Tìm các lời gọi tạo bảng có cỡ chữ cũ và đổi sang cỡ 12 điểm theo mẫu.
import glob
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))

# Khop doan T.table(...) keo theo dau ngoac, lay tham so size= trong do
TABLE_CALL = re.compile(r'T\.table\(')


# Ở nhánh có return, biến i giữ kết quả được chuyển về nơi gọi.
def fix_call(src, call_start):
    """Tim dau ket thuc cua mot lenh T.table(...) va sua tham so size=."""
    depth = 0
    i = call_start
    n = len(src)
    while i < n:
        c = src[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


# Vòng for lấy lần lượt từng phần tử trong sorted(glob.glob(os.path.join(BASE, 'part*.py'))) và gán vào f
# để xử lý.
def main():
    total = 0
    for f in sorted(glob.glob(os.path.join(BASE, 'part*.py'))):
        path = os.path.join(BASE, os.path.basename(f))
        src = open(path, encoding='utf-8').read()
        out = []
        pos = 0
        changed = 0
        while True:
            m = TABLE_CALL.search(src, pos)
            if not m:
                out.append(src[pos:])
                break
            end = fix_call(src, m.end() - 1)
            if end < 0:
                out.append(src[pos:])
                break
            call = src[m.start():end + 1]
            new_call = re.sub(r'size=1[01]\b', 'size=12', call)
            if new_call != call:
                changed += 1
            out.append(src[pos:m.start()])
            out.append(new_call)
            pos = end + 1
        if changed:
            open(path, 'w', encoding='utf-8').write(''.join(out))
            print('[FIX] %-24s %d bang -> 12pt' % (os.path.basename(path), changed))
            total += changed
        else:
            print('[ OK ] %-24s khong can sua' % os.path.basename(path))
    print()
    print('Tong so bang doi sang 12pt: %d' % total)


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == '__main__':
    main()
