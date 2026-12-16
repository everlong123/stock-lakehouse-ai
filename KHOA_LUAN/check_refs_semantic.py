# -*- coding: utf-8 -*-
"""Kiem tra nghia nghiep tham chieu: noi dung cau phai phu hop voi muc dich
cua 'Bảng N' / 'Hình N' ma no tro toi.

Dung tu khoa dac trung cho tung muc dich, so sanh voi doan van ban
xung quanh tham chieu.
"""
# Trích câu chứa tham chiếu để kiểm tra nội dung câu có khớp hình hoặc bảng được dẫn.
import os
import re
from docx import Document
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

d = Document(DOC)
paras = d.paragraphs


# Chuyển kết quả của any về nơi gọi hàm.
def has_pageref(p):
    return any(f.get(qn('w:instr'), '').startswith('PAGEREF')
               for f in p._p.findall('.//' + qn('w:fldSimple')))


FIG_RE = re.compile(r"^Hình (\d+)\.\s+(.*)$")
TAB_RE = re.compile(r"^Bảng (\d+)\.\s+(.*)$")

fig_caps, tab_caps = {}, {}
for p in paras:
    t = p.text.strip()
    if has_pageref(p):
        continue
    mf = FIG_RE.match(t)
    mt = TAB_RE.match(t)
    if mf:
        fig_caps[int(mf.group(1))] = mf.group(2)
    elif mt:
        tab_caps[int(mt.group(1))] = mt.group(2)

# Tu khoa ky vong cho tung muc dich. Mot muc dich dat duoc gan tu khoa
# -> can it nhat mot tu khoa xuat hien trong doan chua tham chieu.
KEYWORDS_TAB = {
    1: ["tương tự", "ưu nhược", "so sánh hệ thống", "hệ thống tương tự"],
    2: ["công nghệ", "lựa chọn", "stack", "hạ tầng", "bảng công nghệ"],
    3: ["người dùng", "MySQL", "cơ sở dữ liệu quan hệ", "bảng dữ liệu"],
    4: ["lịch sử huấn luyện", "model", "mô hình", "huấn luyện"],
    5: ["kiểm định chiến lược", "backtest", "kết quả kiểm định", "bảng dữ liệu"],
    6: ["đặc trưng", "đầu vào", "feature"],
    7: ["chỉ số đánh giá", "bốn chỉ số", "MAE", "RMSE", "hồi quy"],
    8: ["công thức", "năm chỉ số", "sharpe", "drawdown", "tính"],
    9: ["công cụ", "tool", "17 công cụ"],
    10: ["quyết định thiết kế", "trọng yếu", "bằng chứng kèm"],
    11: ["hạ tầng", "thành phần hạ tầng", "máy chủ", "MinIO"],
    12: ["mã nguồn", "gói", "package", "trách nhiệm"],
    13: ["bảy lớp", "cổng chất lượng", "lớp kiểm tra", "chất lượng"],
    14: ["giao diện", "bảy trang", "trang"],
    15: ["tối ưu hiệu năng", "biện pháp tối ưu", "tối ưu", "số đo hiệu năng"],
    16: ["thời gian thực thi", "độ trễ", "latency", "tác vụ chính"],
    17: ["đánh giá ba mô hình", "tập kiểm tra", "AAPL", "sai số"],
    18: ["walk-forward", "cửa sổ", "kiểm định trên AAPL", "overfitting"],
    19: ["bộ kiểm thử", "kiểm thử tự động", "pytest", "nhóm nội dung"],
    20: ["giao cắt đường trung bình", "backtest", "chiến lược trên AAPL", "AAPL"],
    21: ["đa mã", "102 mã", "14 nhóm", "kết quả tổng hợp", "kiểm định"],
    22: ["giới hạn", "hướng mở rộng", "hạn chế"],
    23: ["chất lượng", "lớp", "hành động tương ứng", "trạng thái"],
    24: ["mục tiêu", "tổng hợp kết quả đánh giá", "trạng thái đạt"],
    25: ["hướng phát triển", "phát triển tiếp", "tương lai"],
    26: ["mã nguồn", "đồ án", "bản đồ", "đối chiếu", "phần trình bày"],
    27: ["mục tiêu", "truy vết", "bằng chứng", "đối chiếu"],
    28: ["phân bố", "chương", "hình ảnh và bảng biểu", "định mốc"],
}

KEYWORDS_FIG = {
    1: ["kiến trúc tổng thể", "kiến trúc"],
    2: ["rò rỉ", "ba lớp", "bảo vệ"],
    3: ["use case", "sơ đồ"],
    4: ["medallion", "ba tầng", "luồng dữ liệu"],
    5: ["trợ lý AI", "câu hỏi", "truy vết"],
    6: ["kiến trúc", "môi trường vận hành", "triển khai"],
    7: ["so sánh", "ba mô hình", "AAPL"],
    8: ["bar kế tiếp", "dòng thời gian", "thực thi"],
    9: ["walk-forward", "cửa sổ trượt"],
    10: ["trợ lý AI", "quy trình", "câu hỏi"],
    11: ["so sánh", "ba mô hình", "đường cơ sở"],
    12: ["giá trị danh mục", "mua và giữ"],
    13: ["đối chiếu", "một mã", "đa mã"],
    14: ["phân phối", "102 mã", "14 nhóm"],
    15: ["chênh lệch", "nhóm thị trường"],
    16: ["bảy lớp", "chất lượng", "trạng thái tức thời"],
}

body_start = 0
for i, p in enumerate(paras):
    if p.text.strip().upper().startswith("PHẦN MỞ ĐẦU"):
        body_start = i
        break

issues = []
for i, p in enumerate(paras[body_start:], body_start):
    t = p.text.strip()
    # Bo qua chinh dong caption
    if FIG_RE.match(t) or TAB_RE.match(t):
        continue
    for m in re.finditer(r"(Bảng|Hình)\s+(\d+)", t):
        kind, n = m.group(1), int(m.group(2))
        store = tab_caps if kind == "Bảng" else fig_caps
        target = store.get(n)
        if target is None:
            issues.append((i, kind, n, "KHONG TON TAI", t))
            continue
        # Lay phan van ban xung quanh tham chieu (ca doan + doan truoc/sau)
        ctx = " ".join(paras[j].text for j in range(max(body_start, i - 1),
                                                 min(len(paras), i + 2)))
        kws = (KEYWORDS_TAB if kind == "Bảng" else KEYWORDS_FIG).get(n, [])
        if kws and not any(k.lower() in ctx.lower() for k in kws):
            issues.append((i, kind, n, target, t[:100]))

print("=" * 80)
print("KIEM TRA NGHIA NGHiep THAM CHIEU")
print("=" * 80)
if not issues:
    print("  [OK] Tat ca tham chieu deu phu hop voi muc dich.")
else:
    print(f"  Co {len(issues)} tham chieu can xem lai:\n")
    for i, kind, n, target, ctx in issues:
        print(f"  - {kind} {n} -> [{target}]")
        print(f"      ctx: {ctx}")
print()
print("=" * 80)
print("KET QUA: " + ("PASS" if not issues else "REVIEW"))
print("=" * 80)
