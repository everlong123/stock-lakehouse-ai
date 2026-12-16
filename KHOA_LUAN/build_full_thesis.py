# -*- coding: utf-8 -*-
"""Ghep toan bo khoa luan tot nghiep HCMUTE - He thong Stock Lakehouse AI.

Chay:  python build_full_thesis.py
"""
# Ghép các phần nội dung theo thứ tự và chuẩn bị vị trí mục lục, danh mục trong bản hoàn chỉnh.
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from shared import T, doc, center, left, right, blank, field, FIG
from build_thesis import (build_cover, build_cover_sub, build_review_form,
                          build_acknowledgement)
from part2_frontmatter import (build_outline, build_toc, build_list_of_figures,
                               build_abbreviations)
from part2b_abstract import build_abstract
from part3_intro_ch1 import build_introduction, build_chapter1
from part4_ch2_ch3 import build_chapter2, build_chapter3
from part5_ch4_ch5 import build_chapter4, build_chapter5
from part6_ch6_conclusion import (build_chapter6, build_conclusion,
                                  build_references, build_appendix)


# Biến p giữ kết quả được chuyển về nơi gọi.
def _insert_placeholder():
    """Tao mot doan danh dau de danh muc hinh/bang chen vao sau."""
    p = doc.add_paragraph()
    p.add_run("[[DANH_MUC_HINH_BANG]]")
    return p


# Vòng for lấy lần lượt từng phần tử trong enumerate(children) và gán vào (i, el) để xử lý.
def _move_list_block(doc, marker_text, anchor_el, start_index):
    """Di chuyen khoi danh muc (sinh o cuoi tai lieu) den truoc marker.

    marker_text     : chuoi danh dau placeholder "[[DANH_MUC_HINH_BANG]]"
    anchor_el       : doan placeholder (se bi xoa sau khi chen)
    start_index     : chi so phan tu body ngay truoc khoi danh muc duoc sinh

    Tra ve True neu tim thay marker va chuyen thanh cong.
    """
    body = doc.element.body
    children = list(body)
    anchor = getattr(anchor_el, "_p", anchor_el)
    marker_idx = None
    for i, el in enumerate(children):
        if el.tag.endswith('}p') and marker_text in "".join(el.itertext()):
            marker_idx = i
            break
    if marker_idx is None:
        return False

    # Khoi danh muc: cac phan tu tu start_index den truoc <sectPr>
    # Trong biểu thức tạo tail, el lần lượt nhận từng phần tử của children[start_index:]. Phần if giữ lại
    # các phần tử thỏa điều kiện.
    tail = [el for el in children[start_index:]
            if not el.tag.endswith('}sectPr')]
    for el in tail:
        body.remove(el)
    for el in tail:
        anchor.addprevious(el)

    # Xoa marker
    body.remove(anchor)
    return True


# Biến out giữ kết quả được chuyển về nơi gọi.
def build_all():
    # --- Front matter (phan danh muc se duoc chen lai sau)
    build_cover()
    build_cover_sub()
    T.new_section(bordered=False)
    build_review_form("Giáo viên hướng dẫn")
    build_review_form("Giáo viên phản biện")
    build_acknowledgement()
    build_outline()

    toc_anchor = doc.add_paragraph()
    toc_anchor.add_run("[[MUC_LUC]]")

    # --- Muc vi tri danh muc hinh/bang (placeholder)
    anchor = _insert_placeholder()

    # --- Danh muc tu viet tat (nam sau danh muc hinh/bang)
    build_abbreviations()

    # --- Tom tat nam sau danh muc, truoc Phan mo dau (Mau-5)
    build_abstract()

    # So trang bat dau tu phan noi dung
    T.new_section(restart_page=True)

    # --- Main content
    build_introduction()
    build_chapter1()
    build_chapter2()
    build_chapter3()
    build_chapter4()
    build_chapter5()
    build_chapter6()
    build_conclusion()
    build_references()
    build_appendix()

    # --- Sinh danh muc hinh/bang tu noi dung that (dat them vao cuoi)
    toc_start = len(list(doc.element.body))
    build_toc()
    _move_list_block(doc, "[[MUC_LUC]]", toc_anchor, toc_start)

    list_start = len(list(doc.element.body))
    build_list_of_figures()
    _move_list_block(doc, "[[DANH_MUC_HINH_BANG]]", anchor, list_start)

    T.add_page_numbers()

    out = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")
    try:
        T.save(out)
    except PermissionError:
        out = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE_MOI.docx")
        T.save(out)
    return out


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    path = build_all()
    size = os.path.getsize(path) / 1024.0
    print(f"[OK] Da tao: {path}  ({size:.0f} KB)")
    print(f"     So hinh: {T.fig_no}   So bang: {T.tab_no}")
