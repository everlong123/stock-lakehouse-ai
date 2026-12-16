# -*- coding: utf-8 -*-
"""Cap nhat ten truong, hoc vi GVHD va mau chu tren slide bao ve."""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.oxml.ns import qn

SRC = Path(__file__).with_name("Bao_ve_KLTN_Phan_Hoang_An_v2.pptx")
DST = Path(__file__).with_name("Bao_ve_KLTN_Phan_Hoang_An_v3.pptx")

TEXT_REPL = [
    (
        "TRƯỜNG ĐẠI HỌC SƯ PHẠM KỸ THUẬT TP. HỒ CHÍ MINH",
        "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ KỸ THUẬT TP. HCM",
    ),
    (
        "Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh",
        "Trường Đại học Công nghệ Kỹ thuật TP. HCM",
    ),
    ("Đại học Sư phạm Kỹ thuật", "Đại học Công nghệ Kỹ thuật"),
    ("SƯ PHẠM KỸ THUẬT", "CÔNG NGHỆ KỸ THUẬT"),
    (
        "phân tích và dự báo chứng khoán thời gian thực",
        "phân tích và dự báo chứng khoán thời gian thực",
    ),
    (
        "phân tích và dự báo chứng khoán",
        "phân tích và dự báo chứng khoán thời gian thực",
    ),
    ("ứng dụng học sâu và trợ lý AI", "ứng dụng học sâu và AI Agent"),
]

COLOR_MAP = {
    (0x48, 0x61, 0x6B): (0x1A, 0x35, 0x40),
    (0x28, 0x4F, 0x76): (0x0B, 0x5F, 0x8A),
    (0xBC, 0xDE, 0xD6): (0x2A, 0x8F, 0x7A),
    (0x17, 0x36, 0x48): (0x0E, 0x24, 0x33),
}


# Biến out giữ kết quả được chuyển về nơi gọi.
def patch_text(s):
    out = s
    for a, b in TEXT_REPL:
        out = out.replace(a, b)
    if "Trần Quang Khải" in out and "ThS. Trần Quang Khải" not in out:
        out = out.replace("Trần Quang Khải", "ThS. Trần Quang Khải")
    return out


# Đọc màu RGB của một đoạn chữ trong slide để thay những màu có trong bảng ánh xạ.
def recolor_run(run):
    try:
        color = run.font.color
    except Exception:
        return
    if color is None or color.type != MSO_COLOR_TYPE.RGB:
        return
    rgb = color.rgb
    key = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
    if key in COLOR_MAP:
        run.font.color.rgb = RGBColor(*COLOR_MAP[key])


# Vòng for lấy lần lượt từng phần tử trong tf.paragraphs và gán vào p để xử lý.
def walk_tf(tf):
    for p in tf.paragraphs:
        for run in p.runs:
            nt = patch_text(run.text)
            if nt != run.text:
                run.text = nt
            recolor_run(run)


# Vòng for lấy lần lượt từng phần tử trong prs.slides và gán vào slide để xử lý.
def main():
    prs = Presentation(str(SRC))
    n_slides = 0
    for slide in prs.slides:
        n_slides += 1
        for sh in slide.shapes:
            if sh.has_text_frame:
                walk_tf(sh.text_frame)
            if sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        walk_tf(cell.text_frame)
        if slide.has_notes_slide:
            walk_tf(slide.notes_slide.notes_text_frame)
    prs.save(str(DST))
    print("slides", n_slides, "saved", DST)


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
