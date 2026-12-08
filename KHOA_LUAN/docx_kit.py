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
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

FONT = "Times New Roman"

# ------------------------------------------------------------------ helpers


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


def _no_autospace(p):
    """Tat tu dong dieu chinh khoang cach Viet-Nam (autoSpaceDE/DN)."""
    ppr = p._element.get_or_add_pPr()
    for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
        el = OxmlElement(tag)
        el.set(qn("w:val"), "0")
        ppr.append(el)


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
    r.append(fc)
    p.append(r)

    # 2. instrText
    r = OxmlElement("w:r")
    r.append(_field_rpr(size, bold, italic))
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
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
class Thesis:
    def __init__(self):
        self.doc = Document()
        self._setup_styles()
        self._setup_page()
        self.fig_no = 0
        self.tab_no = 0
        self.fig_list = []   # (so, ten)
        self.tab_list = []

    # ---- page setup
    def _setup_page(self):
        s = self.doc.sections[0]
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.orientation = WD_ORIENT.PORTRAIT
        s.top_margin = Cm(2.0)
        s.bottom_margin = Cm(2.0)
        s.left_margin = Cm(3.0)
        s.right_margin = Cm(2.0)
        s.header_distance = Cm(1.2)
        s.footer_distance = Cm(1.2)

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

    # ---- page number in footer (centered)
    def add_page_numbers(self, start=1, fmt="decimal"):
        sec = self.doc.sections[0]
        sec.footer.is_linked_to_previous = False
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(p, line=1.0)
        add_complex_field(p, "PAGE", placeholder="1", size=11)

    # ---- page break
    def page_break(self):
        p = self.doc.add_paragraph()
        _spacing(p, line=1.0)
        p.add_run().add_break(WD_BREAK.PAGE)

    # ---- bookmarks (dung cho muc luc / danh muc hinh, bang)
    _bookmark_id = [1000]

    def _add_bookmark(self, p, name):
        """Ghep bookmark quanh doan hien tai de PAGEREF tro dung trang."""
        self._bookmark_id[0] += 1
        bid = str(self._bookmark_id[0])
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), bid)
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), bid)
        p._p.insert(0, start)
        p._p.append(end)
        return name

    def pageref(self, p, bookmark, size=13, bold=False):
        """Chen truong PAGEREF tro toi bookmark (so trang se tu cap nhat khi mo Word)."""
        add_complex_field(p, f'PAGEREF {bookmark} \\h', placeholder="1",
                          size=size, bold=bold)
        return p

    # ---- headings
    def chapter(self, text, page_break=True):
        """Ten chuong: 14 - in hoa - dam - canh giua."""
        if page_break:
            self.page_break()
        p = self.doc.add_paragraph()
        _spacing(p, line=1.5, before=6, after=12, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        _set_font(p.add_run(text), size=14, bold=True)
        set_outline_level(p, 0)          # muc 1 trong muc luc
        return p

    def h1(self, text):
        """Tien muc muc 1: 13 - in hoa - dam - canh trai."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.5, before=10, after=6, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        _set_font(p.add_run(text), size=13, bold=True)
        set_outline_level(p, 1)          # muc 2 trong muc luc
        return p

    def h2(self, text, outline=True):
        """Tien muc muc 2: 13 - chu thuong - dam - canh trai.

        outline=False: dung cho muc phu trong phan danh muc, khong dua
        vao muc luc chinh (tranh bi "Nhien vu cua KLTN" lot vao muc luc).
        """
        p = self.doc.add_paragraph()
        _spacing(p, line=1.5, before=8, after=4, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        _set_font(p.add_run(text), size=13, bold=True)
        if outline:
            set_outline_level(p, 2)      # muc 3 trong muc luc
        return p

    def h3(self, text):
        """Tien muc muc 3: 13 - chu thuong - nghieng - canh trai."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.5, before=6, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
        _no_autospace(p)
        _set_font(p.add_run(text), size=13, italic=True)
        set_outline_level(p, 3)          # muc 4 (TOC \o "1-3" se bo qua)
        return p

    # ---- body
    def p(self, text, indent=1.0, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=13, bold=False,
          italic=False, before=0, after=0, line=1.5):
        """Noi dung: 13 - normal - canh deu 2 ben."""
        para = self.doc.add_paragraph()
        _spacing(para, line=line, before=before, after=after,
                 first_indent=indent, align=align)
        _no_autospace(para)
        _set_font(para.add_run(text), size=size, bold=bold, italic=italic)
        return para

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

    def bullet(self, text, level=0, marker=None, size=13, bold=False, italic=False):
        """Danh sach: thut le theo cap."""
        marks = ["•", "–", "◦"]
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

    def caption_above(self, text):
        """Ten bang: 11 - dam - canh giua - tren bang."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=8, after=3, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        _set_font(p.add_run(text), size=11, bold=True)
        return p

    def caption_below(self, text):
        """Chu thich / ten hinh: 11 - dam - canh giua - duoi hinh."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=3, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        _set_font(p.add_run(text), size=11, bold=True)
        return p

    def note_below(self, text):
        """Chu thich bang: 10 - nghieng - canh giua - duoi bang."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=2, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
        _no_autospace(p)
        _set_font(p.add_run(text), size=10, italic=True)
        return p

    def figure(self, path, caption, width_cm=15.5, note=None):
        """Chen hinh + ten hinh duoi hinh. Tu dong danh so Hinh N."""
        self.fig_no += 1
        label = f"Hình {self.fig_no}"
        body = caption.split(". ", 1)[1] if ". " in caption else caption
        p = self.doc.add_paragraph()
        _spacing(p, line=1.0, before=8, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.add_run().add_picture(path, width=Cm(width_cm))
        if note:
            self.note_below(note)
        cp = self.caption_below(f"{label}. {body}")
        bm = f"_Fig{self.fig_no}"
        self._add_bookmark(cp, bm)
        self.fig_list.append((self.fig_no, body, bm))
        return p

    def table(self, headers, rows, caption, widths=None, size=12, note=None,
              numbered=True):
        """Bang: noi dung 12 - normal - canh giua; ten bang 11 dam tren bang.

        Tu dong danh so Bang N va ghi lai danh muc (tru khi numbered=False,
        dung cho cac bang o phan danh muc, khong dua vao danh muc bieu).
        """
        if numbered:
            self.tab_no += 1
            label = f"Bảng {self.tab_no}"
            body = caption.split(". ", 1)[1] if ". " in caption else caption
            cp = self.caption_above(f"{label}. {body}")
            bm = f"_Tab{self.tab_no}"
            self._add_bookmark(cp, bm)
            self.tab_list.append((self.tab_no, body, bm))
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
        if widths:
            for r in t.rows:
                for i, w in enumerate(widths):
                    r.cells[i].width = Cm(w)
        if note:
            self.note_below(note)
        else:
            sp = self.doc.add_paragraph()
            _spacing(sp, line=1.0, before=0, after=6)
        return t

    def source(self, text):
        """Dong ghi chu nguon du lieu, nho, nghieng, canh phai."""
        p = self.doc.add_paragraph()
        _spacing(p, line=1.15, before=2, after=8, align=WD_ALIGN_PARAGRAPH.RIGHT)
        _no_autospace(p)
        _set_font(p.add_run(text), size=10, italic=True)
        return p

    # ---- reference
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

    def save(self, path):
        self.doc.save(path)
        return path
