# -*- coding: utf-8 -*-
"""Sinh file khoa luan tot nghiep HCMUTE - He thong Stock Lakehouse AI."""
# Tạo các trang mở đầu và định dạng những thành phần dùng chung của khóa luận.
import os
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from docx_kit import (Thesis, _set_font, _spacing, _no_autospace, FONT,
                      add_complex_field)

BASE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(BASE, "figures")

# ---- Thong tin sinh vien (SUA O DAY)
SV = [
    ("Nguyễn Văn A", "21110001"),
    ("Trần Thị B", "21110002"),
]
GVHD = "TS. NGUYỄN VĂN C"
BOMON = "BỘ MÔN CÔNG NGHỆ PHẦN MỀM"
KHOA = "KHOA CÔNG NGHỆ THÔNG TIN"
TRUONG = "TRƯỜNG ĐẠI HỌC SƯ PHẠM KỸ THUẬT TP. HCM"
DE_TAI = ("XÂY DỰNG NỀN TẢNG DATA LAKEHOUSE PHÂN TÍCH VÀ DỰ BÁO "
          "CHỨNG KHOÁN ỨNG DỤNG HỌC SÂU VÀ TRỢ LÝ AI")
THOI_GIAN = "TP. Hồ Chí Minh, tháng 6 năm 2026"
KHOA_LUAN = "KHÓA LUẬN TỐT NGHIỆP"
CHUYEN_NGANH = "Công nghệ Phần mềm"

T = Thesis()
doc = T.doc


# =====================================================================
#  BIEN SO TANG
# =====================================================================
def field(p, instr, placeholder="1", size=13, bold=False):
    r1 = p.add_run()
    _set_font(r1, size=size, bold=bold)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instr)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    rpr.append(rf)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rpr.append(sz)
    if bold:
        rpr.append(OxmlElement("w:b"))
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = placeholder
    r.append(t)
    fld.append(r)
    p._p.append(fld)
    return r1


def center(text, size=13, bold=False, italic=False, before=0, after=0, caps=False, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.CENTER,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


def left(text, size=13, bold=False, italic=False, before=0, after=0, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.LEFT,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


def right(text, size=13, bold=False, italic=False, before=0, after=0, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.RIGHT,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


def blank(n=1, size=13):
    for _ in range(n):
        p = doc.add_paragraph()
        _spacing(p, line=1.5)


# =====================================================================
#  TRANG BIA CHINH
# =====================================================================
def build_cover():
    blank(1)
    center(TRUONG, size=13, bold=True)
    center(KHOA, size=13, bold=True)
    center(BOMON, size=13, bold=True)
    blank(2)
    # Logo khoa (vi tri trung giua)
    center("", size=13)
    blank(1)
    for name, mssv in SV:
        center(f"{name} – {mssv}", size=13, bold=True, before=4)
    blank(2)
    center("ĐỀ TÀI:", size=13, bold=True)
    blank(1)
    center(DE_TAI, size=13, bold=True)
    blank(2)
    center(KHOA_LUAN, size=16, bold=True)
    blank(2)
    center("GIÁO VIÊN HƯỚNG DẪN:", size=13, bold=True)
    blank(1)
    center(GVHD, size=13, bold=True)
    blank(2)
    center(THOI_GIAN, size=13, bold=True)


# =====================================================================
#  TRANG BIA PHU
# =====================================================================
def build_cover_sub():
    T.page_break()
    blank(1)
    center(TRUONG, size=13, bold=True)
    center(KHOA, size=13, bold=True)
    center(BOMON, size=13, bold=True)
    blank(2)
    center("", size=13)
    blank(1)
    for name, mssv in SV:
        center(f"{name} – {mssv}", size=13, bold=True, before=4)
    blank(2)
    center("ĐỀ TÀI:", size=13, bold=True)
    blank(1)
    center(DE_TAI, size=13, bold=True)
    blank(2)
    center(KHOA_LUAN, size=16, bold=True)
    blank(2)
    center("GIÁO VIÊN HƯỚNG DẪN:", size=13, bold=True)
    blank(1)
    center(GVHD, size=13, bold=True)
    blank(2)
    center(THOI_GIAN, size=13, bold=True)


# =====================================================================
#  PHIEU NHAN XET
# =====================================================================
def build_review_form(kind="Giáo viên hướng dẫn"):
    T.page_break()
    center("ĐH SƯ PHẠM KỸ THUẬT TP.HCM", size=12, bold=True)
    center("KHOA CNTT", size=12, bold=True)
    center("*******", size=12)
    left("CỘNG HOÀ                                 XÃ HỘI CHỦ NGHĨA VIỆT NAM", size=11, bold=True)
    left("Độc                                        Độc lập – Tự do – Hạnh Phúc", size=11, bold=True)
    left("*******", size=11)
    blank(1)
    center(f"PHIẾU NHẬN XÉT CỦA {kind.upper()}", size=13, bold=True)
    blank(1)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run(f"Họ và tên sinh viên 1: {SV[0][0]}"), size=13)
    _set_font(p.add_run("          MSSV: "), size=13)
    _set_font(p.add_run(SV[0][1]), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run(f"Họ và tên sinh viên 2: {SV[1][0]}"), size=13)
    _set_font(p.add_run("          MSSV: "), size=13)
    _set_font(p.add_run(SV[1][1]), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run("Ngành: "), size=13)
    _set_font(p.add_run("Công nghệ Thông tin"), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run("Tên đề tài: "), size=13)
    _set_font(p.add_run(DE_TAI.title().replace("Xây Dựng", "Xây dựng").replace("Data Lakehouse", "Data Lakehouse")), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run(f"{kind}: "), size=13)
    _set_font(p.add_run(GVHD), size=13)
    blank(1)
    left("NHẬN XÉT", size=13, bold=True)
    left("1. Về nội dung đề tài và khối lượng thực hiện:", size=13)
    blank(2)
    left("2. Ưu điểm:", size=13)
    blank(2)
    left("3. Khuyết điểm:", size=13)
    blank(2)
    left("4. Đề nghị cho bảo vệ hay không?", size=13)
    left("5. Đánh giá loại:", size=13)
    left("6. Điểm:", size=13)
    blank(1)
    right("TP. Hồ Chí Minh, ngày …… tháng …… năm 2026")
    blank(2)
    right(kind)
    right("(Ký & ghi rõ họ tên)")


# =====================================================================
#  LOI CAM ON
# =====================================================================
def build_acknowledgement():
    T.page_break()
    center("LỜI CẢM ƠN", size=14, bold=True)
    blank(1)
    T.p(
        "Lời đầu tiên, nhóm em muốn gửi lời cảm ơn chân thành đến Thầy "
        f"{GVHD.replace('TS. ', '')}. Khóa luận tốt nghiệp này không chỉ là phần "
        "quan trọng cuối cùng trong chương trình học của nhóm em mà còn là cơ hội "
        "để nhóm em vận dụng toàn bộ những kiến thức đã tích lũy trong bốn năm "
        "học vào một bài toán có tính thực tiễn. Trong suốt quá trình thực hiện, "
        "thầy đã dành thời gian hướng dẫn nhóm em từ những bước thiết lập môi "
        "trường, thiết kế kiến trúc dữ liệu cho tới việc rà soát từng báo cáo "
        "kết quả đo được. Những góp ý sắc bén của thầy, đặc biệt là yêu cầu phải "
        "báo cáo trung thực cả những kết quả bất lợi, đã định hướng cho nhóm em "
        "thay đổi hoàn toàn cách tiếp cận khi xây dựng hệ thống.")
    T.p(
        "Nhóm em cũng xin cảm ơn các thầy cô trong Khoa Công nghệ Thông tin đã "
        "truyền đạt cho nhóm em những kiến thức nền tảng về cơ sở dữ liệu, phân "
        "tích dữ liệu lớn, học sâu và kiểm thử phần mềm. Mỗi buổi thực hành, "
        "mỗi bài tập lớn trong học kỳ đều là nền móng để nhóm em xây dựng được "
        "hệ thống có quy mô như hiện tại. Bên cạnh đó, nhóm em muốn gửi lời cảm "
        "ơn tới các bạn cùng lớp đã luôn sẵn sàng thảo luận, góp ý và hỗ trợ "
        "trong suốt quá trình làm đồ án – nhờ những trao đổi đó mà nhiều khó khăn "
        "kỹ thuật được giải quyết nhanh chóng hơn.")
    T.p(
        "Chúng em tự nhận thấy rằng trong quá trình thực hiện đề tài vẫn còn nhiều "
        "hạn chế, đặc biệt là ở phạm vi dữ liệu và khả năng kiểm chứng trên thị "
        "trường chứng khoán Việt Nam do những rào cản về nguồn dữ liệu miễn phí. "
        "Những sai sót là điều khó tránh khỏi đối với một đồ án do sinh viên tự thực "
        "hiện. Vì vậy, nhóm em rất mong nhận được sự thông cảm và những ý kiến "
        "đóng góp từ quý thầy cô để khóa luận của nhóm em được hoàn thiện và chính "
        "xác hơn.")
    T.p(
        "Một lần nữu, nhóm em xin chân thành cảm ơn Thầy và các thầy cô đã dình "
        "dắt nhóm em trong suốt thời gian học tập. Nhóm em sẽ cố gắng hơn nữa để "
        "xứng đáng với sự tin tưởng mà thầy đã gửi gắn cho nhóm em.")
    blank(1)
    right("Trân trọng,")
    right("Thành phố Hồ Chí Minh, ngày 28 tháng 6 năm 2026")
    right("Trưởng nhóm")
    right("")
    right(SV[0][0])
