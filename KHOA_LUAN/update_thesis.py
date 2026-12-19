from __future__ import annotations

import os
import shutil
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


BASE = Path(__file__).resolve().parent
SOURCE = BASE / "KLTN_03.docx"
OUTPUT = BASE / "KLTN_03_hoan_thien.docx"


def set_paragraph_text(paragraph, text: str) -> None:
    """Replace visible paragraph text while keeping its paragraph style."""
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def paragraph_has_field(paragraph) -> bool:
    return any((node.text or "").strip().startswith(("PAGEREF", "TOC"))
               for node in paragraph._p.iter(qn("w:instrText")))


def replace_in_paragraph(paragraph, replacements: list[tuple[str, str]]) -> bool:
    # A TOC/PAGEREF paragraph has field-code XML and no ordinary runs. Its
    # cached title is edited through w:t below, while the field itself stays
    # intact for Word to refresh on open.
    if paragraph_has_field(paragraph):
        return False
    old = paragraph.text
    new = old
    for before, after in replacements:
        new = new.replace(before, after)
    if new != old:
        set_paragraph_text(paragraph, new)
        return True
    return False


def replace_in_field_paragraph(paragraph, replacements: list[tuple[str, str]]) -> bool:
    changed = False
    for node in paragraph._p.iter(qn("w:t")):
        old = node.text or ""
        new = old
        for before, after in replacements:
            new = new.replace(before, after)
        if new != old:
            node.text = new
            changed = True
    return changed


def replace_in_cell(cell, replacements: list[tuple[str, str]]) -> bool:
    changed = False
    for p in cell.paragraphs:
        changed |= replace_in_paragraph(p, replacements)
    return changed


def set_cell_text(cell, text: str) -> None:
    # Keep the existing first paragraph and its cell formatting.
    if cell.paragraphs:
        set_paragraph_text(cell.paragraphs[0], text)
        for p in cell.paragraphs[1:]:
            set_paragraph_text(p, "")
    else:
        cell.text = text


def remove_row(table, row) -> None:
    table._tbl.remove(row._tr)


def update_table_61(table) -> None:
    # Current pytest run has three coarse groups plus the header. Keeping this
    # compact avoids retaining category counts from the older test inventory.
    while len(table.rows) > 4:
        remove_row(table, table.rows[-1])
    rows = [
        ["Nhóm kiểm thử", "Số lượng", "Nội dung kiểm tra"],
        ["Trích xuất mã cổ phiếu", "1.013", "Sinh theo danh mục mã: không mã nào bị bỏ sót khi rút từ câu hỏi"],
        ["Kiểm tra nạp thư viện", "462", "Quét cây cú pháp: không tệp nào dùng tên thư viện chuẩn mà chưa nạp"],
        ["Các nhóm kiểm thử còn lại", "990", "Hạch toán giao dịch, dự báo, chất lượng dữ liệu, walk-forward, hiệu năng và tính toàn vẹn"],
    ]
    for row, values in zip(table.rows, rows):
        for cell, value in zip(row.cells, values):
            set_cell_text(cell, value)


def update_table_62(table) -> None:
    values = {
        "Tổng lợi nhuận": "+292,07%",
        "Vốn cuối": "39.206,88 đơn vị, từ vốn đầu 10.000",
        "Hệ số Sharpe": "0,760",
        "Sụt giảm lớn nhất": "−28,63%",
        "Tỷ lệ thắng": "41,38%",
        "Hệ số lợi nhuận": "2,392",
        "Số giao dịch": "29",
        "Lợi nhuận của phương án mua và giữ": "+1.078,37%",
        "Chênh lệch lợi nhuận so với mua và giữ": "−786,30 điểm phần trăm",
    }
    for row in table.rows[1:]:
        label = row.cells[0].text.strip()
        if label in values:
            set_cell_text(row.cells[1], values[label])


def update_document() -> None:
    shutil.copy2(SOURCE, OUTPUT)
    doc = Document(OUTPUT)

    # Exact paragraph revisions where the old run contains a complete claim.
    exact = {
        "•\tXây dựng backend bằng FastAPI với 71 API endpoint thuộc 12 nhóm chức năng. Mỗi endpoint xử lý một loại yêu cầu xác định bởi phương thức HTTP và đường dẫn. Backend truy cập dữ liệu trong MySQL.":
            "•\tXây dựng backend bằng FastAPI với 81 API endpoint thuộc 13 nhóm chức năng. Mỗi endpoint xử lý một loại yêu cầu xác định bởi phương thức HTTP và đường dẫn. Backend truy cập dữ liệu trong MySQL.",
        "•\tXây dựng trợ lý AI với 24 công cụ thuộc năm nhóm chức năng. Máy chủ ưu tiên quy tắc cục bộ, kiểm tra đề xuất của mô hình ngôn ngữ và lưu dấu vết từng lần gọi.":
            "•\tXây dựng trợ lý AI với 26 công cụ thuộc năm nhóm chức năng. Máy chủ ưu tiên quy tắc cục bộ, kiểm tra đề xuất của mô hình ngôn ngữ và lưu dấu vết từng lần gọi.",
        "•\tXây dựng bộ kiểm thử tự động với 1.782 kiểm thử bao phủ các bất biến về kế toán giao dịch, chấm điểm dự báo và chống rò rỉ dữ liệu.":
            "•\tXây dựng bộ kiểm thử tự động với 2.465 kiểm thử bao phủ các bất biến về kế toán giao dịch, chấm điểm dự báo và chống rò rỉ dữ liệu.",
        "Trợ lý AI sử dụng 24 công cụ thuộc năm nhóm. Máy chủ ưu tiên quy tắc cục bộ và kiểm tra các đề xuất của mô hình ngôn ngữ trước khi thực thi. Trong phép thử với AAPL ngày 20/11/2026, kết quả RSI 14 phiên qua trợ lý và qua dịch vụ chỉ báo đều bằng 54,24 sau khi làm tròn.":
            "Trợ lý AI sử dụng 26 công cụ thuộc năm nhóm. Máy chủ ưu tiên quy tắc cục bộ và kiểm tra các đề xuất của mô hình ngôn ngữ trước khi thực thi. Trong phép thử với AAPL ngày 20/11/2026, kết quả RSI 14 phiên qua trợ lý và qua dịch vụ chỉ báo đều bằng 54,24 sau khi làm tròn.",
        "FastAPI cung cấp 71 API endpoint. Giao diện khai báo kiểu dữ liệu bằng TypeScript để kiểm tra cách xử lý tham số và kết quả trả về từ các endpoint này.":
            "FastAPI cung cấp 81 API endpoint. Giao diện khai báo kiểu dữ liệu bằng TypeScript để kiểm tra cách xử lý tham số và kết quả trả về từ các endpoint này.",
        "Bảng 3.7 phân loại 24 công cụ theo năm nhóm chức năng. Mỗi công cụ có tên, tham số và kiểu kết quả xác định. Chẳng hạn, khi người dùng hỏi RSI, trợ lý cần xác định phiên giao dịch và gọi dịch vụ tính chỉ báo cho đúng mã cổ phiếu.":
            "Bảng 3.7 phân loại 26 công cụ theo năm nhóm chức năng. Mỗi công cụ có tên, tham số và kiểu kết quả xác định. Chẳng hạn, khi người dùng hỏi RSI, trợ lý cần xác định phiên giao dịch và gọi dịch vụ tính chỉ báo cho đúng mã cổ phiếu.",
        "Bảng 3.7. Danh mục 24 công cụ của trợ lý AI":
            "Bảng 3.7. Danh mục 26 công cụ của trợ lý AI",
        "Trong lần chạy ngày 24/11/2026, cả 1.782 trường hợp kiểm thử bằng pytest đều đạt. Bộ kiểm thử có các trường hợp riêng cho việc hạch toán giao dịch, chấm điểm dự báo và chia tập dữ liệu theo thời gian. Không có trường hợp nào bị bỏ qua.":
            "Trong lần chạy ngày 20/12/2026, pytest thu thập 2.465 trường hợp, trong đó 2.464 trường hợp đạt và 1 trường hợp được bỏ qua. Bộ kiểm thử có các trường hợp riêng cho việc hạch toán giao dịch, chấm điểm dự báo và chia tập dữ liệu theo thời gian. Không có trường hợp nào thất bại.",
        "Trong tổng số 1.782 trường hợp, 999 trường hợp kiểm tra khả năng nhận diện từng mã cổ phiếu trong câu hỏi và 355 trường hợp kiểm tra việc nạp thư viện trong các tệp Python. Hai nhóm này được sinh tự động theo danh mục mã và số tệp. Khoảng 428 trường hợp còn lại được viết riêng, trong đó có 10 trường hợp kiểm tra hạch toán giao dịch và 6 trường hợp kiểm tra phương án mua và giữ (Bảng 6.1).":
            "Trong tổng số 2.465 trường hợp, 1.013 trường hợp kiểm tra khả năng nhận diện từng mã cổ phiếu trong câu hỏi và 462 trường hợp kiểm tra việc nạp thư viện trong các tệp Python. Hai nhóm này được sinh tự động theo danh mục mã và số tệp. 990 trường hợp còn lại bao phủ hạch toán giao dịch, dự báo, chất lượng dữ liệu, walk-forward, hiệu năng và tính toàn vẹn (Bảng 6.1).",
        "Nguồn: kết quả thu thập kiểm thử ngày 24/11/2026, tổng 1.782 kiểm thử.":
            "Nguồn: kết quả chạy pytest ngày 20/12/2026, thu thập 2.465 trường hợp, gồm 2.464 đạt và 1 bỏ qua.",
        "Trong phép mô phỏng 10 năm trên AAPL, chiến lược phát tín hiệu khi hai đường trung bình 30 và 80 phiên giao cắt. Phí giao dịch là 0,1% và mức trượt giá là 0,05%. Từ 10.000 đơn vị vốn đầu kỳ, danh mục kết thúc ở mức 41.695 đơn vị sau 19 giao dịch đã đóng (Bảng 6.2).":
            "Trong phép mô phỏng trên AAPL từ 06/10/2016 đến 18/12/2026, chiến lược phát tín hiệu khi hai đường trung bình 20 và 50 phiên giao cắt. Phí giao dịch là 0,1% và mức trượt giá là 0,05%. Từ 10.000 đơn vị vốn đầu kỳ, danh mục kết thúc ở mức 39.206,88 đơn vị sau 29 giao dịch đã đóng (Bảng 6.2).",
        "Nguồn: tệp kết quả backend/data/backtests/AAPL_ma_crossover_latest.json, đo ngày 24/11/2026, phí 0,1%, trượt giá 0,05%.":
            "Nguồn: tệp kết quả backend/data/backtests/AAPL_ma_crossover_latest.json, dữ liệu đến 18/12/2026, trích xuất ngày 19/12/2026, phí 0,1%, trượt giá 0,05%.",
        "Chiến lược đạt tổng lợi nhuận 316,95% trong giai đoạn khảo sát. Trên cùng chuỗi giá, mua và giữ đạt 1.117,86%, cao hơn 800,91 điểm phần trăm. Hệ số Sharpe của chiến lược là 0,732 và mức sụt giảm tối đa là −29,50%.":
            "Chiến lược đạt tổng lợi nhuận 292,07% trong giai đoạn khảo sát. Trên cùng chuỗi giá, mua và giữ đạt 1.078,37%, cao hơn 786,30 điểm phần trăm. Hệ số Sharpe của chiến lược là 0,760 và mức sụt giảm tối đa là −28,63%.",
        "Một lần chạy riêng dùng cặp SMA 20/50 trên dữ liệu đến ngày 09/12/2026 (Hình 6.2). Ở phần trên của biểu đồ, đường vốn của phương án mua và giữ kết thúc cao hơn đường vốn của chiến lược. Ở phần dưới, mức sụt giảm càng âm thì danh mục chiến lược càng cách xa đỉnh vốn trước đó. Các chỉ số trong Bảng 6.2 thuộc lần chạy SMA 30/80 ngày 24/11/2026.":
            "Hình 6.2 dùng cặp SMA 20/50 trên cùng dữ liệu đến ngày 18/12/2026. Ở phần trên của biểu đồ, đường vốn của phương án mua và giữ kết thúc cao hơn đường vốn của chiến lược. Ở phần dưới, mức sụt giảm càng âm thì danh mục chiến lược càng cách xa đỉnh vốn trước đó. Các chỉ số trong Bảng 6.2 thuộc đúng lần chạy được minh họa.",
        "Trên toàn bộ giai đoạn khảo sát của AAPL, chiến lược SMA 30/80 đạt lợi nhuận tích luỹ 316,95%, trong khi mua và giữ đạt 1.117,86%. Trong kiểm định ngoài mẫu trên 102 mã, trung vị lợi nhuận của giao cắt SMA là 0,25%, của RSI là 0,38% và của mua và giữ là 2,28% (Hình 6.3).":
            "Trên toàn bộ giai đoạn khảo sát của AAPL, chiến lược SMA 20/50 đạt lợi nhuận tích luỹ 292,07%, trong khi mua và giữ đạt 1.078,37%. Trong kiểm định ngoài mẫu trên 102 mã, trung vị lợi nhuận của giao cắt SMA là 0,25%, của RSI là 0,38% và của mua và giữ là 2,28% (Hình 6.3).",
        "Anchor lưu dữ liệu theo ba tầng, kiểm tra chất lượng theo bảy nhóm tiêu chí và cho phép đọc lại các phiên bản Gold. Trợ lý AI có 24 công cụ, ưu tiên xử lý cục bộ và lưu nhật ký để người dùng đối chiếu. Các dịch vụ dự báo, mô phỏng giao dịch và kiểm định cuốn chiếu cùng khai thác kho dữ liệu.":
            "Anchor lưu dữ liệu theo ba tầng, kiểm tra chất lượng theo bảy nhóm tiêu chí và cho phép đọc lại các phiên bản Gold. Trợ lý AI có 26 công cụ, ưu tiên xử lý cục bộ và lưu nhật ký để người dùng đối chiếu. Các dịch vụ dự báo, mô phỏng giao dịch và kiểm định cuốn chiếu cùng khai thác kho dữ liệu.",
    }

    for p in doc.paragraphs:
        if not paragraph_has_field(p) and p.text in exact:
            set_paragraph_text(p, exact[p.text])

    # A few paragraphs contain non-breaking spaces from Word, so their visible
    # text is matched by a stable opening phrase instead of the full string.
    prefix_revisions = [
        (
            "Trong phép mô phỏng 10 năm trên AAPL",
            "Trong phép mô phỏng trên AAPL từ 06/10/2016 đến 18/12/2026, chiến lược phát tín hiệu khi hai đường trung bình 20 và 50 phiên giao cắt. Phí giao dịch là 0,1% và mức trượt giá là 0,05%. Từ 10.000 đơn vị vốn đầu kỳ, danh mục kết thúc ở mức 39.206,88 đơn vị sau 29 giao dịch đã đóng (Bảng 6.2).",
        ),
        (
            "Một lần chạy riêng dùng cặp SMA 20/50",
            "Hình 6.2 dùng cặp SMA 20/50 trên cùng dữ liệu đến ngày 18/12/2026. Ở phần trên của biểu đồ, đường vốn của phương án mua và giữ kết thúc cao hơn đường vốn của chiến lược. Ở phần dưới, mức sụt giảm càng âm thì danh mục chiến lược càng cách xa đỉnh vốn trước đó. Các chỉ số trong Bảng 6.2 thuộc đúng lần chạy được minh họa.",
        ),
        (
            "Trên toàn bộ giai đoạn khảo sát của AAPL, chiến lược SMA 30/80",
            "Trên toàn bộ giai đoạn khảo sát của AAPL, chiến lược SMA 20/50 đạt lợi nhuận tích luỹ 292,07%, trong khi mua và giữ đạt 1.078,37%. Trong kiểm định ngoài mẫu trên 102 mã, trung vị lợi nhuận của giao cắt SMA là 0,25%, của RSI là 0,38% và của mua và giữ là 2,28% (Hình 6.3).",
        ),
    ]
    for p in doc.paragraphs:
        if paragraph_has_field(p):
            continue
        for prefix, replacement in prefix_revisions:
            if p.text.startswith(prefix):
                set_paragraph_text(p, replacement)
                break

    # Small cross-reference and caption updates that are also present in the TOC.
    generic_replacements = [
        ("71 API endpoint thuộc 12 nhóm", "81 API endpoint thuộc 13 nhóm"),
        ("71 API endpoint", "81 API endpoint"),
        ("24 công cụ", "26 công cụ"),
        ("1.782 kiểm thử", "2.465 kiểm thử"),
        ("1.782 trường hợp", "2.465 trường hợp"),
        ("09/12/2026", "18/12/2026"),
    ]
    for p in doc.paragraphs:
        replace_in_paragraph(p, generic_replacements)
        replace_in_field_paragraph(p, generic_replacements)

    # Update all table cells with the same global facts, then apply table-specific
    # values where a numerical row needs more than a text substitution.
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                replace_in_cell(cell, generic_replacements)

    update_table_61(doc.tables[21])
    update_table_62(doc.tables[22])

    # Appendix technology and source maps contain complete claims in table cells.
    table_replacements = [
        ("71 API endpoint thuộc 12 nhóm", "81 API endpoint thuộc 13 nhóm"),
        ("71 API endpoint", "81 API endpoint"),
        ("24 công cụ", "26 công cụ"),
        ("1.782 kiểm thử", "2.465 kiểm thử"),
        ("1.782 trường hợp", "2.465 trường hợp"),
    ]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                replace_in_cell(cell, table_replacements)

    # Add a concise keyword line after the abstract body, keeping the existing
    # Normal style and spacing. It is inserted only once in the delivered copy.
    abstract_heading = None
    abstract_index = None
    for idx, p in enumerate(doc.paragraphs):
        if p.text.strip() == "TÓM TẮT" and p.style.name.startswith("Heading"):
            abstract_heading = p
            abstract_index = idx
            break
    if abstract_heading is not None:
        # Locate the final abstract paragraph before the next section heading.
        for p in doc.paragraphs[abstract_index + 1 :]:
            if p.style.name.startswith("Heading"):
                break
            if p.text.strip().startswith("Từ khóa:"):
                break
            if p.text.strip().startswith("Kết quả cho thấy"):
                new_p = p.insert_paragraph_before("Từ khóa: lakehouse dữ liệu, dữ liệu chứng khoán, dự báo, kiểm định chiến lược, trợ lý AI.")
                if "Normal" in [s.name for s in doc.styles]:
                    new_p.style = doc.styles["Normal"]
                break

    doc.save(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    update_document()
