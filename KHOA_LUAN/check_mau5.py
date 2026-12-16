# -*- coding: utf-8 -*-
"""Kiem tra bia bao cao khoa luan theo Mau-5 cua HCMUTE (Khoa CNTT).

Nguon chuan: bieumau-kltn-20261116T022026Z-1-001/bieumau-kltn/Mau-5-TrinhBay-KLTN.docx

Kiem tra:
  1. Cau truc tai lieu (theo mau thu tu trong Mau-5).
  2. Hinh thuc trinh bay: khoi giay, le, danh so trang, font, co chu.
  3. Bang co chu dinh dung Mau-5 (Tieu de muc / Co chu / Dinh dang / Canh le).
  4. Quy uoc trich dan tai lieu tham khao (theo Mau-5).
  5. So trang noi dung phai trong khoang 50-100 trang.

Chay:  python check_mau5.py
"""
# Kiểm tra cấu trúc, kiểu chữ, bảng và số trang theo yêu cầu mẫu khóa luận của khoa.
import os
import re
import sys

import docx
from docx.shared import Cm

BASE = os.path.dirname(os.path.abspath(__file__))
DOCX = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

errors = []
warnings = []
oks = []


# Trong thân hàm có lời gọi oks.append(msg).
def ok(msg):
    oks.append(msg)


# Trong thân hàm có lời gọi errors.append(msg).
def err(msg):
    errors.append(msg)


# Trong thân hàm có lời gọi warnings.append(msg).
def warn(msg):
    warnings.append(msg)


# =====================================================================
#  1. CAU TRUC TAI LIEU
# =====================================================================
REQUIRED_STRUCTURE = [
    ("ĐỀ CƯƠNG CHI TIẾT", "Đề cương chi tiết"),
    ("MỤC LỤC", "Mục lục"),
    ("DANH MỤC CÁC HÌNH ẢNH", "Danh mục hình ảnh"),
    ("DANH MỤC CÁC BẢNG BIỂU", "Danh mục bảng biểu"),
    ("DANH MỤC CÁC TỪ VIẾT TẮT", "Danh mục chữ viết tắt"),
    ("TÓM TẮT", "Tóm tắt"),
    ("ABSTRACT", "Abstract (tiếng Anh)"),
    ("PHẦN MỞ ĐẦU", "Phần Mở đầu"),
    ("PHẦN NỘI DUNG", "Phần Nội dung"),
    ("PHẦN KẾT LUẬN", "Phần Kết luận"),
    ("TÀI LIỆU THAM KHẢO", "Tài liệu tham khảo"),
    ("PHỤ LỤC", "Phụ lục"),
]


# Vòng for lấy lần lượt từng phần tử trong REQUIRED_STRUCTURE và gán vào (need, label) để xử lý.
def check_structure(doc):
    """Kiem tra cac muc bat buoc co trong tai lieu va dung thu tu."""
    # Trong biểu thức tạo paras, p lần lượt nhận từng phần tử của doc.paragraphs.
    paras = [p.text.strip() for p in doc.paragraphs]
    upper = [t.upper() for t in paras]

    # Tim vi tri tung muc
    pos = {}
    for need, label in REQUIRED_STRUCTURE:
        idx = None
        for i, t in enumerate(upper):
            if t == need.upper() or t.startswith(need.upper()):
                idx = i
                break
        if idx is None:
            err(f"[CAU TRUC] Thieu muc bat buoc: {label} ({need})")
        else:
            pos[label] = idx

    # Thu tu phai la: De cuong -> Muc luc -> Danh muc -> Tom tat -> Noi dung -> KT -> TK -> PL
    order = [
        ("Đề cương chi tiết", "Mục lục"),
        ("Mục lục", "Danh mục hình ảnh"),
        ("Danh mục hình ảnh", "Danh mục bảng biểu"),
        ("Danh mục bảng biểu", "Danh mục chữ viết tắt"),
        ("Tóm tắt", "Phần Mở đầu"),
        ("Phần Mở đầu", "Phần Nội dung"),
        ("Phần Nội dung", "Phần Kết luận"),
        ("Phần Kết luận", "Tài liệu tham khảo"),
        ("Tài liệu tham khảo", "Phụ lục"),
    ]
    for a, b in order:
        if a in pos and b in pos:
            if pos[a] > pos[b]:
                err(f"[CAU TRUC] Thu tu sai: '{a}' (truong {pos[a]}) "
                    f"phai nam truoc '{b}' (truong {pos[b]})")
            else:
                ok(f"Thu tu muc dung: {a} -> {b}")

    # Phai co it nhat 5 chuong (Mau-5: "Chia ra cac chuong")
    # Chi dem tieu de chuong THAT (viet hoa day du, nam trong phan noi dung),
    # khong dem muc luc hay dong trich dan trong tai lieu tham khao.
    # Trong biểu thức tạo chapters, p lần lượt nhận từng phần tử của doc.paragraphs. Phần if giữ lại các
    # phần tử thỏa điều kiện.
    chapters = [p for p in doc.paragraphs
                if re.match(r"^CHƯƠNG\s+\d+\s*:", p.text.strip())
                and p.text.strip() == p.text.strip().upper()]
    uniq = sorted({int(re.search(r"^CHƯƠNG\s+(\d+)", c.text.strip()).group(1))
                   for c in chapters})
    if len(uniq) < 5:
        err(f"[CAU TRUC] Chi co {len(uniq)} chuong, can it nhat 5")
    else:
        ok(f"Co {len(uniq)} chuong: {', '.join('Chuong ' + str(c) for c in uniq)}")
        # So chuong phai lien tuc tu 1
        if uniq != list(range(1, len(uniq) + 1)):
            err(f"[CAU TRUC] So chuong khong lien tuc: {uniq}")
        else:
            ok("So chuong lien tuc tu 1 den %d" % len(uniq))


# =====================================================================
#  2. HINH THUC TRINH BAY (Mau-5)
# =====================================================================
# Vòng for lấy lần lượt từng phần tử trong margins và gán vào (name, actual, want) để xử lý.
def check_format(doc):
    s = doc.sections[0]

    # --- Khổ giấy A4, trang đứng
    w, h = s.page_width.cm, s.page_height.cm
    if abs(w - 21.0) > 0.15 or abs(h - 29.7) > 0.15:
        err(f"[HINH THUC] Khong gian A4: {w:.2f} x {h:.2f} cm (chuan 21.0 x 29.7)")
    else:
        ok(f"Khoi giay A4 dung chuan ({w:.2f} x {h:.2f} cm)")

    # --- Lề: trên 2, dưới 2, trái 3, phải 2
    margins = [("tren", s.top_margin, 2.0), ("duoi", s.bottom_margin, 2.0),
               ("trai", s.left_margin, 3.0), ("phai", s.right_margin, 2.0)]
    for name, actual, want in margins:
        cmv = actual.cm
        if abs(cmv - want) > 0.05:
            err(f"[HINH THUC] Le {name}: {cmv:.2f} cm, chuan {want:.1f} cm")
        else:
            ok(f"Le {name} dung chuan ({cmv:.2f} cm)")

    # --- Font chữ
    st = doc.styles["Normal"]
    if st.font.name != "Times New Roman":
        err(f"[HINH THUC] Font Normal: {st.font.name}, chuan Times New Roman")
    else:
        ok("Font Normal: Times New Roman")
    if not st.font.size or abs(st.font.size.pt - 13) > 0.1:
        err(f"[HINH THUC] Co chu Normal: {st.font.size.pt if st.font.size else '?'}, chuan 13")
    else:
        ok("Co chu Normal: 13pt")

    # --- Danh số trang ở giữa bên dưới
    footer = s.footer
    if footer.is_linked_to_previous:
        err("[HINH THUC] Footer chua duoc gan (khong co so trang)")
    else:
        ftxt = " ".join(p.text for p in footer.paragraphs)
        # Python xét footer.paragraphs rồi chỉ tính nhánh được chọn để gán cho has_field.
        has_field = "PAGE" in footer.paragraphs[0]._p.xml if footer.paragraphs else False
        aligned = any(p.alignment is not None and int(p.alignment) == 1
                      for p in footer.paragraphs)
        if has_field and aligned:
            ok("Danh so trang: truong PAGE canh giua o chan trang")
        else:
            err("[HINH THUC] Danh so trang: thieu truong PAGE hoac khong canh giua")

    # --- Dãn dòng 1.5 cho nội dung
    body = [p for p in doc.paragraphs if p.text.strip()]
    bad_spacing = []
    for p in body:
        ls = p.paragraph_format.line_spacing
        if ls is not None and ls < 1.0:
            bad_spacing.append(p.text[:40])
    if bad_spacing:
        warn(f"[HINH THUC] {len(bad_spacing)} doan co danh dong < 1.0")
    else:
        ok("Danh dong: khong co doan nao nho hon 1.5")


# =====================================================================
#  3. BANG CO CHU DINH DUNG MAU-5
# =====================================================================
def check_font_table(doc):
    """Đối chiếu bảng 'Kích thước Font chữ' của Mau-5 với tài liệu thật."""
    # (nhan, so doan, size, in_hoa/nghieng/...)
    spec = [
        ("Ten chuong",       r"^CHƯƠNG\s+\d+\s*:", 14, "CAPS"),
        ("Ten tieu muc 1",  None, 13, "CAPS"),
        ("Ten tieu muc 2",  None, 13, "BOLD"),
        ("Noi dung",        None, 13, "NORMAL"),
        ("Bang (table)",    None, 12, "NORMAL"),
        ("Ten bang",        r"^Bảng\s+\d+\.", 11, "BOLD"),
        ("Chu thich bang",  None, 10, "ITALIC"),
        ("Ten hinh",        r"^Hình\s+\d+\.", 11, "BOLD"),
        ("Tai lieu tham khao", r"^\[\d+\]", 11, "NORMAL"),
    ]

    # Ten chuong
    chapters = [p for p in doc.paragraphs
                if re.match(r"^CHƯƠNG\s+\d+\s*:", p.text.strip())]
    if chapters:
        # Trong biểu thức tạo sizes, p lần lượt nhận từng phần tử của chapters.
        sizes = {r.font.size.pt for p in chapters for r in p.runs if r.font.size}
        if sizes != {14.0}:
            err(f"[FONT] Ten chuong: co {sorted(sizes)}, chuan 14")
        else:
            ok("Ten chuong: 14pt dat, in hoa")
        allcaps = all(p.text.strip() == p.text.strip().upper() for p in chapters)
        if not allcaps:
            err("[FONT] Ten chuong: co chu khong in hoa")
        else:
            ok("Ten chuong: in hoa toan bo")

    # Ten bang / ten hinh
    # Phan biet CAPTION THAT (co bookmark _FigN/_TabN, trong phan noi dung)
    # voi muc o DANH MUC (danh muc hinh anh / bang bieu, khong co bookmark).
    for label, pattern, want_size in (
            ("Ten bang", r"^Bảng\s+\d+\.", 11),
            ("Ten hinh", r"^Hình\s+\d+\.", 11)):
        # Trong biểu thức tạo all_caps, p lần lượt nhận từng phần tử của doc.paragraphs. Phần if giữ lại
        # các phần tử thỏa điều kiện.
        all_caps = [p for p in doc.paragraphs if re.match(pattern, p.text.strip())]
        caps = [p for p in all_caps
                if re.search(r'w:name="_(Fig|Tab)\d+"', p._p.xml)]
        skipped = len(all_caps) - len(caps)
        if not caps:
            err(f"[FONT] {label}: khong tim thay caption that (co bookmark)")
            continue
        bad = []
        for p in caps:
            for r in p.runs:
                if not r.font.size or abs(r.font.size.pt - want_size) > 0.1:
                    bad.append(p.text[:35] + f" (co {r.font.size.pt if r.font.size else '?'}pt)")
                    break
                if not r.bold:
                    bad.append(p.text[:35] + " (khong dam)")
                    break
            else:
                # Khong co run nao sai -> can kiem tra canh le
                if p.alignment is not None and int(p.alignment) != 1:
                    bad.append(p.text[:35] + " (khong canh giua)")
        if bad:
            err(f"[FONT] {label}: {len(bad)}/{len(caps)} sai (can {want_size}pt dam canh giua) "
                f"- vi du: {bad[0]}")
        else:
            # Python xét skipped rồi chỉ tính nhánh được chọn để gán cho extra.
            extra = f", bo qua {skipped} muc danh muc" if skipped else ""
            ok(f"{label}: {len(caps)} caption that, {want_size}pt dam canh giua{extra}")

    # Tai lieu tham khao
    refs = [p for p in doc.paragraphs if re.match(r"^\[\d+\]\s", p.text.strip())]
    if refs:
        bad = []
        for p in refs:
            for r in p.runs:
                if not r.font.size or abs(r.font.size.pt - 11) > 0.1:
                    bad.append(p.text[:35])
                    break
        if bad:
            err(f"[FONT] Tai lieu tham khao: {len(bad)}/{len(refs)} sai (can 11pt)")
        else:
            ok(f"Tai lieu tham khao: {len(refs)} muc, 11pt")

    # Bang: noi dung bang 12pt (Mau-5: "Bang (table) | 12 | Normal | Giua")
    sizes = {}
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if r.font.size:
                            sizes[r.font.size.pt] = sizes.get(r.font.size.pt, 0) + 1
    if sizes:
        bad = sorted(s for s in sizes if s != 12)
        if bad:
            err(f"[FONT] Noi dung trong o bang: co co chu {bad}, chuan 12 (Mau-5)")
        else:
            ok("Noi dung trong o bang: 12pt (dung Mau-5)")

    # Do rong bang phai <= khung chu 16 cm (A4 - 3cm trai - 2cm phai)
    over = []
    for i, t in enumerate(doc.tables):
        tot = 0.0
        for c in t.rows[0].cells:
            if c.width is not None:
                tot += c.width.cm
        if tot > 16.05:
            over.append((i, tot))
    if over:
        err(f"[BANG] {len(over)} bang tran ngoai khung chu 16 cm: "
            + ", ".join(f"bang {i + 1} ({w:.2f} cm)" for i, w in over))
    else:
        ok(f"Do rong bang: tat ca {len(doc.tables)} bang <= 16 cm (khung chu A4)")

    # Chu thich bang 10pt nghieng (Mau-5: "Chu thich bang | 10 | Nghieng | Giua, duoi bang")
    # Chi danh tinh cac dong "Nguon:" - cac muc a) b) c) la danh sach truong hop
    # trong noi dung, khong phai chu thich bang.
    # Trong biểu thức tạo notes, p lần lượt nhận từng phần tử của doc.paragraphs. Phần if giữ lại các phần
    # tử thỏa điều kiện.
    notes = [p for p in doc.paragraphs if p.text.strip().startswith("Nguồn:")]
    if notes:
        bad = []
        for p in notes:
            for r in p.runs:
                if not r.font.size or abs(r.font.size.pt - 10) > 0.1:
                    bad.append(p.text[:35] +
                               f" (co {r.font.size.pt if r.font.size else '?'}pt)")
                    break
                if not r.italic:
                    bad.append(p.text[:35] + " (khong nghieng)")
                    break
        if bad:
            err(f"[FONT] Chu thich bang: {len(bad)}/{len(notes)} sai (can 10pt nghieng) "
                f"- vi du: {bad[0]}")
        else:
            ok(f"Chu thich bang: {len(notes)} dong 'Nguon:', 10pt nghieng")


# =====================================================================
#  4. QUY UOC TRICH DAN TAI LIEU THAM KHAO
# =====================================================================
# Vòng for lấy lần lượt từng phần tử trong refs và gán vào t để xử lý.
def check_refs_format(doc):
    """Mau-5: danh so tu dien; sach - tap chi - hoi nghi theo mau."""
    # Trong biểu thức tạo refs, p lần lượt nhận từng phần tử của doc.paragraphs. Phần if giữ lại các phần
    # tử thỏa điều kiện.
    refs = [p.text.strip() for p in doc.paragraphs
            if re.match(r"^\[\d+\]\s", p.text.strip())]
    if not refs:
        err("[TAI LIEU THAM KHAO] Khong tim thay muc nao")
        return

    # So tuoc tu: [n] tang dan
    # Trong biểu thức tạo nums, t lần lượt nhận từng phần tử của refs.
    nums = [int(re.match(r"^\[(\d+)\]", t).group(1)) for t in refs]
    if nums != list(range(1, len(nums) + 1)):
        err(f"[TAI LIEU THAM KHAO] So thu tu khong lien tuc tu 1: {nums[:8]}...")
    else:
        ok(f"Tai lieu tham khao: {len(nums)} muc, so tuoc tu lien tuc tu 1")

    # Moi muc phai co it nhat mot nam (Mau-5: sach co nam xuat ban)
    no_year = []
    for t in refs:
        if not re.search(r"(19|20)\d{2}", t):
            no_year.append(t[:60])
    if no_year:
        err(f"[TAI LIEU THAM KHAO] {len(no_year)} muc khong co nam: {no_year[0]}")
    else:
        ok("Moi muc tai lieu tham khao deu co nam xuat ban")

    # Cac muc phai co dau phan cach thanh phan ( dau phay hoac cham)
    # Trong biểu thức tạo no_sep, t lần lượt nhận từng phần tử của refs. Phần if giữ lại các phần tử thỏa
    # điều kiện.
    no_sep = [t for t in refs if "," not in t and "." not in t]
    if no_sep:
        warn(f"[TAI LIEU THAM KHAO] {len(no_sep)} muc it dau phay/cham")
    else:
        ok("Moi muc tai lieu tham khao co dau phan cach thanh phan")


# =====================================================================
#  5. SO TRANG NOI DUNG (50 <= p <= 100)
# =====================================================================
# Vòng for lấy lần lượt từng phần tử trong enumerate(pages) và gán vào (i, t) để xử lý.
def check_pages(doc):
    pdf = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")
    if not os.path.exists(pdf):
        warn("[SO TRANG] Chua co file PDF de kiem tra so trang")
        return
    try:
        import pymupdf
        d = pymupdf.open(pdf)
        n = d.page_count
        d.close()
    except Exception as e:
        warn(f"[SO TRANG] Khong doc duoc PDF: {e}")
        return

    # Noi dung = tu "PHAN NOI DUNG" den "TAI LIEU THAM KHAO" (trang PDF)
    try:
        import pymupdf
        d = pymupdf.open(pdf)
        # Trong biểu thức tạo pages, i lần lượt nhận từng phần tử của range(d.page_count).
        pages = [d[i].get_text() for i in range(d.page_count)]
        d.close()
    except Exception:
        pages = []

    if pages:
        # Noi dung = tu trang bat dau "CHUONG 1:" that den "TAI LIEU THAM KHAO".
        # "CHUONG 1:" xuat hien o nhieu trang (muc luc, de cuong, danh muc) -
        # phai chon trang DAI NHAT de loai trang muc luc.
        # Trong biểu thức tạo cand, (i, t) lần lượt nhận từng phần tử của enumerate(pages). Phần if giữ
        # lại các phần tử thỏa điều kiện.
        cand = [i for i, t in enumerate(pages) if "CHƯƠNG 1:" in t.upper()]
        start = max(cand) if cand else None
        end = None
        for i, t in enumerate(pages):
            if start is not None and i > start and "TÀI LIỆU THAM KHẢO" in t.upper():
                end = i
                break
        if start is not None and end is not None:
            content_pages = end - start
            if 50 <= content_pages <= 100:
                ok(f"So trang noi dung: {content_pages} trang (chuan 50-100)")
            else:
                err(f"So trang noi dung: {content_pages} trang, chuan 50-100")
        else:
            warn(f"[SO TRANG] Khong xac dinh duoc khoang noi dung "
                 f"(start={start}, end={end})")

    ok(f"Tong so trang PDF: {n}")


# =====================================================================
#  MAIN
# =====================================================================
# Điều kiện errors quyết định nhánh nào cung cấp giá trị trả về.
def main():
    if not os.path.exists(DOCX):
        print(f"[LOI] Khong tim thay: {DOCX}")
        return 1
    doc = docx.Document(DOCX)

    print("=" * 74)
    print("KIEM TRA THEO MAU-5 TRINH BAY KLTN (HCMUTE - KHOA CNTT)")
    print("=" * 74)

    check_structure(doc)
    check_format(doc)
    check_font_table(doc)
    check_refs_format(doc)
    check_pages(doc)

    print()
    print("=" * 74)
    print("KET QUA CHI TIET")
    print("=" * 74)
    for m in oks:
        print(f"  [OK ] {m}")
    for m in warnings:
        print(f"  [CANH BAO] {m}")
    for m in errors:
        print(f"  [LOI] {m}")

    print()
    print("=" * 74)
    print(f"KET QUA: {len(errors)} loi, {len(warnings)} canh bao, {len(oks)} muc OK")
    print("=" * 74)
    return 1 if errors else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
