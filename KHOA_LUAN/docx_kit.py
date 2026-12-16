# -*- coding: utf-8 -*-
"""Bo cuc + dinh dang van ban khoa luan theo Mau-5 cua Khoa CNTT HCMUTE.

Quy tac dinh dang (theo Mau-5-TrinhBay-KLTN.docx):
  - Kho A4, trang dung
  - Font: Times New Roman
  - Dhan dong: 1.5 lines
  - Le: tren 2cm, duoi 2cm, trai 3cm, phai 2cm
  - Danh so trang o giua duoi
  - Ten chuong: 14, in hoa, dam, canh giua
  - Tien muc muc 1: 13, in hoa, dam, canh trai
  - Tien muc muc 2: 13, chu thuong, dam, canh trai
  - Tien muc muc 3: 13, chu thuong, nghieng, canh trai
  - Noi dung: 13, normal, canh deu 2 ben
  - Ten khoa hoc: 13, nghieng, canh deu 2 ben
  - Bang: 12, normal, canh giua
  - Chuthich bang: 10, nghieng, canh giua, duoi bang
  - Ten bang: 11, dam, canh giua, tren bang
  - Ten hinh: 11, dam, canh giua, duoi hinh
  - Tai lieu tham khao: 11, thuong, canh trai
"""
# Tập trung định dạng trang, đoạn, trường Word và bảng để các chương dùng cùng quy cách.
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

FONT = "Times New Roman"

# ------------------------------------------------------------------ helpers


# Biến run giữ kết quả được chuyển về nơi gọi.
def _set_font(run, name=FONT, size=13, bold=False, italic=False, caps=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)
    if caps:
        c = OxmlElement("w:caps")
        c.set(qn("w:val"), "1")
        rpr.append(c)
    if color:
        run.font.color.rgb = RGBColor(*color)
    return run


# Biến p giữ kết quả được chuyển về nơi gọi.
def _spacing(p, line=1.5, before=0, after=0, first_indent=None, align=None):
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if first_indent is not None:
        pf.first_line_indent = Cm(first_indent)
    if align is not None:
        p.alignment = align
    return p


# Vòng for lấy lần lượt từng phần tử trong ('w:autoSpaceDE', 'w:autoSpaceDN') và gán vào tag để xử lý.
def _no_autospace(p):
    """Tat tu dong dieu chinh khoang cach Viet-Nam (autoSpaceDE/DN)."""
    ppr = p._element.get_or_add_pPr()
    for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
        el = OxmlElement(tag)
        el.set(qn("w:val"), "0")
        ppr.append(el)


# Biến p giữ kết quả được chuyển về nơi gọi.
def set_outline_level(p, level):
    """Gan 'cap muc muc' (0..8) cho doan, khong thay doi hinh thuc hien thi.

    Day la co che Word dung de truong TOC \\o "1-3" tim muc. Thay vi gan
    style Heading 1/2/3 (keo theo mau sac, font mac dinh cua Word), ta chi
    dat outline level truc tiep trong <w:pPr>. Nhu vay hinh thuc hien thi van
    dung 100% theo Mau-5 cua HCMUTE, con muc luc van sinh duoc.
    """
    ppr = p._element.get_or_add_pPr()
    for el in ppr.findall(qn("w:outlineLvl")):
        ppr.remove(el)
    el = OxmlElement("w:outlineLvl")
    el.set(qn("w:val"), str(int(level)))
    ppr.append(el)
    return p


# Biến rpr giữ kết quả được chuyển về nơi gọi.
def _field_rpr(size=13, bold=False, italic=False):
    """Tao <w:rPr> cho run cua truong (complex field)."""
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    rpr.append(rf)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rpr.append(sz)
    szcs = OxmlElement("w:szCs")
    szcs.set(qn("w:val"), str(int(size * 2)))
    rpr.append(szcs)
    if bold:
        rpr.append(OxmlElement("w:b"))
    if italic:
        rpr.append(OxmlElement("w:i"))
    return rpr


# Biến paragraph giữ kết quả được chuyển về nơi gọi.
def add_complex_field(paragraph, instr, placeholder="1", size=13, bold=False,
                      italic=False):
    """Them MOT truong 'complex field' vao paragraph.

    Cau truc chuan cua Word:
        <w:r><w:fldChar w:fldCharType="begin"/></w:r>
        <w:r><w:instrText xml:space="preserve"> INSTR </w:instrText></w:r>
        <w:r><w:fldChar w:fldCharType="separate"/></w:r>
        <w:r><w:t>placeholder</w:t></w:r>
        <w:r><w:fldChar w:fldCharType="end"/></w:r>

    Word giu nguyen cau truc nay khi mo va luu, nen nguoi dung van
    co the bam chuot phai > Update Field de cap nhat lai. Day la
    dinh dang bi Word "san doi" (w:fldSimple) khong ho tro.
    """
    p = paragraph._p

    # 1. fldChar begin
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "begin")
    fc.set(qn("w:dirty"), "true")
    r.append(fc)
    p.append(r)

    # 2. instrText
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr.strip()} "
    r.append(it)
    p.append(r)

    # 3. fldChar separate
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "separate")
    r.append(fc)
    p.append(r)

    # 4. ket qua tam thoi
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    t = OxmlElement("w:t")
    t.text = placeholder
    r.append(t)
    p.append(r)

    # 5. fldChar end
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "end")
    r.append(fc)
    p.append(r)

    return paragraph


# ------------------------------------------------------------------ document
# Lớp Thesis gom các thao tác như set_page_border, new_section, add_page_numbers vào cùng một kiểu đối
# tượng.
class Thesis:
    # Khi tạo đối tượng, __init__ khởi tạo các thuộc tính của riêng đối tượng đó, gồm self.doc,
    # self.fig_no, self.tab_no.
    def __init__(self):
        self.doc = Document()
        self._setup_styles()
        self._setup_page()
        self.fig_no = 0
        self.tab_no = 0
        self.chapter_no = 0
        self.fig_in_ch = 0
        self.tab_in_ch = 0
        self.content_section_index = None
        self.fig_list = []   # (so, ten)
        self.tab_list = []
        self.toc_list = []   # (level, text, bookmark)

    # ---- page setup
    # Đặt khổ giấy A4 theo chiều dọc rồi thiết lập các lề của trang trong tài liệu Word.
    def _setup_page(self):
        s = self.doc.sections[0]
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.orientation = WD_ORIENT.PORTRAIT
        # Bia (section 0): le trai = le phai de chu nam giua khung vien.
        # Than bai (new_section) van dung 3cm/2cm theo Mau-5.
        s.top_margin = Cm(2.0)
        s.bottom_margin = Cm(2.0)
        s.left_margin = Cm(2.5)
        s.right_margin = Cm(2.5)
        s.header_distance = Cm(1.2)
        s.footer_distance = Cm(1.2)

    # Trong thân hàm có lời gọi self._enable_update_fields().
    def _setup_styles(self):
        st = self.doc.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(13)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.element.rPr.rFonts.set(qn("w:cs"), FONT)
        pf = st.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.5
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        self._setup_toc_styles()
        self._setup_heading_styles()
        self._enable_update_fields()

    # Vòng for lấy lần lượt từng phần tử trong ('TOC 1', 'TOC 2', 'TOC 3', 'TOC 4', 'TOC Heading') và gán
    # vào name để xử lý.
    def _setup_toc_styles(self):
        """Ep font Times New Roman cho cac style muc luc (TOC1..TOC3, TOC Heading).

        Word mac dinh style "TOC 1".."TOC 3" dung font Cambria (serif co
        chu bien doi), khac Times New Roman ma HCMUTE quy dinh. Khi xuat PDF,
        muc luc se hien font Cambria -> khong dung mau.
        """
        for name in ("TOC 1", "TOC 2", "TOC 3", "TOC 4", "TOC Heading"):
            try:
                s = self.doc.styles[name]
            except KeyError:
                continue
            s.font.name = FONT
            s.font.size = Pt(13)
            rpr = s.element.get_or_add_rPr()
            rf = rpr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts")
                rpr.insert(0, rf)
            for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                rf.set(qn(a), FONT)
            spf = s.paragraph_format
            spf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
            spf.line_spacing = 1.5
            spf.space_after = Pt(0)
            spf.space_before = Pt(0)

    # Vòng for lấy lần lượt từng phần tử trong ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs') và gán vào a
    # để xử lý.
    def _setup_heading_styles(self):
        """Mau-5: H1 chuong; H2 muc 1; H3 muc 2; H4 muc 3. TenHinh/TenBang rieng, khong vao muc luc chuong."""
        specs = [
            ("Heading 1", 14, True, False, WD_ALIGN_PARAGRAPH.CENTER, 6, 12),
            ("Heading 2", 13, True, False, WD_ALIGN_PARAGRAPH.LEFT, 10, 6),
            ("Heading 3", 13, True, False, WD_ALIGN_PARAGRAPH.LEFT, 8, 4),
            ("Heading 4", 13, False, True, WD_ALIGN_PARAGRAPH.LEFT, 6, 3),
        ]
        for name, size, bold, italic, align, before, after in specs:
            try:
                s = self.doc.styles[name]
            except KeyError:
                continue
            s.font.name = FONT
            s.font.size = Pt(size)
            s.font.bold = bold
            s.font.italic = italic
            s.font.color.rgb = RGBColor(0, 0, 0)
            rpr = s.element.get_or_add_rPr()
            rf = rpr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts")
                rpr.insert(0, rf)
            for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                rf.set(qn(a), FONT)
            pf = s.paragraph_format
            pf.alignment = align
            pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
            pf.line_spacing = 1.5
            pf.space_before = Pt(before)
            pf.space_after = Pt(after)
            ppr = s.element.get_or_add_pPr()
            for old in ppr.findall(qn("w:outlineLvl")):
                ppr.remove(old)
            ol = OxmlElement("w:outlineLvl")
            ol.set(qn("w:val"), str(["Heading 1", "Heading 2", "Heading 3", "Heading 4"].index(name)))
            ppr.append(ol)
        self._add_named_style("TenHinh", 11, True, False, WD_ALIGN_PARAGRAPH.CENTER, 3, 8)
        self._add_named_style("TenBang", 11, True, False, WD_ALIGN_PARAGRAPH.CENTER, 8, 3)

    # Vòng for lấy lần lượt từng phần tử trong ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs') và gán vào a
    # để xử lý.
    def _add_named_style(self, name, size, bold, italic, align, before, after):
        styles = self.doc.styles
        try:
            s = styles[name]
        except KeyError:
            s = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.font.name = FONT
        s.font.size = Pt(size)
        s.font.bold = bold
        s.font.italic = italic
        s.font.color.rgb = RGBColor(0, 0, 0)
        rpr = s.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rf.set(qn(a), FONT)
        pf = s.paragraph_format
        pf.alignment = align
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.15
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        ppr = s.element.get_or_add_pPr()
        for old in ppr.findall(qn("w:outlineLvl")):
            ppr.remove(old)
        lvl = OxmlElement("w:outlineLvl")
        lvl.set(qn("w:val"), "9")
        ppr.append(lvl)

    # Vòng for lấy lần lượt từng phần tử trong settings.findall(qn('w:updateFields')) và gán vào old để xử
    # lý.
    def _enable_update_fields(self):
        """Word cap nhat TOC/PAGEREF khi mo file."""
        settings = self.doc.settings.element
        for old in settings.findall(qn("w:updateFields")):
            settings.remove(old)
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        settings.append(el)

    # Vòng for lấy lần lượt từng phần tử trong sect_pr.findall(qn('w:pgBorders')) và gán vào old để xử lý.
    def set_page_border(self, section=None, on=True):
        """Khung bia: vien kep quanh trang (Mau bìa HCMUTE)."""
        sec = section or self.doc.sections[0]
        sect_pr = sec._sectPr
        for old in sect_pr.findall(qn("w:pgBorders")):
            sect_pr.remove(old)
        if not on:
            return
        borders = OxmlElement("w:pgBorders")
        borders.set(qn("w:offsetFrom"), "page")
        for edge in ("top", "left", "bottom", "right"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "triple")
            el.set(qn("w:sz"), "24")
            el.set(qn("w:space"), "18")
            el.set(qn("w:color"), "1F4E79")
            borders.append(el)
        sect_pr.append(borders)

    # Biến sec giữ kết quả được chuyển về nơi gọi.
    def new_section(self, bordered=False, restart_page=False):
        """Ngat phan. restart_page=True: bat dau so trang 1 o phan noi dung."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.0)
        run = p.add_run()
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "page")
        run._r.append(br)
        self.doc.add_section()
        sec = self.doc.sections[-1]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.0)
        self.set_page_border(sec, on=bordered)
        if restart_page:
            sect_pr = sec._sectPr
            for old in sect_pr.findall(qn("w:pgNumType")):
                sect_pr.remove(old)
            pg = OxmlElement("w:pgNumType")
            pg.set(qn("w:start"), "1")
            sect_pr.append(pg)
            self.content_section_index = len(self.doc.sections) - 1
        return sec

    # ---- page number in footer (centered)
    # Vòng for lấy lần lượt từng phần tử trong enumerate(self.doc.sections) và gán vào (i, sec) để xử lý.
    def add_page_numbers(self, start=1, fmt="decimal"):
        start_i = self.content_section_index
        if start_i is None:
            start_i = 1
        for i, sec in enumerate(self.doc.sections):
            sec.footer.is_linked_to_previous = False
            p = sec.footer.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _spacing(p, line=1.0)
            if i >= start_i:
                p.paragraph_format.left_indent = Cm(-0.5)
                p.paragraph_format.right_indent = Cm(0.5)
            if i < start_i:
                continue
            add_complex_field(p, "PAGE", placeholder="1", size=11)

    # ---- page break
    # Trong thân hàm có lời gọi add_break(WD_BREAK.PAGE).
    def page_break(self):
        p = self.doc.add_paragraph()
        _spacing(p, line=1.0)
        p.add_run().add_break(WD_BREAK.PAGE)

    # ---- bookmarks (dung cho muc luc / danh muc hinh, bang)
    _bookmark_id = [1000]

    # Biến name giữ kết quả được chuyển về nơi gọi.
    def _add_bookmark(self, p, name):
        """Ghep bookmark quanh doan hien tai de PAGEREF tro dung trang."""
        self._bookmark_id[0] += 1
        bid = str(self._bookmark_id[0])
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), bid)
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), bid)
        ppr = p._p.get_or_add_pPr()
        ppr.addnext(start)
        p._p.append(end)
        return name

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def pageref(self, p, bookmark, size=13, bold=False):
        """Chen truong PAGEREF tro toi bookmark (so trang se tu cap nhat khi mo Word)."""
        add_complex_field(p, f'PAGEREF {bookmark} \\h', placeholder="1",
                          size=size, bold=bold)
        return p

    # ---- headings
    # Biến p giữ kết quả được chuyển về nơi gọi.
    def _register_toc(self, p, text, level):
        bm = f"_Toc{len(self.toc_list) + 1}"
        self._add_bookmark(p, bm)
        self.toc_list.append((level, text, bm))
        return p

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def chapter(self, text, page_break=True):
        """Ten chuong: 14 - in hoa - dam - canh giua. Heading 1 de muc luc bat."""
        import re
        m = re.search(r"CHƯƠNG\s+(\d+)", text, re.IGNORECASE)
        if m:
            self.chapter_no = int(m.group(1))
            self.fig_in_ch = 0
            self.tab_in_ch = 0
        if page_break:
            self.page_break()
        p = self.doc.add_paragraph(text, style="Heading 1")
        _spacing(p, line=1.5, before=6, after=12, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        for run in p.runs:
            _set_font(run, size=14, bold=True)
        set_outline_level(p, 0)
        return p

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def h1(self, text):
        """Tien muc muc 1: 13 - in hoa - dam - canh trai. Heading 2."""
        p = self.doc.add_paragraph(text, style="Heading 2")
        _spacing(p, line=1.5, before=10, after=6, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        for run in p.runs:
            _set_font(run, size=13, bold=True)
        set_outline_level(p, 1)
        return p

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def h2(self, text, outline=True):
        """Tien muc muc 2: 13 - chu thuong - dam - canh trai. Heading 3."""
        p = self.doc.add_paragraph(text, style="Heading 3" if outline else "Normal")
        _spacing(p, line=1.5, before=8, after=4, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        for run in p.runs:
            _set_font(run, size=13, bold=True)
        if outline:
            set_outline_level(p, 2)
        return p

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def h3(self, text, outline=True):
        """Tien muc muc 3 (Mau-5): 13 nghieng, Heading 4."""
        p = self.doc.add_paragraph(text, style="Heading 4" if outline else "Normal")
        _spacing(p, line=1.5, before=6, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        for run in p.runs:
            _set_font(run, size=13, italic=True, bold=False)
        if outline:
            set_outline_level(p, 3)
        return p

    # Chuyển kết quả của self.chapter về nơi gọi hàm.
    def part_title(self, text, page_break=True):
        """Tieu de phan (Mo dau, Tom tat, Ket luan) — Heading 1, vao muc luc."""
        return self.chapter(text, page_break=page_break)

    # ---- body
    # Biến para giữ kết quả được chuyển về nơi gọi.
    def p(self, text, indent=1.0, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=13, bold=False,
          italic=False, before=0, after=0, line=1.5):
        """Noi dung: 13 - normal - canh deu 2 ben."""
        para = self.doc.add_paragraph()
        _spacing(para, line=line, before=before, after=after,
                 first_indent=indent, align=align)
        _no_autospace(para)
        _set_font(para.add_run(text), size=size, bold=bold, italic=italic)
        return para

    # Biến para giữ kết quả được chuyển về nơi gọi.
    def p_rich(self, parts, indent=1.0, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=13,
               before=0, after=0, line=1.5):
        """Doan van nhieu doan run: parts = [(text, {'bold':..,'italic':..}), ...]"""
        para = self.doc.add_paragraph()
        _spacing(para, line=line, before=before, after=after,
                 first_indent=indent, align=align)
        _no_autospace(para)
        for text, fmt in parts:
            _set_font(para.add_run(text), size=fmt.get("size", size),
                      bold=fmt.get("bold", False), italic=fmt.get("italic", False))
        return para

    # Biến para giữ kết quả được chuyển về nơi gọi.
    def bullet(self, text, level=0, marker=None, size=13, bold=False, italic=False):
        """Danh sach: thut le theo cap."""
        marks = ["•", "–", "◦"]
        # Python xét marker rồi chỉ tính nhánh được chọn để gán cho m.
        m = marker if marker else marks[min(level, 2)]
        para = self.doc.add_paragraph()
        _spacing(para, line=1.5, before=0, after=0,
                 align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        _no_autospace(para)
        pf = para.paragraph_format
        pf.left_indent = Cm(1.0 + 0.75 * level)
        pf.first_line_indent = Cm(-0.55)
        _set_font(para.add_run(f"{m}\t"), size=size)
        _set_font(para.add_run(text), size=size, bold=bold, italic=italic)
        return para

    # Biến para giữ kết quả được chuyển về nơi gọi.
    def numbered(self, idx, text, size=13):
        para = self.doc.add_paragraph()
        _spacing(para, line=1.5, before=0, after=0,
                 align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        _no_autospace(para)
        pf = para.paragraph_format
        pf.left_indent = Cm(1.0)
        pf.first_line_indent = Cm(-1.0)
        _set_font(para.add_run(f"{idx}.\t"), size=size, bold=True)
        _set_font(para.add_run(text), size=size)
        return para

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def _caption_para(self, text, before, after):
        try:
            p = self.doc.add_paragraph(style="Caption")
        except KeyError:
            p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=before, after=after, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        for run in p.runs:
            run.text = ""
        _set_font(p.add_run(text), size=11, bold=True)
        return p

    def _seq_caption(self, prefix, seq_name, number, body, before, after):
        """Chu thich: Hình/Bảng chương.stt — mục lục lấy từ style TenHinh/TenBang."""
        # Python xét seq_name == 'Hinh' rồi chỉ tính nhánh được chọn để gán cho style_name.
        style_name = "TenHinh" if seq_name == "Hinh" else "TenBang"
        try:
            p = self.doc.add_paragraph(style=style_name)
        except KeyError:
            p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=before, after=after, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        for run in p.runs:
            run.text = ""
        _set_font(p.add_run(f"{prefix} {number}. {body}"), size=11, bold=True)
        return p

    # Chuyển kết quả của self._caption_para về nơi gọi hàm.
    def caption_above(self, text):
        """Ten bang khong SEQ (bang phu luc / ke hoach)."""
        return self._caption_para(text, 8, 3)

    # Chuyển kết quả của self._caption_para về nơi gọi hàm.
    def caption_below(self, text):
        """Ten hinh khong SEQ."""
        return self._caption_para(text, 3, 8)

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def note_below(self, text):
        """Chu thich bang: 10 - nghieng - canh giua - duoi bang."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=2, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        _set_font(p.add_run(text), size=10, italic=True)
        return p

    def figure(self, path, caption, width_cm=14.0, note=None):
        """Chen hinh + ten hinh duoi hinh. So theo chương.stt (vd. 3.1)."""
        self.fig_no += 1
        self.fig_in_ch += 1
        # Python xét self.chapter_no rồi chỉ tính nhánh được chọn để gán cho ch.
        ch = self.chapter_no if self.chapter_no else 1
        number = f"{ch}.{self.fig_in_ch}"
        body = caption.split(". ", 1)[1] if ". " in caption else caption
        p = self.doc.add_paragraph()
        _spacing(p, line=1.0, before=6, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.add_run().add_picture(path, width=Cm(width_cm))
        if note:
            self.note_below(note)
        cp = self._seq_caption("Hình", "Hinh", number, body, 3, 6)
        bm = f"_Fig{self.fig_no}"
        self._add_bookmark(cp, bm)
        self.fig_list.append((number, body, bm))
        return p

    # Biến t giữ kết quả được chuyển về nơi gọi.
    def table(self, headers, rows, caption, widths=None, size=12, note=None,
              numbered=True):
        """Bang: noi dung 12 - normal - canh giua; ten bang 11 dam tren bang.

        Tu dong danh so Bang N va ghi lai danh muc (tru khi numbered=False,
        dung cho cac bang o phan danh muc, khong dua vao danh muc bieu).
        """
        if numbered:
            self.tab_no += 1
            self.tab_in_ch += 1
            ch = self.chapter_no if self.chapter_no else 1
            number = f"{ch}.{self.tab_in_ch}"
            # Python xét '. ' in caption rồi chỉ tính nhánh được chọn để gán cho body.
            body = caption.split(". ", 1)[1] if ". " in caption else caption
            cp = self._seq_caption("Bảng", "Bang", number, body, 8, 3)
            bm = f"_Tab{self.tab_no}"
            self._add_bookmark(cp, bm)
            self.tab_list.append((number, body, bm))
        else:
            self.caption_above(caption)
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.style = "Table Grid"
        t.autofit = False
        hdr = t.rows[0].cells
        for i, htxt in enumerate(headers):
            hdr[i].text = ""
            para = hdr[i].paragraphs[0]
            _spacing(para, line=1.15, before=2, after=2, align=WD_ALIGN_PARAGRAPH.CENTER)
            _no_autospace(para)
            _set_font(para.add_run(htxt), size=size, bold=True)
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                para = cells[i].paragraphs[0]
                _spacing(para, line=1.15, before=2, after=2,
                         align=WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT)
                _no_autospace(para)
                _set_font(para.add_run(str(val)), size=size)
        usable = 16.0
        if widths:
            total = float(sum(widths))
            if total <= 0:
                widths = [usable / len(headers)] * len(headers)
            elif abs(total - usable) > 0.05:
                scale = usable / total
                # Trong biểu thức tạo widths, w lần lượt nhận từng phần tử của widths.
                widths = [round(w * scale, 2) for w in widths]
        else:
            widths = [round(usable / len(headers), 2)] * len(headers)
        tbl = t._tbl
        tbl_pr = tbl.tblPr
        if tbl_pr is None:
            tbl_pr = OxmlElement("w:tblPr")
            tbl.insert(0, tbl_pr)
        tbl_w = tbl_pr.find(qn("w:tblW"))
        if tbl_w is None:
            tbl_w = OxmlElement("w:tblW")
            tbl_pr.append(tbl_w)
        tbl_w.set(qn("w:w"), str(int(usable * 567)))
        tbl_w.set(qn("w:type"), "dxa")
        for r in t.rows:
            for i, w in enumerate(widths):
                r.cells[i].width = Cm(w)
        if note:
            self.note_below(note)
        else:
            sp = self.doc.add_paragraph()
            _spacing(sp, line=1.0, before=0, after=6)
        return t

    # Biến p giữ kết quả được chuyển về nơi gọi.
    def source(self, text):
        """Dong ghi chu nguon du lieu, nho, nghieng, canh phai."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=2, after=8, align=WD_ALIGN_PARAGRAPH.RIGHT)
        _no_autospace(p)
        _set_font(p.add_run(text), size=10, italic=True)
        return p

    # ---- reference
    # Biến p giữ kết quả được chuyển về nơi gọi.
    def reference(self, idx, text):
        """Tai lieu tham khao: 11 - thuong - canh trai."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.3, before=0, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        pf = p.paragraph_format
        pf.left_indent = Cm(1.0)
        pf.first_line_indent = Cm(-1.0)
        _set_font(p.add_run(f"[{idx}]\t"), size=11, bold=True)
        _set_font(p.add_run(text), size=11)
        return p

    # Biến path giữ kết quả được chuyển về nơi gọi.
    def save(self, path):
        self.doc.save(path)
        return path
