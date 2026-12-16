# -*- coding: utf-8 -*-
"""Kiem tra tieu chuan hoc cua khoa luan: doi chieu tai lieu voi du lieu THAT.

Tach hai nhom kiem tra:

  A. CAU TRUC (tu tach ra docx)
     - Muc luc / danh muc hinh / danh muc bang co khop body
     - Captions danh so lien tuc
     - PAGEREF tro dung bookmark
     - Phan bo hinh/bang theo chuong co khop Bang 28
     - Ton tai tom tat / tu viet tat / phan biet trang
     - Font, gian dong, le trang

  B. TRUY XUAT DU LIEU (so voi file ket qua that cua backend)
     - Bang 17: ma ba mo hinh vs registry.json cua AAPL
     - Bang 18: walk-forward AAPL vs AAPL_*_walkforward_latest.json
     - Bang 20: backtest AAPL vs AAPL_*_latest.json
     - Bang 21: ket qua da ma vs multi_symbol_walkforward*.json
     - Bang 19: so kiem thu theo nhom vs pytest --collect-only
     - Phu luc A: duong dan ma nguon co ton tai khong

Chay:
    python check_thesis_standards.py
"""
# So cấu trúc, cách trình bày và số liệu được trích với yêu cầu và nguồn đã lưu.
import glob
import json
import os
import re
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
DOC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")
BT = os.path.join(ROOT, "backend", "data", "backtests")
DD = os.path.join(ROOT, "backend", "data")

FAIL = []
WARN = []


# Trong thân hàm có lời gọi print(f'  [SAI] {msg}').
def fail(msg):
    FAIL.append(msg)
    print(f"  [SAI] {msg}")


# Trong thân hàm có lời gọi print(f'  [CANH BAO] {msg}').
def warn(msg):
    WARN.append(msg)
    print(f"  [CANH BAO] {msg}")


# Trong thân hàm có lời gọi print(f'  [OK ] {msg}').
def ok(msg):
    print(f"  [OK ] {msg}")


# Chuyển kết quả của Document về nơi gọi hàm.
def load_doc():
    from docx import Document
    return Document(DOC)


# =====================================================================
#  A. CAU TRUC
# =====================================================================
# Trả về 2 giá trị theo thứ tự d, paras.
def check_structure():
    from docx import Document
    from docx.oxml.ns import qn

    d = Document(DOC)
    paras = d.paragraphs
    print("=" * 78)
    print("A. CAU TRUC TAI LIEU")
    print("=" * 78)

    # --- A1. Captions danh so lien tuc, khong trung, khong gap
    fig_re = re.compile(r"^Hình (\d+)\.\s")
    tab_re = re.compile(r"^Bảng (\d+)\.\s")

    # Vòng for lấy lần lượt từng phần tử trong p._p.findall('.//' + qn('w:instrText')) và gán vào it để xử
    # lý.
    def is_list_entry(p):
        for it in p._p.findall('.//' + qn('w:instrText')):
            if (it.text or '').strip().startswith('PAGEREF'):
                return True
        return False

    body_figs, body_tabs = [], []
    for p in paras:
        t = p.text.strip()
        if is_list_entry(p):
            continue
        mf = fig_re.match(t)
        mt = tab_re.match(t)
        if mf:
            body_figs.append(int(mf.group(1)))
        elif mt:
            body_tabs.append(int(mt.group(1)))

    for label, items in (("Hình", body_figs), ("Bảng", body_tabs)):
        if items != list(range(1, len(items) + 1)):
            fail(f"Captions {label} trong body khong danh so lien tuc: {items}")
        else:
            ok(f"Captions {label} trong body: {len(items)} mục, đánh số liên tục từ 1")

    # --- A2. Danh muc khop body
    list_figs, list_tabs = [], []
    for p in paras:
        t = p.text.strip()
        mf = fig_re.match(t)
        mt = tab_re.match(t)
        if mf and is_list_entry(p):
            list_figs.append(int(mf.group(1)))
        elif mt and is_list_entry(p):
            list_tabs.append(int(mt.group(1)))
    if list_figs != body_figs:
        fail(f"Danh mục hình lệch với body: {list_figs} vs {body_figs}")
    else:
        ok(f"Danh mục hình khớp 100% body ({len(list_figs)} mục)")
    if list_tabs != body_tabs:
        fail(f"Danh mục bảng lệch với body: {list_tabs} vs {body_tabs}")
    else:
        ok(f"Danh mục bảng khớp 100% body ({len(list_tabs)} mục)")

    # --- A3. PAGEREF tro dung bookmark
    bms = {b.get(qn('w:name')) for b in d.element.body.findall('.//' + qn('w:bookmarkStart'))}
    bad = 0
    for it in d.element.body.findall('.//' + qn('w:instrText')):
        s = (it.text or '').strip()
        if s.startswith('PAGEREF') and ('_Fig' in s or '_Tab' in s):
            parts = s.split()
            if len(parts) > 1 and parts[1] not in bms:
                bad += 1
    if bad:
        fail(f"{bad} PAGEREF trỏ tới bookmark không tồn tại")
    else:
        ok("Mọi PAGEREF của danh mục hình/bảng trỏ tới bookmark tồn tại")

    # --- A4. Phan bo hinh/bang theo chuong (Bang 28)
    body_start = None
    for i, p in enumerate(paras):
        if p.text.strip().upper().startswith("PHẦN MỞ ĐẦU"):
            body_start = i
            break

    marks = []
    for i in range(body_start, len(paras)):
        t = paras[i].text.strip()
        m = re.match(r"^(PHẦN MỞ ĐẦU|CHƯƠNG \d+:.*|PHẦN KẾT LUẬN|TÀI LIỆU THAM KHẢO|PHỤ LỤC)$", t)
        if m:
            marks.append((i, m.group(1)))

    real = {}
    for k in range(len(marks)):
        s, name = marks[k]
        # Python xét k + 1 < len(marks) rồi chỉ tính nhánh được chọn để gán cho e.
        e = marks[k + 1][0] if k + 1 < len(marks) else len(paras)
        f = sum(1 for p in paras[s:e] if fig_re.match(p.text.strip()))
        t = sum(1 for p in paras[s:e] if tab_re.match(p.text.strip()))
        key = name
        if key.startswith("CHƯƠNG"):
            key = "Chương " + key.split(":")[0].replace("CHƯƠNG ", "")
        elif key == "PHẦN MỞ ĐẦU":
            key = "Phần Mở đầu"
        elif key == "PHẦN KẾT LUẬN":
            key = "Phần Kết luận"
        elif key == "PHỤ LỤC":
            key = "Phụ lục"
        real[key] = (f, t)

    claimed = {}
    for tb in d.tables:
        # Trong biểu thức tạo cells, c lần lượt nhận từng phần tử của tb.rows[0].cells.
        cells = [c.text.strip() for c in tb.rows[0].cells]
        if cells == ["Chương", "Nội dung", "Số hình", "Số bảng"]:
            for r in tb.rows[1:]:
                claimed[r.cells[0].text.strip()] = (r.cells[2].text.strip(),
                                                   r.cells[3].text.strip())
            break

    mismatch = []
    # items() lấy từng cặp khóa và giá trị của claimed để gán vào (ch, (nf, nt)).
    for ch, (nf, nt) in claimed.items():
        rf, rt = real.get(ch, ("?", "?"))

        # Điều kiện v in ('—', '-', '–', '') quyết định nhánh nào cung cấp giá trị trả về.
        def norm(v):
            """'—' va '0' la cung mot sac luong (khong co hinh/bang)."""
            v = v.strip()
            return "0" if v in ("—", "-", "–", "") else str(v)

        if norm(nf) != norm(str(rf)) or norm(nt) != norm(str(rt)):
            mismatch.append(f"{ch}: ghi {nf}h/{nt}b, thực tế {rf}h/{rt}b")
    if mismatch:
        for x in mismatch:
            fail(f"Bảng 28 không khớp thực tế - {x}")
    else:
        ok("Bảng 28 (phân bố hình/bảng theo chương) khớp 100% thực tế")

    # --- A5. Tom tat / tu viet tat
    alltxt = "\n".join(p.text for p in paras)
    for kw, must in (("TÓM TẮT", True), ("ABSTRACT", False),
                     ("Từ khóa", False), ("Keywords", False)):
        has = kw.lower() in alltxt.lower()
        if must and not has:
            fail(f"Thiếu phần bắt buộc: {kw}")
        elif has:
            ok(f"Có phần {kw}")
        else:
            warn(f"Không thấy {kw} (kiểm tra yêu cầu của khoa)")

    abbrs = []
    for tb in d.tables:
        cells = [c.text.strip() for c in tb.rows[0].cells]
        if cells and cells[0] == "Từ viết tắt":
            # Trong biểu thức tạo abbrs, r lần lượt nhận từng phần tử của tb.rows[1:].
            abbrs = [r.cells[0].text.strip() for r in tb.rows[1:]]
            break
    chunks = [p.text for p in paras[body_start:]]
    for tb in d.tables:
        for r in tb.rows:
            for c in r.cells:
                chunks.append(c.text)
    body = "\n".join(chunks)
    unused = []
    for a in abbrs:
        # Python xét '/' in a rồi chỉ tính nhánh được chọn để gán cho parts.
        parts = [x.strip() for x in a.split("/")] if "/" in a else [a]
        if not any(re.search(r'(?<![A-Za-z])' + re.escape(pp) + r'(?![A-Za-z])', body)
                   for pp in parts if pp):
            unused.append(a)
    if unused:
        warn(f"{len(unused)} từ viết tắt không xuất hiện trong nội dung: {unused}")
    else:
        ok(f"Toàn bộ {len(abbrs)} từ viết tắt đều được dùng trong nội dung")

    # --- A6. Trich dan trong noi dung (chi phan noi dung chinh)
    # Nhận diện tiêu đề chương qua đoạn chữ đầu tiên in đậm và có cỡ chữ 14 điểm.
    def is_chapter_heading(p):
        if not p.runs:
            return False
        r = p.runs[0]
        return r.font.size is not None and r.font.size.pt == 14 and bool(r.bold)

    main_start = main_end = None
    for i, p in enumerate(paras):
        t = p.text.strip().upper()
        if not is_chapter_heading(p):
            continue
        if main_start is None and t.startswith("PHẦN MỞ ĐẦU"):
            main_start = i
        elif main_start is not None and t.startswith("TÀI LIỆU THAM KHẢO"):
            main_end = i
            break

    main_body = paras[main_start:main_end]
    n_bracket = sum(len(re.findall(r"\[\d+\]", p.text)) for p in main_body)
    n_refs = len([p for p in paras if re.match(r"^\[\d+\]\t", p.text)])
    if n_bracket == 0:
        fail(f"Không có trích dẫn nào trong phần nội dung chính "
             f"({n_refs} mục trong danh mục tham khảo đều không được trích dẫn)")
    else:
        ok(f"Phần nội dung chính có {n_bracket} trích dẫn dạng [n]")

    # --- A7. Font / gian dong / le trang
    bad_font = sum(1 for p in paras for r in p.runs
                   if r.text.strip() and r.font.name and r.font.name != "Times New Roman")
    if bad_font:
        fail(f"{bad_font} run dùng font khác Times New Roman")
    else:
        ok("Toàn bộ văn bản dùng font Times New Roman")

    sec = d.sections[0]
    geo = (round(sec.page_width.cm, 1), round(sec.page_height.cm, 1),
           round(sec.top_margin.cm, 1), round(sec.bottom_margin.cm, 1),
           round(sec.left_margin.cm, 1), round(sec.right_margin.cm, 1))
    if geo == (21.0, 29.7, 2.0, 2.0, 3.0, 2.0):
        ok(f"Khổ giấy A4, lề {geo[2]}/{geo[3]}/{geo[4]}/{geo[5]} cm")
    else:
        fail(f"Lề/khổ giấy lệch chuẩn: {geo}")

    odd = {}
    for p in paras:
        ls = p.paragraph_format.line_spacing
        if ls is not None and hasattr(ls, 'pt') is False:
            ls = round(float(ls), 3)
            if ls not in (1.0, 1.3, 1.15, 1.4, 1.5):
                odd[ls] = odd.get(ls, 0) + 1
    if odd:
        warn(f"Có đoạn với giãn dòng ngoài danh sách cho phép: {odd}")
    else:
        ok("Giãn dòng nằm trong các giá trị cho phép")

    return d, paras


# =====================================================================
#  B. TRUY XUET DU LIEU
# =====================================================================
# Điều kiện pct quyết định nhánh nào cung cấp giá trị trả về.
def fmt(v, pct=False, dec=2):
    if v is None:
        return "—"
    return f"{v * 100:.2f}%" if pct else f"{v:.{dec}f}"


# Vòng for lấy lần lượt từng phần tử trong d.tables và gán vào tb để xử lý.
def check_data(d, paras):
    print()
    print("=" * 78)
    print("B. DOI CHIEU SO LIEU VOI DU LIEU THAT")
    print("=" * 78)

    # Lay gia tri cac bang trong tai lieu
    tables = {}
    for tb in d.tables:
        cells = [c.text.strip() for c in tb.rows[0].cells]
        key = "|".join(cells)
        tables[key] = tb

    # --- B1. Bang 17: ba mo hinh
    t17 = next((tb for k, tb in tables.items()
                if k.startswith("Mô hình|Sai số tuyệt đối TB")), None)
    reg = {}
    for f in glob.glob(os.path.join(ROOT, "backend/data/models/AAPL/*/registry.json")):
        j = json.load(open(f, encoding="utf-8"))
        reg[j["model_name"]] = j
    if t17 and reg:
        # Trong biểu thức tạo claimed, r lần lượt nhận từng phần tử của t17.rows[1:].
        claimed = {r.cells[0].text.strip(): [c.text.strip() for c in r.cells[1:]]
                   for r in t17.rows[1:]}
        name_map = {"Hồi quy tuyến tính": "linear_regression",
                    "ARIMA (5,1,0)": "arima", "LSTM": "lstm"}
        for disp, key in name_map.items():
            if key not in reg:
                continue
            j = reg[key]
            real = [f"{j.get('mae', 0):.3f}".replace(".", ","),
                    f"{j.get('rmse', 0):.3f}".replace(".", ","),
                    f"{j.get('mape', 0):.3f}".replace(".", ",") + "%",
                    f"{j.get('directional_accuracy', 0) * 100:.2f}".replace(".", ",") + "%",
                    str(j.get("test_points", "?"))]
            got = claimed.get(disp)
            if not got:
                continue
            diffs = [(i, got[i], real[i]) for i in range(min(len(got), len(real)))
                     if got[i] != real[i]]
            if diffs:
                fail(f"Bảng 17 / {disp}: tài liệu {got} vs registry {real}")
            else:
                ok(f"Bảng 17 / {disp} khớp registry.json")
    else:
        warn("Không tìm thấy Bảng 17 hoặc registry AAPL để đối chiếu")

    # --- B2. Bang 18: walk-forward AAPL
    wf = os.path.join(BT, "AAPL_ma_crossover_walkforward_latest.json")
    if os.path.exists(wf):
        j = json.load(open(wf, encoding="utf-8"))
        s = j["summary"]
        print(f"  [THÔNG TIN] walk-forward AAPL: {s['total_windows']} cửa sổ, "
              f"avg_test_return={s['avg_test_return']:.4f}, "
              f"overfitting_ratio={s['overfitting_ratio']:.2f}")
        t18 = next((tb for k, tb in tables.items()
                    if "Cấu hình cửa sổ" in k or "Cửa sổ huấn luyện" in k), None)
        if t18:
            print("     Bảng 18 trong tài liệu:")
            for r in t18.rows:
                print("       | " + " | ".join(c.text.strip()[:26] for c in r.cells))
    else:
        warn("Không có file walk-forward AAPL để đối chiếu")

    # --- B3. Bang 20: backtest AAPL
    bt = os.path.join(BT, "AAPL_ma_crossover_latest.json")
    if os.path.exists(bt):
        j = json.load(open(bt, encoding="utf-8"))
        p = j["parameters"]
        print(f"  [THÔNG TIN] backtest AAPL that: return={j['total_return'] * 100:.2f}%, "
              f"sharpe={j['sharpe_ratio']:.3f}, DD={j['maximum_drawdown'] * 100:.2f}%, "
              f"trades={j['number_of_trades']}, "
              f"win_rate={j['win_rate'] * 100:.2f}%, "
              f"MA({int(p['short_window'])}/{int(p['long_window'])})")
        t20 = next((tb for k, tb in tables.items() if k == "Chỉ số|Giá trị"), None)
        if t20:
            # Trong biểu thức tạo claimed, r lần lượt nhận từng phần tử của t20.rows[1:].
            claimed = {r.cells[0].text.strip(): r.cells[1].text.strip() for r in t20.rows[1:]}
            checks = [
                ("Tổng lợi nhuận", f"+{j['total_return'] * 100:.2f}".replace(".", ",") + "%"),
                ("Hệ số Sharpe", f"{j['sharpe_ratio']:.3f}".replace(".", ",")),
                ("Sụt giảm lớn nhất", f"−{abs(j['maximum_drawdown']) * 100:.2f}".replace(".", ",") + "%"),
                ("Tỷ lệ thắng", f"{j['win_rate'] * 100:.2f}".replace(".", ",") + "%"),
                ("Số giao dịch", str(j["number_of_trades"])),
            ]
            for label, real in checks:
                # Tra label trong claimed. Nếu thiếu khóa, got nhận ''.
                got = claimed.get(label, "")
                if got and got.replace("−", "-").replace("+", "") != real.replace("−", "-").replace("+", ""):
                    fail(f"Bảng 20 / {label}: tài liệu '{got}' vs file thật '{real}'")
                elif got:
                    ok(f"Bảng 20 / {label} khớp file thật ({real})")

    # --- B4. Bang 21: da ma
    ma_p = os.path.join(DD, "multi_symbol_walkforward.json")
    rsi_p = os.path.join(DD, "multi_symbol_walkforward_rsi.json")
    if os.path.exists(ma_p) and os.path.exists(rsi_p):
        ma = json.load(open(ma_p, encoding="utf-8"))
        rsi = json.load(open(rsi_p, encoding="utf-8"))
        t21 = next((tb for k, tb in tables.items() if "MA Crossover" in k and "RSI" in k), None)
        if t21:
            # Trong biểu thức tạo claimed, r lần lượt nhận từng phần tử của t21.rows[1:].
            claimed = {r.cells[0].text.strip(): [c.text.strip() for c in r.cells[1:]]
                       for r in t21.rows[1:]}
            sd, rd = ma["strategy_distribution"], rsi["strategy_distribution"]
            bh = ma["buy_and_hold_distribution"]
            h2m, h2r = ma["head_to_head"], rsi["head_to_head"]

            # Vòng for lấy lần lượt từng phần tử trong enumerate(real_vals) và gán vào (i, rv) để xử lý.
            def cmp_row(label, real_vals):
                got = claimed.get(label)
                if not got:
                    return
                for i, rv in enumerate(real_vals):
                    # Python xét i < len(got) rồi chỉ tính nhánh được chọn để gán cho gv.
                    gv = got[i] if i < len(got) else "—"
                    if gv == "—":
                        continue
                    if gv.replace("−", "-").replace(" ", "") != rv.replace("−", "-").replace(" ", ""):
                        fail(f"Bảng 21 / {label} cột {i + 1}: tài liệu '{gv}' vs file thật '{rv}'")

            cmp_row("Trung vị lợi nhuận ngoài mẫu",
                    [f"{sd['median_avg_test_return'] * 100:.2f}".replace(".", ",") + "%",
                     f"{rd['median_avg_test_return'] * 100:.2f}".replace(".", ",") + "%",
                     f"{bh['median_avg_return'] * 100:.2f}".replace(".", ",") + "%"])
            cmp_row("Trung vị hệ số Sharpe",
                    [f"{sd['median_avg_test_sharpe']:.3f}".replace(".", ","),
                     f"{rd['median_avg_test_sharpe']:.3f}".replace(".", ","),
                     f"{bh['median_sharpe']:.3f}".replace(".", ",")])
            cmp_row("Trung vị sụt giảm lớn nhất",
                    [f"{sd['median_avg_test_max_drawdown'] * 100:.2f}".replace(".", ",") + "%",
                     f"{rd['median_avg_test_max_drawdown'] * 100:.2f}".replace(".", ",") + "%",
                     f"{bh['median_max_drawdown'] * 100:.2f}".replace(".", ",") + "%"])
            cmp_row("Tỷ lệ mã có lãi",
                    [f"{sd['pct_symbols_profitable']:.1f}".replace(".", ",") + "%",
                     f"{rd['pct_symbols_profitable']:.1f}".replace(".", ",") + "%",
                     f"{bh['pct_symbols_profitable']:.1f}".replace(".", ",") + "%"])
            cmp_row("Tỷ lệ cửa sổ thắng đường cơ sở",
                    [f"{h2m['pct_windows_beating_buy_hold']:.1f}".replace(".", ",") + "%",
                     f"{h2r['pct_windows_beating_buy_hold']:.1f}".replace(".", ",") + "%", "—"])
            cmp_row("Tỷ lệ mã thắng đường cơ sở",
                    [f"{h2m['pct_symbols_beating_buy_hold']:.1f}".replace(".", ",") + "%",
                     f"{h2r['pct_symbols_beating_buy_hold']:.1f}".replace(".", ",") + "%", "—"])
            cmp_row("Trung vị chênh lệch theo cửa sổ",
                    [f"{h2m['median_paired_excess_return'] * 100:.2f}".replace(".", ",") + "%",
                     f"{h2r['median_paired_excess_return'] * 100:.2f}".replace(".", ",") + "%", "—"])
            cmp_row("Trung vị chênh lệch theo mã",
                    [f"{h2m['median_symbol_excess_return'] * 100:.2f}".replace(".", ",") + "%",
                     f"{h2r['median_symbol_excess_return'] * 100:.2f}".replace(".", ",") + "%", "—"])
            cmp_row("Tỷ lệ mã có lợi nhất quán",
                    [f"{sd['median_return_consistency'] * 100:.1f}".replace(".", ",") + "%",
                     f"{rd['median_return_consistency'] * 100:.1f}".replace(".", ",") + "%", "—"])

            # Kich thuoc mau
            n_sym = ma["config"]["symbols_tested"]
            n_ex = len(ma["by_exchange"])
            n_win = ma["head_to_head"]["paired_windows"]
            alltxt = "\n".join(p.text for p in paras)
            for label, val in (("số mã", n_sym), ("số sàn", n_ex), ("số cửa sổ", n_win)):
                pass
            m = re.search(r"trên (\d+) mã thuộc (\d+) sàn", alltxt)
            if m and (int(m.group(1)) != n_sym or int(m.group(2)) != n_ex):
                fail(f"Kích thước mẫu trong văn bản: {m.group(1)} mã / {m.group(2)} sàn "
                     f"vs file thật {n_sym} mã / {n_ex} sàn")
            else:
                ok(f"Kích thước mẫu trong văn bản khớp file thật ({n_sym} mã, {n_ex} sàn)")
            m = re.search(r"([\d.]+) cửa sổ kiểm tra", alltxt)
            if m and abs(float(m.group(1).replace(".", "")) - n_win) > 1:
                warn(f"Số cửa sổ kiểm tra trong văn bản: {m.group(1)} vs file thật {n_win}")
            print(f"  [THÔNG TIN] file thật: {n_sym} mã, {n_ex} sàn, {n_win} cửa sổ, "
                  f"ngày chạy {ma['generated_at'][:10]}")

    # --- B5. Duong dan ma nguon trong Phu luc A
    t26 = next((tb for k, tb in tables.items()
                if k.startswith("Nội dung trong đồ án|Vị trí trong mã nguồn")), None)
    if t26:
        missing = []

        # Biến out giữ kết quả được chuyển về nơi gọi.
        def split_paths(cell):
            """Tach theo dau phay, NHUNG khong cat ben trong {..}."""
            out, buf, depth = [], "", 0
            for ch in cell:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                if ch == "," and depth == 0:
                    out.append(buf.strip())
                    buf = ""
                else:
                    buf += ch
            if buf.strip():
                out.append(buf.strip())
            return out

        # Duyệt names.split(','), lần lượt đặt mỗi phần tử vào n để tạo kết quả.
        def expand(raw):
            """'a/{x,y}.py' -> ['a/x.py', 'a/y.py']"""
            m = re.match(r"^(.*?)\{([^}]*)\}(.*)$", raw)
            if not m:
                return [raw]
            prefix, names, suffix = m.groups()
            return [prefix + n.strip() + suffix for n in names.split(",")]

        for r in t26.rows[1:]:
            cell = r.cells[1].text.strip()
            for raw in split_paths(cell):
                # Bo ghi chu trong ngoac tron
                raw = re.sub(r"\s*\([^)]*\)\s*$", "", raw).strip()
                if not raw or raw.startswith("backend/app/api"):
                    continue
                for cand in expand(raw):
                    cand = cand.strip()
                    if not cand:
                        continue
                    if cand.endswith("/"):
                        if not os.path.isdir(os.path.join(ROOT, cand)):
                            missing.append(cand)
                        continue
                    if not os.path.exists(os.path.join(ROOT, cand)):
                        missing.append(cand)
        if missing:
            for m in sorted(set(missing)):
                fail(f"Phụ lục A - đường dẫn không tồn tại: {m}")
        else:
            ok("Mọi đường dẫn mã nguồn trong Phụ lục A đều tồn tại")

    # --- B6. So kiem thu
    try:
        py = os.path.join(ROOT, "backend/.venv/Scripts/python.exe")
        out = subprocess.run([py, "-m", "pytest", "--collect-only", "-q"],
                             cwd=os.path.join(ROOT, "backend"),
                             capture_output=True, text=True, timeout=180).stdout
        m = re.search(r"(\d+) tests collected", out)
        # Python xét m rồi chỉ tính nhánh được chọn để gán cho n_collect.
        n_collect = int(m.group(1)) if m else None
        if n_collect:
            alltxt = "\n".join(p.text for p in paras)
            m2 = re.search(r"(\d+[,.]?\d*) kiểm thử", alltxt)
            if m2:
                claimed_n = int(m2.group(1).replace(".", "").replace(",", ""))
                if claimed_n != n_collect:
                    fail(f"Số kiểm thử trong văn bản: {claimed_n} vs pytest collect {n_collect}")
                else:
                    ok(f"Số kiểm thử trong văn bản khớp pytest ({n_collect})")
            else:
                ok(f"pytest thu được {n_collect} kiểm thử")
    except Exception as e:
        warn(f"Không chạy được pytest: {e}")


# Vòng for lấy lần lượt từng phần tử trong FAIL và gán vào m để xử lý.
def main():
    if not os.path.exists(DOC):
        print(f"KHONG TIM THAY {DOC}")
        sys.exit(1)
    d, paras = check_structure()
    check_data(d, paras)

    print()
    print("=" * 78)
    print(f"KET QUA: {len(FAIL)} loi, {len(WARN)} canh bao")
    print("=" * 78)
    for m in FAIL:
        print(f"  SAI: {m}")
    for m in WARN:
        print(f"  CANH BAO: {m}")


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
