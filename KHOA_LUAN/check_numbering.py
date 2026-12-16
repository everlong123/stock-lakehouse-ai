# -*- coding: utf-8 -*-
"""Kiem tra danh muc hinh/bang va tinh trang danh so trong file .docx.

Phan biet ro:
  - Khoi DANH MUC (truoc phan noi dung): danh muc sinh tu dong.
  - Khoi NOI DUNG (tu "PHAN MO DAU" tro di): caption that cua Hinh/Bang.

Kiem tra:
  1. Danh muc hinh/bang co day du va dung thu tu so voi body.
  2. Caption trong body danh so lien tuc tu 1, khong trung, khong gap.
  3. Moi danh muc tro toi mot bookmark ton tai.
"""
# So các mục trong danh sách hình và bảng với cách đánh số trường SEQ của Word.
import os
import re
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs

FIG_RE = re.compile(r"^Hình (\d+)\.\s+(.*)$")
TAB_RE = re.compile(r"^Bảng (\d+)\.\s+(.*)$")


# Vòng for lấy lần lượt từng phần tử trong has_pageref và gán vào f để xử lý.
def is_list_entry(p):
    """Danh muc sinh tu dong: doan co PAGEREF va chu 'Hinh N.'/'Bang N.'."""
    has_pageref = p._p.findall('.//' + qn('w:fldSimple'))
    for f in has_pageref:
        if f.get(qn('w:instr'), '').startswith('PAGEREF'):
            return True
    for it in p._p.findall('.//' + qn('w:instrText')):
        if (it.text or '').strip().startswith('PAGEREF'):
            return True
    return False


list_figs, list_tabs = [], []
body_figs, body_tabs = [], []
for p in paras:
    t = p.text.strip()
    mf = FIG_RE.match(t)
    mt = TAB_RE.match(t)
    if mf:
        cap = mf.group(2)
        # Doan danh muc co them ket qua truong PAGEREF o cuoi (placeholder "1")
        if is_list_entry(p):
            cap = re.sub(r'\d+$', '', cap).strip()
            list_figs.append((int(mf.group(1)), cap))
        else:
            body_figs.append((int(mf.group(1)), cap))
    elif mt:
        cap = mt.group(2)
        if is_list_entry(p):
            cap = re.sub(r'\d+$', '', cap).strip()
            list_tabs.append((int(mt.group(1)), cap))
        else:
            body_tabs.append((int(mt.group(1)), cap))

fail = False


# Biến ok giữ kết quả được chuyển về nơi gọi.
def check_seq(name, items):
    global fail
    print("=" * 72)
    print(f"KIEM TRA DANH SO {name.upper()}")
    print("=" * 72)
    ok = True
    for i, (n, cap) in enumerate(items, 1):
        if n != i:
            ok = False
            print(f"  [SAI] expected {i}, got: {n}. {cap[:70]}")
    print(f"  -> {'OK' if ok else 'LOI'}  ({len(items)} muc)")
    if not ok:
        fail = True
    return ok


check_seq("danh muc hinh", list_figs)
check_seq("danh muc bang", list_tabs)
print()
check_seq("caption hinh trong body", body_figs)
check_seq("caption bang trong body", body_tabs)

# Danh muc phai khop hoan toan voi body
print()
if len(list_figs) != len(body_figs):
    print(f"  [SAI] So muc danh muc hinh ({len(list_figs)}) != so caption body ({len(body_figs)})")
    fail = True
elif [c for _, c in list_figs] != [c for _, c in body_figs]:
    print("  [SAI] Noi dung danh muc hinh khong khop caption body")
    fail = True
else:
    print("  [OK] Danh muc hinh khop 100% voi caption body")

if len(list_tabs) != len(body_tabs):
    print(f"  [SAI] So muc danh muc bang ({len(list_tabs)}) != so caption body ({len(body_tabs)})")
    fail = True
elif [c for _, c in list_tabs] != [c for _, c in body_tabs]:
    print("  [SAI] Noi dung danh muc bang khong khop caption body")
    fail = True
else:
    print("  [OK] Danh muc bang khop 100% voi caption body")

# Trang danh muc
n_list_fig = len([p for p in paras if p.text.strip().startswith("DANH MỤC CÁC HÌNH ẢNH")])
n_list_tab = len([p for p in paras if p.text.strip().startswith("DANH MỤC CÁC BẢNG BIỂU")])
print()
print(f"- Trang danh muc hinh: {n_list_fig} (mong doi 1)")
print(f"- Trang danh muc bang: {n_list_tab} (mong doi 1)")
if n_list_fig != 1 or n_list_tab != 1:
    fail = True

# Marker con lai?
# Trong biểu thức tạo left, p lần lượt nhận từng phần tử của paras. Phần if giữ lại các phần tử thỏa điều
# kiện.
left = [p.text.strip() for p in paras if "DANH_MUC_HINH_BANG" in p.text]
print(f"- Marker thua con lai: {len(left)} (mong doi 0)")
if left:
    fail = True

# Bookmark check
bms = d.element.body.findall('.//' + qn('w:bookmarkStart'))
# Trong biểu thức tạo names, b lần lượt nhận từng phần tử của bms.
names = [b.get(qn('w:name')) for b in bms]
# Trong biểu thức tạo fig_bms, n lần lượt nhận từng phần tử của names. Phần if giữ lại các phần tử thỏa
# điều kiện.
fig_bms = [n for n in names if n and n.startswith('_Fig')]
# Trong biểu thức tạo tab_bms, n lần lượt nhận từng phần tử của names. Phần if giữ lại các phần tử thỏa
# điều kiện.
tab_bms = [n for n in names if n and n.startswith('_Tab')]
print(f"- Bookmark hinh: {len(fig_bms)}   Bookmark bang: {len(tab_bms)}")
if len(fig_bms) != len(body_figs) or len(tab_bms) != len(body_tabs):
    print("  [SAI] So bookmark khong khop so caption")
    fail = True

refs = d.element.body.findall('.//' + qn('w:fldSimple'))
# Trong biểu thức tạo pagerefs, f lần lượt nhận từng phần tử của refs. Phần if giữ lại các phần tử thỏa
# điều kiện.
pagerefs = [f for f in refs if f.get(qn('w:instr'), '').startswith('PAGEREF')]
# Trong biểu thức tạo tocs, f lần lượt nhận từng phần tử của refs. Phần if giữ lại các phần tử thỏa điều
# kiện.
tocs = [f for f in refs if f.get(qn('w:instr'), '').startswith('TOC')]

# Complex fields: <w:instrText> chua lenh
instr_texts = [it.text or '' for it in d.element.body.findall('.//' + qn('w:instrText'))]
# Trong biểu thức tạo pageref_instrs, s lần lượt nhận từng phần tử của instr_texts. Phần if giữ lại các
# phần tử thỏa điều kiện.
pageref_instrs = [s for s in instr_texts if s.strip().startswith('PAGEREF')]
# Trong biểu thức tạo toc_instrs, s lần lượt nhận từng phần tử của instr_texts. Phần if giữ lại các phần
# tử thỏa điều kiện.
toc_instrs = [s for s in instr_texts if s.strip().startswith('TOC')]

n_pageref = len(pagerefs) + len(pageref_instrs)
n_toc = len(tocs) + len(toc_instrs)
print(f"- Truong PAGEREF (tong): {n_pageref}")
print(f"- Truong TOC: {n_toc}")
if n_toc != 1:
    print("  [SAI] So truong TOC khong dung 1")
    fail = True

bm_set = set(names)
bad = 0
for instr in [f.get(qn('w:instr'), '') for f in pagerefs] + pageref_instrs:
    parts = instr.split()
    bm = parts[1] if len(parts) > 1 else ''
    if bm not in bm_set:
        bad += 1
print(f"- PAGEREF tro toi bookmark khong ton tai: {bad} (mong doi 0)")
if bad:
    fail = True

# PAGEREF do Word sinh ra cho muc luc (tro toi cac bookmark _Toc...)
# -> khong keo vao so muc danh muc hinh/bang. Chi dem cac PAGEREF
#    tro toi _Fig* / _Tab* (danh muc hinh/bang) va kiểm tra ton tai.
figtab_refs = [s for s in pageref_instrs
               if "_Fig" in s or "_Tab" in s]
n_expected = len(body_figs) + len(body_tabs)
print(f"- PAGEREF tro toi Hinh/Bang: {len(figtab_refs)} (mong doi {n_expected})")
if len(figtab_refs) != n_expected:
    print("  [SAI] So PAGEREF cua danh muc hinh/bang khong khop")
    fail = True

toc_refs = len(pageref_instrs) - len(figtab_refs)
print(f"- PAGEREF do Word sinh cho muc luc: {toc_refs}")

# Kiem tra truong con "song" (fldChar begin/separate/end) - Word giu nguyen
fldchars = d.element.body.findall('.//' + qn('w:fldChar'))
kinds = {}
for fc in fldchars:
    k = fc.get(qn('w:fldCharType'), '?')
    kinds[k] = kinds.get(k, 0) + 1
print(f"- fldChar: {kinds} (mong doi begin/separate/end deu > 0)")
if not (kinds.get('begin', 0) and kinds.get('separate', 0) and kinds.get('end', 0)):
    print("  [SAI] Thieu cau truc complex field")
    fail = True

print()
print("=" * 72)
print("KET QUA: " + ("PASS" if not fail else "FAIL"))
print("=" * 72)
