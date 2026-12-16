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

# ---- Thong tin sinh vien (MOT THANH VIEN)
SV = [
    ("Phan Hoàng An", "22110095"),
]
GVHD = "ThS. Trần Quang Khải"
GVPB = "TS. Nguyễn Thành Sơn"
BOMON = "BỘ MÔN HỆ THỐNG THÔNG TIN"
KHOA = "KHOA CÔNG NGHỆ THÔNG TIN"
TRUONG = "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ KỸ THUẬT TP. HCM"
NGANH = "Công nghệ Thông tin"
DE_TAI = ("XÂY DỰNG NỀN TẢNG DATA LAKEHOUSE PHÂN TÍCH VÀ DỰ BÁO "
          "CHỨNG KHOÁN THỜI GIAN THỰC ỨNG DỤNG HỌC SÂU VÀ AI AGENT")
DE_TAI_CACH = ("Xây dựng nền tảng Data Lakehouse phân tích và dự báo "
               "chứng khoán thời gian thực ứng dụng học sâu và AI Agent")
THOI_GIAN = "TP. Hồ Chí Minh, tháng 12 năm 2026"
NGAY_KY = "TP. Hồ Chí Minh, ngày 11 tháng 12 năm 2026"
KHOA_LUAN = "KHÓA LUẬN TỐT NGHIỆP"
CHUYEN_NGANH = "Hệ thống thông tin"

T = Thesis()
doc = T.doc


# =====================================================================
#  BIEN SO TANG
# =====================================================================
# Biến r1 giữ kết quả được chuyển về nơi gọi.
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


# Biến p giữ kết quả được chuyển về nơi gọi.
def center(text, size=13, bold=False, italic=False, before=0, after=0, caps=False, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.CENTER,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


# Biến p giữ kết quả được chuyển về nơi gọi.
def left(text, size=13, bold=False, italic=False, before=0, after=0, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.LEFT,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


# Biến p giữ kết quả được chuyển về nơi gọi.
def right(text, size=13, bold=False, italic=False, before=0, after=0, line=1.5, indent=None):
    p = doc.add_paragraph()
    _spacing(p, line=line, before=before, after=after, align=WD_ALIGN_PARAGRAPH.RIGHT,
             first_indent=indent)
    _no_autospace(p)
    _set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


# Vòng for lấy lần lượt từng phần tử trong range(n) và gán vào _ để xử lý.
def blank(n=1, size=13):
    for _ in range(n):
        p = doc.add_paragraph()
        _spacing(p, line=1.5)


LOGO = os.path.join(FIG, "logo_truong.png")


# Biến p giữ kết quả được chuyển về nơi gọi.
def _cover_logo(width_cm=3.2):
    """Logo truong canh giua, dung tren bia chinh va bia phu (theo bai mau)."""
    p = doc.add_paragraph()
    _spacing(p, line=1.0, before=10, after=6, align=WD_ALIGN_PARAGRAPH.CENTER)
    _no_autospace(p)
    p.add_run().add_picture(LOGO, width=Cm(width_cm))
    return p


# =====================================================================
#  TRANG BIA CHINH
# =====================================================================
def _cover_date_bottom():
    """Địa điểm, thời gian sát lề dưới trang bìa."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tbl = doc.add_table(rows=1, cols=1)
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    tr = tbl.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    th = OxmlElement("w:trHeight")
    th.set(qn("w:val"), str(int(10.2 * 567)))
    th.set(qn("w:hRule"), "atLeast")
    trPr.append(th)
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    v = OxmlElement("w:vAlign")
    v.set(qn("w:val"), "bottom")
    tcPr.append(v)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(int(16.0 * 567)))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)
    p = cell.paragraphs[0]
    _spacing(p, line=1.15, before=0, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
    _no_autospace(p)
    _set_font(p.add_run(THOI_GIAN), size=13, bold=True)
    tblPr = tbl._tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl._tbl.insert(0, tblPr)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tblPr.append(borders)


# Vòng for lấy lần lượt từng phần tử trong SV và gán vào (name, mssv) để xử lý.
def build_cover():
    T.set_page_border(on=True)
    center(TRUONG, size=13, bold=True, before=6)
    center(KHOA, size=13, bold=True)
    _cover_logo()
    for name, mssv in SV:
        center(f"{name.upper()} – {mssv}", size=13, bold=True, before=10)
    center("ĐỀ TÀI", size=13, bold=True, before=12)
    center(DE_TAI, size=13, bold=True, before=4)
    center(KHOA_LUAN, size=16, bold=True, before=12)
    center("GIÁO VIÊN HƯỚNG DẪN:", size=13, bold=True, before=12)
    center(GVHD, size=13, bold=True, before=4)
    _cover_date_bottom()


# =====================================================================
#  TRANG BIA PHU
# =====================================================================
# Vòng for lấy lần lượt từng phần tử trong SV và gán vào (name, mssv) để xử lý.
def build_cover_sub():
    T.page_break()
    center(TRUONG, size=13, bold=True, before=6)
    center(KHOA, size=13, bold=True)
    _cover_logo()
    for name, mssv in SV:
        center(f"{name.upper()} – {mssv}", size=13, bold=True, before=10)
    center("ĐỀ TÀI", size=13, bold=True, before=12)
    center(DE_TAI, size=13, bold=True, before=4)
    center(KHOA_LUAN, size=16, bold=True, before=12)
    center("GIÁO VIÊN HƯỚNG DẪN:", size=13, bold=True, before=12)
    center(GVHD, size=13, bold=True, before=4)
    _cover_date_bottom()


# =====================================================================
#  PHIEU NHAN XET
# =====================================================================
# Trong thân hàm có lời gọi right('(Ký & ghi rõ họ tên)').
def build_review_form(kind="Giáo viên hướng dẫn"):
    T.page_break()
    # Python xét 'phản biện' in kind.lower() rồi chỉ tính nhánh được chọn để gán cho teacher.
    teacher = GVPB if "phản biện" in kind.lower() else GVHD
    center(TRUONG, size=12, bold=True)
    center("KHOA CNTT", size=12, bold=True)
    center("*******", size=12)
    center("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", size=12, bold=True)
    center("Độc lập – Tự do – Hạnh phúc", size=12, bold=True)
    center("*******", size=12)
    blank(1)
    center(f"PHIẾU NHẬN XÉT CỦA {kind.upper()}", size=13, bold=True)
    blank(1)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run(f"Họ và tên sinh viên: {SV[0][0]}"), size=13)
    _set_font(p.add_run("          MSSV: "), size=13)
    _set_font(p.add_run(SV[0][1]), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run("Ngành: "), size=13)
    _set_font(p.add_run(NGANH), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run("Tên đề tài: "), size=13)
    _set_font(p.add_run(DE_TAI_CACH), size=13)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    _set_font(p.add_run(f"{kind}: "), size=13)
    _set_font(p.add_run(teacher), size=13)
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
    right(NGAY_KY)
    blank(2)
    right(kind)
    right("(Ký & ghi rõ họ tên)")


# =====================================================================
#  LOI CAM ON
# =====================================================================
# Trong thân hàm có lời gọi right(SV[0][0]).
def build_acknowledgement():
    T.page_break()
    center("LỜI CẢM ƠN", size=14, bold=True)
    blank(1)
    T.p(
        f"Em cảm ơn thầy {GVHD} đã hướng dẫn khóa luận. Thầy góp ý từ lúc dựng "
        "môi trường đến lúc đọc số liệu. Phần walk-forward không đẹp, thầy vẫn "
        "bảo em giữ nguyên trong báo cáo.")
    T.p(
        "Em xin cảm ơn các thầy cô trong Khoa Công nghệ Thông tin đã truyền đạt "
        "những kiến thức nền tảng về cơ sở dữ liệu, phân tích dữ liệu, học máy và "
        "kiểm thử phần mềm. Em cũng cảm ơn các bạn cùng lớp đã thảo luận và hỗ trợ "
        "khi em thực hiện đề tài một mình.")
    T.p(
        "Em tự nhận thấy đề tài còn hạn chế, đặc biệt ở phạm vi dữ liệu và khả năng "
        "kiểm chứng trên thị trường Việt Nam do nguồn dữ liệu miễn phí. Những sai "
        "sót khó tránh khỏi với một khóa luận do một sinh viên thực hiện. Em mong "
        "nhận được ý kiến đóng góp từ quý thầy cô để hoàn thiện hơn.")
    T.p(
        "Một lần nữa, em xin chân thành cảm ơn thầy hướng dẫn và các thầy cô đã "
        "dẫn dắt em trong suốt thời gian học tập.")
    blank(1)
    right("Trân trọng,")
    right("Thành phố Hồ Chí Minh, tháng 12 năm 2026")
    right("Sinh viên thực hiện")
    right("")
    right(SV[0][0])
