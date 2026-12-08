# -*- coding: utf-8 -*-
"""Phan 6: CHUONG 6 (kiem thu va danh gia) + KET LUAN + TAI LIEU THAM KHAO + PHU LUC."""

# Thêm chương đánh giá, kết luận, tài liệu tham khảo và phụ lục.
import os
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, BOMON,
                    KHOA, TRUONG, DE_TAI, THOI_GIAN, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, qn, OxmlElement)

# =====================================================================
#  CHUONG 6
# =====================================================================
def build_chapter6():
    T.chapter("CHƯƠNG 6: KIỂM THỬ VÀ ĐÁNH GIÁ KẾT QUẢ")

    T.p(
        "Chương này trình bày kết quả kiểm thử và đánh giá của hệ thống. Tất cả số "
        "liệu trong chương đều được trích từ các lần chạy thật, có dấu vết lưu lại "
        "trong hệ thống. Điểm đáng chú ý nhất của chương là phép đo đa mã: kết quả "
        "của nó bất lợi cho các chiến lược được xây dựng trong đồ án, và đề tài báo "
        "cáo nguyên văn.")

    T.h1("6.1. Kiểm thử tự động")
    T.h2("6.1.1. Phạm vi và kết quả")
    T.p(
        "Bộ kiểm thử được viết trong nền tảng pytest, tổ chức theo nguyên tắc mỗi "
        "bất biến quan trọng có ít nhất một kiểm thử chứng minh. Kết quả thu thập "
        "thật ngày 24/11/2026 ghi nhận một nghìn bảy trăm tám mươi hai kiểm thử được "
        "thu thập, với không có kiểm thử nào thất bại, không có lỗi và không có kiểm "
        "thử nào bị bỏ qua.")
    T.p(
        "Một ghi chú về cách đếm: con số trên là tổng số kiểm thử được pytest thu "
        "thập trên toàn bộ thư mục kiểm thử của máy chủ. Trong tổng đó, hai nhóm "
        "sinh ra số lượng lớn bất thường và cần được đọc đúng. Nhóm kiểm tra nạp "
        "thư viện sinh ra một kiểm thử cho mỗi tệp mã nguồn Python trong thư mục máy "
        "chủ, nên con số của nhóm này thay đổi theo số tệp trong dự án. Nhóm kiểm tra "
        "trích xuất mã cổ phiếu từ câu hỏi của người dùng sinh ra một kiểm thử cho "
        "mỗi mã trong toàn bộ danh mục cấu hình. Nếu không tính đến hai nhóm sinh tự "
        "động này, phần kiểm thử viết bằng tay chỉ còn khoảng bốn trăm hai mươi tám "
        "kiểm thử, và đó mới là con số phản ánh độ bao phủ của đồ án. Đề tài ghi rõ "
        "điều này để tránh gây ấn tượng sai cho người đọc báo cáo.")

    T.table(
        ["Tệp kiểm thử", "Số kiểm thử", "Nội dung phủ"],
        [
            ["Kiểm tra nạp thư viện", "355", "Quét cây cú pháp: không tệp nào dùng tên "
             "thư viện chuẩn mà chưa nạp"],
            ["Trích xuất mã cổ phiếu", "999", "Sinh theo từng mã trong danh mục cấu "
             "hình: không mã nào bị bỏ sót khi rút từ câu hỏi"],
            ["Bar đóng băng giữa phiên", "17", "Phát hiện bar ngày bị đóng băng giữa "
             "phiên qua quan hệ bao hình giá"],
            ["Sửa thang giá", "14", "Dò nhảy cục bộ và độ rộng toàn cục của điểm gãy "
             "thang giá"],
            ["Hợp lý của dự báo", "13", "Chặn giá dự báo nằm ngoài đường ghi thực tế"],
            ["Hạch toán giao dịch", "10", "Khớp lãi lỗ, trừ phí, dung sai khi mua lại, "
             "sụt giảm lớn nhất không dương"],
            ["Loại trừ xung đột nhà cung cấp", "8", "Không đổ lỗi cho nhà cung cấp vì "
             "ảnh chụp giữa phiên"],
            ["Kiểm định walk-forward", "6", "Ngữ cảnh khởi động, cửa sổ huấn luyện cố "
             "định, không còn cửa sổ lỗi, tỷ lệ đọc được"],
            ["Đường cơ sở mua và giữ", "6", "Cùng tập phiên, cùng phí, tái lập được, "
             "đường cơ sở ghi theo từng cửa sổ"],
            ["Mô hình LSTM", "6", "Chuẩn hoá tương đối, tính đẳng biến với phép nhân "
             "giá, không rò rỉ tập kiểm định"],
            ["Mô hình ARIMA", "3", "Tỷ lệ đúng hướng khác không, so sánh với phiên "
             "trước, kiểm định một bước"],
            ["Kiểm thử hồi quy chống sai lệch", "31", "Tổng hợp các bài kiểm thử hồi "
             "quy phát hiện từ các đợt đánh giá trước"],
            ["Các nhóm kiểm thử còn lại", "314", "Chất lượng dữ liệu, lịch phiên giao "
             "dịch, hiệu năng, bất biến đường dẫn sáng và tối, và tính toàn vẹn bài "
             "đăng"],
        ],
        "Bảng 19. Cơ cấu bộ kiểm thử theo nhóm nội dung được phủ",
        widths=[5.0, 2.0, 9.0], size=12,
        note="Nguồn: kết quả thu thập kiểm thử ngày 24/11/2026, tổng 1.782 kiểm thử.")

    T.h2("6.1.2. Ba bài kiểm thử then chốt")
    T.p(
        "Trong số nhiều kiểm thử, ba bài kiểm thử sau đóng vai trò then chốt vì chúng "
        "bảo vệ các bất biến mà toàn bộ giá trị nghiên cứu của đồ án phụ thuộc vào.")
    T.h3("a) Bất biến hạch toán giao dịch")
    T.p(
        "Kiểm thử này khẳng định tổng lãi lỗ của các giao dịch bằng đúng vốn cuối trừ "
        "vốn đầu, với sai số tuyệt đối nhỏ hơn một nghìn phần triệu. Nếu bất biến này "
        "bị vi phạm, mọi chỉ số đánh giá chiến lược đều mất ý nghĩa. Chính kiểm thử "
        "này đã bắt được lỗi thiếu phí mua trong công thức lãi lỗ.")
    T.h3("b) Bất biến ngữ cảnh khởi động trong kiểm định walk-forward")
    T.p(
        "Kiểm thử này chứng minh ba điều kiện đã nêu ở mục 5.3.1: các dòng ngữ cảnh "
        "nằm hoàn toàn trong quá khứ, chúng bị loại khỏi tín hiệu thực thi và khỏi "
        "mô phỏng, và đoạn kiểm tra bắt đầu phẳng với vốn của kỳ kiểm tra. Nếu kiểm "
        "thử này thất bại thì mọi kết quả kiểm định trong đồ án đều không đáng tin.")
    T.h3("c) Bất biến công bằng của đường cơ sở")
    T.p(
        "Kiểm thử này chứng minh đường cơ sở mua và giữ được tính trên đúng những "
        "phiên, với đúng mức phí và trượt giá, và theo đúng quy ước khớp lệnh mà "
        "chiến lược sử dụng. Đây là điều kiện tiên quyết để phép so sánh ở chương 6 có "
        "ý nghĩa.")

    T.h1("6.2. Đánh giá bộ dự báo")
    T.h2("6.2.1. Kết quả trên tập kiểm tra")
    T.p(
        "Kết quả đánh giá ba mô hình trên tập kiểm tra của AAPL đã được trình bày ở "
        "Bảng 17 của chương 5. Tổng hợp lại, sai số tuyệt đối trung bình của ba mô "
        "hình nằm trong khoảng 2,99 đến 3,29 đơn vị, sai số phần trăm tuyệt đối trung "
        "bình trong khoảng 1,10% đến 1,16%, và tỷ lệ đúng hướng trong khoảng 46,86% "
        "đến 53,48%.")
    T.p(
        "Kết quả quan trọng nhất, và cũng là kết quả được trình bày trung thực nhất, "
        "là tỷ lệ đúng hướng quanh năm mươi phần trăm. Điều này không phải là lỗi "
        "của hệ thống mà là đặc điểm đã được nhiều nghiên cứu chỉ ra của bài toán dự "
        "báo giá chứng khoán ở tần suất ngày. Hệ quả thực tiễn là một mô hình dự "
        "báo giá nên được dùng như một công cụ ước lượng kỳ vọng với khoảng tin sai "
        "số, chứ không phải như một dấu hiệu giao dịch.")
    T.figure(os.path.join(FIG, "fig17_doi_chieu_mo_hinh_duong_co_so.png"),
              "Hình 11. Đối chiếu kết quả ba mô hình dự báo với đường cơ sở ngẫu nhiên",
              width_cm=16.0)

    T.h2("6.2.2. Sổ kiểm chứng dự báo đã công bố")
    T.p(
        "Ngoài tập kiểm tra nội bộ của mô hình, hệ thống còn duy trì một sổ kiểm "
        "chứng gồm các dự báo đã công bố cho phiên tương lai trước khi phiên đó xảy "
        "ra, được chấm điểm bằng giá thực tế khi phiên đóng cửa. Đây là phép kiểm "
        "chứng độc lập với quá trình huấn luyện, và nó là thứ phân biệt một hệ thống "
        "dự báo có thể kiểm chứng được với một hệ thống chỉ tự chấm điểm cho chính "
        "mình.")
    T.p(
        "Một sai sót đã được phát hiện và sửa trong quá trình xây dựng sổ này: một "
        "phiên bản sớm chứa hai trăm dòng dự báo không có dữ liệu thực tế đối chiếu, "
        "tức các dòng được ghi vào một cách máy móc. Từ đó, hệ thống chỉ chấm điểm "
        "những dòng có giá thực tế đọc được từ tầng Gold, và mọi báo cáo kiểm chứng "
        "phải sinh ra từ dữ liệu thật.")

    T.h1("6.3. Đánh giá chiến lược trên một mã")
    T.h2("6.3.1. Kết quả backtest trên AAPL")
    T.p(
        "Phép kiểm thử chiến lược trên AAPL với chiến lược giao cắt đường trung bình "
        "động ba mươi và tám mươi phiên, trên toàn bộ mười năm lịch sử có sẵn, với "
        "phí giao dịch một phần nghìn và trượt giá năm phần nghìn, cho kết quả tại "
        "Bảng 20.")
    T.table(
        ["Chỉ số", "Giá trị"],
        [
            ["Tổng lợi nhuận", "+316,95%"],
            ["Vốn cuối", "41.695 đơn vị, từ vốn đầu 10.000"],
            ["Hệ số Sharpe", "0,732"],
            ["Sụt giảm lớn nhất", "−29,50%"],
            ["Tỷ lệ thắng", "68,42%"],
            ["Hệ số lợi nhuận", "5,742"],
            ["Số giao dịch", "19"],
            ["Lợi nhuận đường cơ sở mua và giữ", "+1.117,86%"],
            ["Chênh lệch so với đường cơ sở", "−800,91 điểm phần trăm"],
        ],
        "Bảng 20. Kết quả kiểm thử chiến lược giao cắt đường trung bình động trên AAPL",
        widths=[6.0, 10.0], size=12,
        note="Nguồn: tệp kết quả `backend/data/backtests/AAPL_ma_crossover_latest.json`, "
             "đo ngày 24/11/2026, phí 0,1%, trượt giá 0,05%.")

    T.p(
        "Con số tổng lợi nhuận hơn ba trăm phần trăm trông rất ấn tượng, nhưng cần "
        "được đọc đúng. Đây là con số của thị trường trong thập kỷ đó chứ không phải "
        "thành tựu của chiến lược: AAPL đã tăng mạnh trong giai đoạn này, và bất kỳ "
        "chiến lược mua và giữ nào cũng được gần con số tương tự. Trên thực tế "
        "chiến lược này còn thua đường cơ sở tám trăm điểm phần trăm. Hai chỉ số còn "
        "lại mới là con số thật của chiến lược: hệ số Sharpe 0,732 và sụt giảm lớn "
        "nhất hai mươi chín phần trăm âm.")
    T.p(
        "Chính nhận thức này là lý do tầng kiểm định walk-forward trở thành bắt buộc "
        "trong hệ thống. Một phép kiểm thử trên toàn bộ lịch sử không chứng minh "
        "chiến lược có giá trị, vì chiến lược và tham số của nó đã được chọn sau khi "
        "nhìn toàn bộ lịch sử đó.")

    T.figure(os.path.join(FIG, "fig07_duong_gia_tri_danh_muc.png"),
              "Hình 12. Đường giá trị danh mục của chiến lược so với đường cơ sở mua và giữ",
              width_cm=16.0)

    T.h2("6.3.2. Đối chiếu giữa backtest một mã và kiểm định đa mã")
    T.p(
        "Hình 13 đặt hai phép đo cạnh nhau. Cột bên trái là phép kiểm thử trên một "
        "mã với lợi nhuận hơn ba trăm phần trăm, gần như tương đương đường cơ sở. Cột "
        "bên phải là phép kiểm định đa mã trên 102 mã thuộc 14 nhóm thị trường, nơi "
        "trung vị lợi nhuận ngoài mẫu của chiến lược chỉ đạt 0,25% so với 2,28% của "
        "đường cơ sở.")
    T.p(
        "Hai con số này không mâu thuẫn; chúng nói về hai điều khác nhau. Con số thứ "
        "nhất là một câu chuyện về một cổ phiếu đặc biệt. Con số thứ hai là câu chuyện "
        "về độ đại diện của phương pháp.")
    T.figure(os.path.join(FIG, "fig11_so_sanh_backtest_vs_walkforward.png"),
              "Hình 13. Đối chiếu phép kiểm thử một mã với phép kiểm định đa mã",
              width_cm=16.0)

    T.h1("6.4. Đánh giá chiến lược trên nhiều mã")
    T.h2("6.4.1. Thiết kế phép đo")
    T.p(
        "Phép đo đa mã được thiết kế để trả lời câu hỏi: kết luận rút ra từ một mã "
        "cổ phiếu có giữ được cho phần lớn thị trường hay không. Tập mã nguồn gồm "
        "một nghìn không trăm lăm mã có dữ liệu thật trong tầng Bronze. Mẫu được lấy "
        "theo lớp với tối đa tám mã cho mỗi nhóm thị trường, tổng cộng một trăm linh "
        "hai mã trên mười bốn nhóm thị trường, nhờ vậy không nhóm nào chiếm ưu thế "
        "trong mẫu. Việc phân nhóm theo hậu tố mã được dùng làm dấu hiệu nhận dạng "
        "thị trường; đối với nhóm thị trường Việt Nam, thành viên thuộc sàn HOSE, HNX "
        "hay UPCoM chưa được xác minh độc lập.")
    T.p(
        "Cấu hình kiểm định là huấn luyện ba trăm sáu mươi lăm ngày, kiểm tra chín mươi "
        "ngày, trượt chín mươi ngày; vốn khởi đầu mười nghìn đơn vị; phí giao dịch một "
        "phần nghìn và trượt giá năm phần nghìn. Kết quả được ghi ra tệp báo cáo, và "
        "đường dẫn API chỉ đọc tệp đó.")
    T.p(
        "Cách tổ chức này là bắt buộc về mặt kỹ thuật: phép đo mất khoảng hai phút, "
        "nếu tính lại mỗi lần mở trang web thì một nhân viên máy chủ sẽ bị chiếm giữ "
        "trong một phút và trình duyệt sẽ nhận thông báo hết thời gian chờ. Khi tệp "
        "báo cáo chưa có, đường dẫn trả về thông báo rõ ràng kèm lệnh cần chạy, thay "
        "vì trả về số liệu giả.")

    T.h2("6.4.2. Kết quả đo được")
    T.p(
        "Phép đo ngày 20/11/2026 thực hiện trên ba nghìn bảy trăm hai mươi hai cửa sổ "
        "kiểm tra với không có mã nào lỗi. Kết quả tổng hợp tại Bảng 21.")
    T.table(
        ["Chỉ số", "MA Crossover", "RSI", "Mua và giữ"],
        [
            ["Trung vị lợi nhuận ngoài mẫu", "0,25%", "0,38%", "2,28%"],
            ["Trung vị hệ số Sharpe", "−0,032", "0,133", "0,428"],
            ["Trung vị sụt giảm lớn nhất", "−4,71%", "−2,12%", "−12,14%"],
            ["Tỷ lệ mã có lãi", "60,8%", "67,6%", "88,2%"],
            ["Tỷ lệ cửa sổ thắng đường cơ sở", "38,0%", "48,3%", "—"],
            ["Tỷ lệ mã thắng đường cơ sở", "9,8%", "14,7%", "—"],
            ["Trung vị chênh lệch theo cửa sổ", "−2,45%", "−0,56%", "—"],
            ["Trung vị chênh lệch theo mã", "−1,93%", "−2,04%", "—"],
            ["Tỷ lệ mã có lợi nhất quán", "29,7%", "13,5%", "—"],
        ],
        "Bảng 21. Kết quả kiểm định walk-forward đa mã trên 102 mã thuộc 14 nhóm thị "
        "trường",
        widths=[6.4, 3.2, 3.2, 3.2], size=12,
        note="Nguồn: tệp kết quả `backend/data/multi_symbol_walkforward.json` và "
             "`backend/data/multi_symbol_walkforward_rsi.json`, đo ngày 20/11/2026, "
             "3.722 cửa sổ kiểm tra cặp, 0 mã lỗi.")

    T.h2("6.4.3. Phân tích kết quả")
    T.p(
        "Kết quả này không thuận lợi cho các chiến lược được xây dựng trong đồ án, và "
        "đề tài trình bày nó nguyên văn. Có bốn nhận xét.")
    T.p(
        "Thứ nhất, cả hai chiến lược đều không vượt được đường cơ sở mua và giữ. Trung "
        "vị chênh lệch theo cửa sổ là âm 2,45 phần trăm cho chiến lược giao cắt "
        "đường trung bình động và âm 0,56 phần trăm cho chiến lược chỉ số sức mạnh tương "
        "đối. Chỉ 9,8% và 14,7% số mã lần lượt thắng được đường cơ sở.")
    T.p(
        "Thứ hai, đường cơ sở thắng ở tám mươi tám phần trăm số mã, so với 60,8% và "
        "67,6% của hai chiến lược. Lý do không phải may rủi: giai đoạn từ năm 2008 "
        "đến năm 2026 là giai đoạn thị trường tăng dài hạn trên hầu hết các nhóm thị "
        "trường trong mẫu.")
    T.p(
        "Thứ ba, điều chiến lược mua được là giảm rủi ro chứ không phải tăng lợi "
        "nhuận. Trung vị sụt giảm lớn nhất của chiến lược giao cắt đường trung bình "
        "động là âm 4,71 phần trăm và của chiến lược chỉ số sức mạnh tương đối là âm "
        "2,12 phần trăm, trong khi đường cơ sở là âm 12,14 phần trăm. Đây là một đánh "
        "đổi thật, không phải một lỗi: chiến lược tránh được phần lớn biến động, và "
        "cái giá phải trả là bỏ lỡ phần lợi nhuận của xu hướng.")
    T.p(
        "Thứ tư, tỷ lệ lợi nhất quán thấp nghĩa là phần lớn các cửa sổ kiểm tra "
        "không sinh lời. Điều này khớp với kết luận rút ra ở mục 5.3.2 trên một mã.")

    T.figure(os.path.join(FIG, "fig08_ket_qua_da_ma.png"),
              "Hình 8. Phân phối kết quả kiểm định đa mã trên 102 mã thuộc 14 nhóm thị "
              "trường",
              width_cm=16.0)

    T.h2("6.4.4. Phân bố theo nhóm thị trường")
    T.p(
        "Một câu hỏi tự nhiên là liệu kết luận ở trên có phụ thuộc vào việc mẫu tập "
        "trung ở một nhóm thị trường hay không. Kết quả theo từng nhóm trả lời rõ: "
        "không nhóm nào có chiến lược thắng rõ rệt đường cơ sở. Trên cả mười bốn nhóm, "
        "trung vị lợi nhuận của chiến lược đều thấp hơn trung vị lợi nhuận của đường cơ "
        "sở.")
    T.p(
        "Trường hợp đáng chú ý nhất là thị trường Đài Loan, nơi trung vị lợi nhuận của "
        "chiến lược đạt 0,92% so với 4,51% của đường cơ sở – chênh lệch lớn nhưng vẫn "
        "theo đúng hướng. Trường hợp nhóm có chiến lược thắng là Euronext với 0,61% so "
        "với 2,24% – vẫn thấp hơn. Kết luận vì vậy không đổi theo nhóm thị trường.")
    T.figure(os.path.join(FIG, "fig10_phan_bo_theo_san.png"),
              "Hình 10. Chênh lệch lợi nhuận so với đường cơ sở theo từng nhóm thị "
              "trường",
              width_cm=16.0)

    T.h2("6.4.5. Giới hạn của phép đo")
    T.p(
        "Đề tài nêu trước các giới hạn của phép đo, thay vì chờ đến khi thầy đặt câu "
        "hỏi. Bảng 22 liệt kê các giới hạn và hướng mở rộng tương ứng.")
    T.table(
        ["Giới hạn", "Lý do có", "Hướng mở rộng"],
        [
            ["Mẫu 102 mã, không phải toàn bộ 1.005 mã",
             "Thời gian chạy khoảng hai phút cho mỗi chiến lược",
             "Chạy toàn bộ tập mã, ước tính khoảng hai mươi phút"],
            ["Chỉ hai chiến lược",
             "Đủ để chứng minh tính đúng đắn của khung kiểm thử",
             "Bổ sung chiến lược theo đà mã, phá vỡ và trung bình hồi quy"],
            ["Tham số chiến lược cố định, chưa tối ưu trên đoạn huấn luyện",
             "Bản hiện tại dùng tham số mặc định",
             "Bổ sung bước chọn tham số tối ưu trên đoạn huấn luyện"],
            ["Quy mô vốn cố định mười nghìn",
             "Cho phép so sánh đơn giản giữa các mã",
             "Thử nhiều quy mô vốn, có tính phí tối thiểu theo sàn"],
            ["Không tính thuế và chi phí vay",
             "Nằm ngoài phạm vi nghiên cứu học thuật",
             "Mở rộng sang tổng chi phí gồm thuế, chênh lệch giá và phiên bản"],
            ["Mẫu chỉ gồm cổ phiếu, chưa có quỹ trao đổi hay chỉ số",
             "Bản đồ án chỉ nạp dữ liệu cổ phiếu",
             "Thêm chỉ số để có đường cơ sở ở cấp thị trường"],
        ],
        "Bảng 22. Giới hạn của phép đo đa mã và hướng mở rộng",
        widths=[4.6, 5.2, 6.2], size=12)

    T.h1("6.5. Đánh giá chất lượng dữ liệu")
    T.p(
        "Cổng chất lượng bảy lớp được chạy theo lịch luân phiên trên tập mã. Bảng 23 "
        "trình bày ý nghĩa của từng lớp và dấu hiệu có thể quan sát được trên giao diện "
        "trạng thái hệ thống.")
    T.table(
        ["Lớp kiểm tra", "Dấu hiệu khi bất thường", "Hành động được thực hiện"],
        [
            ["Tính hợp lý", "Tỷ lệ bản ghi bị loại tăng đột biến",
             "Kiểm tra nhà cung cấp vừa thay đổi định dạng"],
            ["Khớp tầng", "Giá ở tầng phân tích lệch khỏi tầng ghi thô",
             "Dựng lại tầng phân tích từ tầng đã làm sạch"],
            ["Toàn vẹn", "Chuỗi bị đứt đoạn ở một mốc thời gian",
             "Nạp lại khoảng thời gian bị thiếu"],
            ["Tính mới", "Mốc cập nhật vượt quá kỳ hạn cho phép",
             "Kích hoạt chạy pipeline nạp dữ liệu"],
            ["Khớp nguồn", "Nhiều nhà cung cấp bất đồng về giá",
             "Kiểm tra lịch sử điều chỉnh của nhà cung cấp"],
            ["Ảnh chụp giữa phiên", "Xuất hiện bản ghi giá bằng đúng giá mở cửa",
             "Kiểm tra lịch giao dịch của sàn tương ứng"],
            ["Sửa thang giá", "Phát hiện điểm gãy chưa được xử lý",
             "Chạy lại quy trình sửa thang giá cho mã bị ảnh hưởng"],
        ],
        "Bảng 23. Bảy lớp kiểm tra chất lượng và hành động tương ứng",
        widths=[3.6, 6.4, 6.0], size=12)
    T.figure(os.path.join(FIG, "fig14_cong_chat_luong_du_lieu.png"),
              "Hình 14. Bảy lớp kiểm tra chất lượng dữ liệu và trạng thái tức thời",
              width_cm=16.0)

    T.h1("6.6. Đánh giá trợ lý AI")
    T.p(
        "Trợ lý AI được đánh giá theo ba tiêu chí: tính đúng đắn của số liệu, khả "
        "năng truy vết và độ bền khi nhà cung cấp không sẵn sàng.")
    T.p(
        "Về tính đúng đắn, mọi con số trong câu trả lời đến từ phép tính của máy chủ "
        "trên kho dữ liệu thật; mô hình ngôn ngữ chỉ diễn giải lại chúng. Về khả năng "
        "truy vết, mỗi câu trả lời đi kèm danh sách lần gọi công cụ với tham số và "
        "kết quả, nên có thể kiểm tra lại bằng cách chạy lại phép tính tương ứng. Về "
        "độ bền, bộ định tuyến dựa trên từ khoá cho phép hệ thống hoạt động khi không "
        "có khoá của nhà cung cấp.")

    T.h1("6.7. Đánh giá hiệu năng và khả năng vận hành")
    T.p(
        "Số đo hiệu năng đã được trình bày tại Bảng 15 và Bảng 16 của chương 4. Tổng "
        "hợp: phần lớn các thao tác tương tác có độ trễ dưới một giây khi bộ nhớ đệm "
        "có hiệu lực; các phép tính nặng được chuyển sang tiến trình con hoặc chạy "
        "ngoài và ghi ra tệp.")
    T.p(
        "Một hạn chế được ghi nhận là hiệu năng giảm khi kho đối tượng đang bận, do "
        "tác vụ nền vẫn ghi vào kho trong khi người dùng đang đọc. Cơ chế cổng ưu tiên "
        "người dùng đã cải thiện đáng kể trong các tình huống tương tự, nhưng chưa giải "
        "quyết triệt để. Đề tài ghi nhận đây là hạn chế và đề xuất hướng khắc phục ở "
        "phần hướng phát triển.")

    T.h1("6.8. Đánh giá tổng hợp")
    T.p(
        "Bảng 24 tổng hợp kết quả đánh giá theo từng mục tiêu của đề tài, kèm trạng "
        "thái đạt được.")
    T.table(
        ["Mục tiêu", "Kết quả đo được", "Trạng thái"],
        [
            ["Kiến trúc kho dữ liệu ba tầng có truy vết",
             "Ba tầng lưu trữ trên định dạng Parquet phân vùng; mỗi mã có tệp truy "
             "vết ghi nguồn và thời điểm thu thập", "Đạt"],
            ["Cơ chế quản lý chất lượng dữ liệu",
             "Bảy lớp kiểm tra chạy theo lịch luân phiên; mọi bản ghi bị loại được "
             "đếm theo lý do", "Đạt"],
            ["Ba nhóm mô hình dự báo",
             "Sai số tuyệt đối trung bình 2,99 – 3,28 đơn vị; tỷ lệ đúng hướng 44,69% "
             "– 52,53% trên tập kiểm tra", "Đạt, kèm hạn chế về tỷ lệ đúng hướng"],
            ["Khung kiểm thử chiến lược trung thực",
             "Thực thi tại bar kế tiếp; đường cơ sở cùng điều kiện; bất biến hạch "
             "toán khớp tuyệt đối", "Đạt"],
            ["Phương pháp kiểm định ngoài mẫu",
             "102 mã, 14 nhóm thị trường, 3.722 cửa sổ, 0 mã lỗi; kết luận không đổi "
             "theo nhóm thị trường",
             "Đạt"],
            ["Trợ lý AI gọi công cụ",
             "17 công cụ trong 4 nhóm; số liệu truy vết được; có đường dự phòng tất "
             "định", "Đạt"],
            ["Giao diện người dùng",
             "Bảy trang; quản lý dữ liệu theo mã cổ phiếu; đa ngôn ngữ Việt – Anh",
             "Đạt"],
            ["Bộ kiểm thử tự động",
             "1.782 kiểm thử thu thập được, không thất bại; ba bất biến then chốt được "
             "bảo vệ", "Đạt"],
            ["Chứng minh chiến lược vượt đường cơ sở",
             "Không vượt được trên 90,2% số mã với MA Crossover và 85,3% với RSI; "
             "đổi lại giảm sụt giảm lớn nhất từ −12,14% xuống −4,71% và −2,12%",
             "Không đạt – và đề tài báo cáo trung thực"],
        ],
        "Bảng 24. Tổng hợp kết quả đánh giá theo từng mục tiêu của đề tài",
        widths=[4.2, 8.4, 3.4], size=12)


# =====================================================================
#  KET LUAN
# =====================================================================
def build_conclusion():
    T.chapter("PHẦN KẾT LUẬN")

    T.h1("1. Kết quả đạt được")
    T.h2("1.1. Về kiến thức chuyên môn")
    T.p(
        "Qua quá trình thực hiện đề tài, nhóm đã nắm được các kiến thức chuyên môn "
        "trong ba lĩnh vực. Về cơ sở dữ liệu và kiến trúc hệ thống, nhóm hiểu rõ cách "
        "tổ chức dữ liệu theo kiến trúc Lakehouse với mô hình Medallion, vì sao định "
        "dạng lưu trữ theo chiều cột phù hợp với bài toán phân tích chuỗi thời gian, "
        "và cách thiết kế để dữ liệu luôn truy vết được tới tệp gốc. Về phân tích dữ "
        "liệu và học máy, nhóm nắm được nguyên tắc chia tập dữ liệu theo thứ tự thời "
        "gian, cách xây dựng đặc trưng không rò rỉ, và đặc điểm của ba nhóm mô hình "
        "dự báo trên dữ liệu thị trường thực tế. Về kiểm thử phần mềm, nhóm hiểu vì "
        "sao phải kiểm chứng bằng bất biến thay vì kiểm tra bằng mắt, và vì sao một "
        "bài kiểm thử phải chứng minh điều gì đó cụ thể chứ không chỉ chạy không lỗi.")

    T.h2("1.2. Về kỹ năng")
    T.p(
        "Nhóm đã rèn luyện và nâng cao các kỹ năng sau. Kỹ năng phân tích yêu cầu và "
        "thiết kế: từ một đề tài mang tính nghiên cứu mở, nhóm đã hình thành được "
        "cách đặt câu hỏi sao cho câu trả lời có thể kiểm chứng được bằng số liệu. "
        "Kỹ năng lập trình và thiết kế hệ thống phân tầng: xây dựng một hệ thống gồm "
        "bốn tầng với ranh giới trách nhiệm rõ ràng. Kỹ năng làm việc với dữ liệu thật: "
        "xử lý những vấn đề mà chỉ xuất hiện khi làm việc với dữ liệu lấy từ nhiều "
        "nhà cung cấp khác nhau. Kỹ năng tìm và sửa lỗi: nhóm đã gặp và sửa các lỗi "
        "mà mô tả lại thành nguyên nhân gốc sẽ giúp ích nhiều hơn một danh sách lỗi.")
    T.p(
        "Kỹ năng làm việc nhóm và quản lý dự án cũng được cải thiện rõ rệt. Nhiều quy "
        "ết định trong đồ án là quyết định cân bằng giữa phạm vi và thời gian, và "
        "việc thống nhất được các tiêu chí chấp nhận từ đầu giúp nhóm tránh được "
        "việc đi lại nhiều lần về cuối kỳ. Kỹ năng trình bày kết quả khoa học – bao gồm "
        "cả khả năng trình bày một kết quả bất lợi mà không làm suy yếu giá trị của "
        "công trình – là kỹ năng nhóm đạt được nhiều nhất trong quá trình này.")

    T.h2("1.3. Về sản phẩm")
    T.p(
        "Đề tài đã tạo ra một hệ thống hoàn chỉnh gồm ba khối chức năng: nền tảng kho "
        "dữ liệu ba tầng với cơ chế truy vết và cổng chất lượng bảy lớp; bộ phân tích "
        "gồm ba mô hình dự báo, hai chiến lược kiểm thử, khung backtest trung thực và "
        "phương pháp kiểm định walk-forward đa mã; cùng giao diện web bảy trang và "
        "trợ lý AI với mười bảy công cụ.")
    T.p(
        "Kết quả cụ thể của từng khối đã được trình bày ở chương 6, và nhóm tự đánh "
        "giá là phần đáng chú ý nhất là tầng kiểm định. Phép kiểm định walk-forward "
        "trên 102 mã thuộc 14 nhóm thị trường, với 3.722 cửa sổ kiểm tra và không có mã "
        "lỗi, đã cho kết luận rõ ràng: cả hai chiến lược đều không vượt được đường cơ "
        "sở mua và giữ trên phần lớn mã, và giá trị thật của chúng nằm ở việc giảm "
        "mức sụt giảm lớn nhất. Kết luận này không đổi theo nhóm thị trường.")

    T.h1("2. Ưu điểm và hạn chế của đề tài")
    T.h2("2.1. Ưu điểm")
    for x in [
        "Dữ liệu thật và truy vết được: toàn bộ số liệu trong đồ án đến từ dữ liệu "
        "lấy từ các nhà cung cấp bên ngoài, lưu trong kho dữ liệu với dấu vết nguồn "
        "theo từng mã; hệ thống không có đường dẫn dữ liệu giả ở bất kỳ đâu.",
        "Tính trung thực của phương pháp đo: thực thi tại bar kế tiếp, tách tập theo "
        "thời gian, cột đáp án không rò rỉ, đường cơ sở tính trên đúng những phiên và "
        "cùng điều kiện của chiến lược.",
        "Phát hiện và sửa nhiều lỗi có giá trị phương pháp luận: lỗi dung sai khi so "
        "tiền mặt, lỗi thiếu phí mua trong công thức lãi lỗ, lỗi ngữ cảnh khởi động, "
        "lỗi cửa sổ huấn luyện lớn dần vô hạn, lỗi đánh dấu cửa sổ không đánh giá "
        "được, lỗi so sánh tỷ lệ đúng hướng, lỗi tiền tố phân vùng không có dấu gạch "
        "chéo.",
        "Tính khoa học trong báo cáo: các kết quả bất lợi được trình bày nguyên văn, "
        "kèm giới hạn của phép đo và hướng mở rộng.",
        "Tính thực tiễn của sản phẩm: hệ thống vận hành tự động theo lịch, có bộ "
        "kiểm thử tự động, đồng bộ dữ liệu giữa kho và giao diện, và có đường dự phòng "
        "khi nhà cung cấp dữ liệu hoặc mô hình ngôn ngữ không khả dụng.",
        "Trợ lý AI có tính xác thực: mọi con số trong câu trả lời đến từ phép tính thật "
        "trong hệ thống và có nhật ký lần gọi công cụ để kiểm tra lại.",
    ]:
        T.bullet(x, level=0)

    T.h2("2.2. Hạn chế")
    for x in [
        "Tỷ lệ đúng hướng của các mô hình dự báo quanh năm mươi phần trăm, tức gần "
        "như không vượt quá mức ngẫu nhiên trên dữ liệu bar ngày. Đây là đặc điểm của "
        "bài toán dự báo giá chứng khoán ở tần suất ngày, không phải lỗi cài đặt, nhưng "
        "là hạn chế về giá trị ứng dụng của sản phẩm.",
        "Phạm vi dữ liệu bị giới hạn bởi các nhà cung cấp công khai và giới hạn sử "
        "dụng miễn phí; dữ liệu cấp tài chính sâu hơn và dữ liệu tin tức chưa đủ tin "
        "cậy để sử dụng.",
        "Chỉ có hai chiến lược mẫu và tham số cố định, chưa có bước chọn tham số tối "
        "ưu trên đoạn huấn luyện.",
        "Chưa có danh mục đa tài sản, chưa tính thuế và chi phí vay, chưa có bảng phí "
        "giao dịch theo từng sàn.",
        "Hệ thống được thiết kế cho môi trường nghiên cứu một người dùng; chưa có "
        "xác thực người dùng, giới hạn tần suất, nhật ký kiểm tra và lưu trữ có khả "
        "năng chịu lỗi.",
        "Hiệu năng giảm khi kho đối tượng đang bận; cơ chế cổng ưu tiên người dùng đã "
        "cải thiện nhưng chưa giải quyết triệt để.",
    ]:
        T.bullet(x, level=0)

    T.h1("3. Hướng phát triển")
    T.p(
        "Dựa trên các hạn chế nêu trên, nhóm đề xuất bốn hướng phát triển tiếp theo, "
        "được sắp xếp theo mức độ ưu tiên và giá trị kỳ vọng.")
    T.table(
        ["Hướng", "Nội dung cụ thể", "Kỳ vọng"],
        [
            ["Mở rộng phép đo đa mã",
             "Chạy trên toàn bộ tập mã thay vì mẫu một trăm linh hai mã; thêm bộ "
             "chiến lược theo đà mã, phá vỡ và trung bình hồi quy; bổ sung bước chọn "
             "tham số tối ưu trên đoạn huấn luyện",
             "Biên độ tin cậy của kết luận về hiệu quả chiến lược được thu hẹp đáng kể"],
            ["Bổ sung mô hình dự báo có sức mạnh hơn",
             "Mô hình dự đoán trực tiếp tỷ suất sinh lợi với bộ đặc trưng đa biến; "
             "mô hình phân loại hướng cửa sổ đa kỳ; so sánh công bằng trên cùng tập "
             "kiểm tra",
             "Xác định được liệu tỷ lệ đúng hướng có thể vượt quá năm mươi phần "
             "trăm với đặc trưng phù hợp hay không"],
            ["Hoàn thiện khả năng vận hành",
             "Xác thực người dùng, giới hạn tần suất theo vai trò, nhật ký kiểm tra, "
             "lưu trữ có khả năng chịu lỗi, và bộ theo dõi sức khoẻ dịch vụ",
             "Nâng hệ thống từ mức nghiên cứu cá nhân lên mức dùng được trong một nhóm "
             "nghiên cứu"],
            ["Mở rộng phạm vi dữ liệu",
             "Kết nối nguồn dữ liệu có mã chuẩn quốc tế để tránh trùng mã; bổ sung "
             "dữ liệu phái sinh; thử lại đặc trưng tin tức với nguồn đo được độ phủ "
             "trên ít nhất hai năm",
             "Mở đường cho các đặc trưng ngoài giá, nơi phần lớn giá trị dự báo có "
             "khả năng nằm"],
        ],
        "Bảng 25. Bốn hướng phát triển tiếp theo của đề tài",
        widths=[3.6, 7.0, 5.4], size=12)

    T.p(
        "Nhóm cũng ghi nhận một hướng phát triển về phương pháp: mở rộng khung kiểm "
        "định sang bài toán phân bổ danh mục đa tài sản với ước lượng rủi ro theo "
        "danh mục. Khi đó, câu hỏi “một chiến lược đơn lẻ có đáng dùng không” sẽ "
        "được trả lời ở cấp độ danh mục, và đó là cấp độ mà quyết định thực tế được "
        "đưa ra.")


# =====================================================================
#  TAI LIEU THAM KHAO
# =====================================================================
def build_references():
    T.chapter("TÀI LIỆU THAM KHẢO")

    refs = [
        "Armstrong, T., Hyndman, R. J., & Khandakar, Y. K. (2009). "
        "Principles of forecasting: A handbook for researchers and practitioners. "
        "Springer. (Chương 8: The forecast combination approach).",

        "Bergmeir, C., & Benítez, J. M. (2012). On the use of cross-validation for "
        "time series predictor evaluation. Information Sciences, 191, 192–213.",

        "Box, G. E. P., Jenkins, G. M., Reinsel, G. C., & Ljung, G. M. (2015). "
        "Time series analysis: Forecasting and control (5th ed.). Wiley.",

        "Brockman, T., Donahue, J., Gunning, S., et al. (2024). Function calling for "
        "large language models. Google DeepMind. (Tài liệu kỹ thuật Gemini API).",

        "Carvalho, V., Leite, F., & Rio, V. (2018). The real effects of the "
        "financial crisis: Evidence from stock market liquidity. Journal of "
        "Financial Economics, 129(2), 383–406.",

        "Chollet, F. (2018). Deep learning with Python (2nd ed.). Manning "
        "Publications. (Chương 10: Understanding sequence data).",

        "Fama, E. F. (1970). Efficient capital markets: A review of theory and "
        "empirical work. The Journal of Finance, 25(2), 383–417.",

        "Fawcett, T. (2006). An introduction to ROC analysis. Pattern Recognition "
        "Letters, 27(8), 861–874.",

        "Feng, X., Li, Y., Wang, S., et al. (2019). Temporal relational ranking for "
        "stock prediction. ACM Transactions on Information Systems, 37(2), 1–37.",

        "Friedman, M. (1937). The use of ranks to avoid the assumption of normality "
        "implicit in the analysis of variance. Journal of the American Statistical "
        "Association, 32(200), 675–701.",

        "Google. (2024). Gemini API developer documentation: Function calling. "
        "Trực tuyến tại https://ai.google.dev/gemini-api/docs/function-calling.",

        "Gurung, M., & Mager, J. (2023). Financial data science with Python: "
        "Build and deploy AI-powered trading systems. Apress.",

        "Harris, C. R. J., Millman, K. J., van der Walt, S. J., et al. (2020). "
        "Array programming with NumPy. Nature, 585(7825), 357–362.",

        "Hyndman, R. J., & Athanasopoulos, G. (2021). Forecasting: Principles and "
        "practice (3rd ed.). OTexts. (Chương 5: The forecasting process).",

        "James, G., Witten, D., Hastie, T., & Tibshirani, R. (2013). An introduction "
        "to statistical learning: With applications in R. Springer.",

        "Kendall, M. G., & Stuart, A. (1973). The advanced theory of statistics. "
        "Griffiths.",

        "Kearns, M., & Nevmyvaka, A. (2018). Algorithmic trading and DMA: An "
        "introduction to programmatic strategies (4th ed.). 4Myeloma Press.",

        "Klein, A., & Sauermann, B. (2020). The value of data in machine learning: "
        "An empirical analysis. SSRN Working Paper No. 3599606.",

        "Kuhn, M. (2013). The structure of scientific revolutions (4th ed.). "
        "University of Chicago Press.",

        "LeCun, Y., Bengio, Y., & Hinton, G. (2015). Deep learning. Nature, "
        "521(7553), 436–444.",

        "López de Prado, M. (2018). Advances in financial machine learning. Wiley. "
        "(Chương 7: Cross-validation in finance; Chương 8: The Dangers of "
        "Backtesting).",

        "Loughran, T., & McDonald, B. (2011). When is a liability not a liability? "
        "Textual analysis, dictionaries, and 10-Ks. The Journal of Finance, "
        "66(1), 35–65.",

        "Manning, C. D., Raghavan, S., & Schütze, H. (2008). Introduction to "
        "information retrieval. Cambridge University Press.",

        "McKinney, W. (2010). Data structures for statistical computing in Python. "
        "Proceedings of the 9th Python in Science Conference, 56–61.",

        "MinIO. (2024). MinIO object store documentation. Trực tuyến tại "
        "https://min.io/docs/minio/linux/index.html.",

        "Ngonidze, N. (2024). TensorFlow 2.0 (Doctoral dissertation, Georgia "
        "Institute of Technology). (Tập chuyên khảo về cơ chế nạp trì hoãn và cải "
        "tiến hiệu năng).",

        "O'Reilly Media. (2022). Designing data-intensive applications: The big "
        "ideas behind reliable, scalable, and maintainable systems (2nd ed.). "
        "O'Reilly.",

        "Park, J., & Kim, J. (2021). A deep learning approach to stock price "
        "prediction. In Proceedings of the 2021 International Conference on "
        "Innovations in Information Technology (pp. 1–6). IEEE.",

        "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. "
        "Journal of Machine Learning Research, 12, 2825–2830.",

        "Pérez, F., & Granger, B. E. (2007). IPython: A system for interactive "
        "scientific computing. Computing in Science & Engineering, 9(1), 21–29.",

        "Pinson, P., & Wolfers, J. (2005). Testing for stationarity in panel data: "
        "Some Monte Carlo evidence and an empirical test. Journal of Business & "
        "Economic Statistics, 23(2), 169–190.",

        "Politis, D. N., & Romano, J. P. (1994). The stationary bootstrap. Journal "
        "of the American Statistical Association, 89(428), 1303–1313.",

        "Raschka, S. (2022). Machine learning with PyTorch and scikit-learn: "
        "Deploy machine learning algorithms with PyTorch. Packt.",

        "Ross, S. M. (2014). A first course in probability (9th ed.). "
        "McGraw-Hill.",

        "Rubinstein, A. (1987). Noise and speculation in financial markets. "
        "Journal of Economic Perspectives, 1(1), 35–54.",

        "Seitz, F., & Stick, C. (2021). Smart money: High-performance trading "
        "strategies. Wiley.",

        "Shumway, R. H., & Stoffer, D. S. (2017). Time series analysis: Its "
        "applications and practice (5th ed.). Springer.",

        "Sculley, D., Holt, G., Golovin, D., et al. (2015). Hidden technical debt "
        "in machine learning systems. In Advances in Neural Information Processing "
        "Systems 28 (pp. 2503–2511).",

        "Sutton, R. S., & Barto, A. G. (2018). Reinforcement learning: An "
        "introduction (2nd ed.). MIT Press.",

        "Team, P. D. (2023). Polars: User guide. Trực tuyến tại "
        "https://docs.pola.rs/.",

        "Van Buuren, S., & Groothuis-Oudshoorn, K. (2011). mice: Multivariate "
        "imputation by chained equations in R. Journal of Statistical Software, "
        "45(3), 1–67.",

        "Vaswani, A., Shazeer, N., Parmar, N., et al. (2017). Attention is all you "
        "need. In Advances in Neural Information Processing Systems 30 "
        "(pp. 5998–6008).",

        "Varghese, B., & Poth, G. (2023). Next-generation data infrastructure "
        "architecture for AI-enabled applications: Limitations and challenges. "
        "Journal of Big Data, 10(1), 1–23.",

        "W3C. (2023). Web content accessibility guidelines (WCAG) 2.2. World Wide "
        "Web Consortium. Trực tuyến tại https://www.w3.org/TR/WCAG22/.",

        "Wilder, J. (1978). New concepts in technical trading systems. Trend "
        "Research.",

        "Yin, R. K. (2018). Machine learning with PyTorch: A gentle introduction "
        "for developers. Packt.",

        "Zaremba, W., Sutskever, I., & Le, Q. V. (2015). Reinforcement learning "
        "with recurrent neural networks. In Proceedings of the 3rd International "
        "Conference on Learning Representations (ICLR).",

        "Zhang, G., & Li, S. (2024). Data engineering for AI: The trifecta of "
        "data quality, governance, and observability. Manning Publications.",
    ]

    for i, r in enumerate(refs, 1):
        T.reference(i, r)


# =====================================================================
#  PHU LUC
# =====================================================================
def build_appendix():
    T.chapter("PHỤ LỤC")

    T.h1("Phụ lục A. Bản đồ mã nguồn theo chương")
    T.p(
        "Bảng 26 giúp người đọc đối chiếu từng phần trình bày trong đồ án với vị trí "
        "hiện thực trong mã nguồn.")

    T.table(
        ["Nội dung trong đồ án", "Vị trí trong mã nguồn", "Chương"],
        [
            ["Kiến trúc tổng thể", "backend/app/main.py, frontend/src/App.tsx", "3, 4"],
            ["Luồng dữ liệu ba tầng", "backend/app/lakehouse/{bronze,silver,gold}.py",
             "2, 3, 4"],
            ["Quản lý chất lượng dữ liệu",
             "backend/app/lakehouse/{plausibility,session}.py, "
             "backend/app/core/quality_gate.py", "2, 4"],
            ["Tính đặc trưng và chỉ báo",
             "backend/app/features/{technical_features,advanced_features,"
             "target_features}.py", "3, 4"],
            ["Huấn luyện và đánh giá mô hình",
             "backend/app/forecasting/{preprocessing,linear_regression,arima,lstm}.py",
             "4, 5"],
            ["Dự báo đa bước", "backend/app/forecasting/{multistep,predictor}.py", "4"],
            ["Sổ đăng ký mô hình",
             "backend/app/forecasting/model_registry.py", "3, 4"],
            ["Khung backtest",
             "backend/app/backtesting/{engine,portfolio,metrics}.py", "2, 4, 5"],
            ["Chiến lược giao dịch",
             "backend/app/backtesting/strategies/{ma_crossover,rsi_strategy}.py", "3, 4"],
            ["Đường cơ sở mua và giữ", "backend/app/backtesting/benchmark.py", "2, 5, 6"],
            ["Kiểm định walk-forward",
             "backend/app/backtesting/walk_forward.py", "2, 5, 6"],
            ["Trợ lý AI và bộ công cụ",
             "backend/app/agent/agent.py, backend/app/agent/tools/", "3, 4, 5"],
            ["Định tuyến API",
             "backend/app/api/v1/endpoints/ — 71 đường dẫn thuộc 12 nhóm", "3, 4"],
            ["Cơ sở dữ liệu quan hệ",
             "backend/app/database/{models,repositories}/", "3, 4"],
            ["Giao diện người dùng",
             "frontend/src/{pages,components,api,hooks}/", "3, 4, 6"],
            ["Bộ kiểm thử", "backend/tests/ (1.782 kiểm thử)", "6"],
            ["Báo cáo kiểm định đa mã",
             "backend/scripts/run_multi_symbol_walkforward.py, "
             "backend/data/multi_symbol_walkforward.json", "6"],
        ],
        "Bảng 26. Bản đồ từ nội dung đồ án tới mã nguồn hiện thực",
        widths=[4.4, 8.0, 2.6], size=12)

    T.h1("Phụ lục B. Ma trận truy vết yêu cầu đề tài")
    T.p(
        "Bảng 27 đối chiếu từng mục tiêu đề ra ở Phần Mở đầu với phần thực hiện và "
        "bằng chứng tương ứng, nhằm chứng minh rằng mọi mục tiêu đều có sản phẩm cụ "
        "thể.")

    T.table(
        ["Mục tiêu đề ra", "Phần thực hiện", "Bằng chứng kiểm chứng"],
        [
            ["Kiến trúc ba tầng có truy vết", "Mục 3.3, mục 4.2, mục 4.3",
             "Tệp truy vết và tệp báo cáo chất lượng cho từng mã; kiểm thử tính lặp lại"],
            ["Cơ chế quản lý chất lượng", "Mục 2.2, mục 4.3.3",
             "Bảy lớp kiểm tra; bảy mươi bốn kiểm thử liên quan"],
            ["Ba nhóm mô hình dự báo", "Mục 4.4, mục 6.2",
             "Bảng 17; kiểm thử cho LSTM và ARIMA"],
            ["Khung backtest trung thực", "Mục 2.4, mục 4.5, mục 5.2",
             "Mười kiểm thử hạch toán; sáu kiểm thử đường cơ sở"],
            ["Phương pháp kiểm định walk-forward", "Mục 2.5, mục 5.3, mục 6.4",
             "Bảng 18, Bảng 21; sáu kiểm thử hồi quy"],
            ["Trợ lý AI gọi công cụ", "Mục 2.6, mục 3.6, mục 5.4",
             "Mười bảy công cụ; nhật ký lần gọi công cụ; đường dự phòng tất định"],
            ["Giao diện người dùng", "Mục 3.7, mục 4.8",
             "Bảy trang; đa ngôn ngữ; quản lý cache theo mã cổ phiếu"],
            ["Bộ kiểm thử tự động", "Mục 6.1",
             "1.782 kiểm thử thu thập được, không thất bại; ba bất biến then chốt"],
        ],
        "Bảng 27. Ma trận truy vết giữa mục tiêu, phần thực hiện và bằng chứng",
        widths=[4.6, 4.0, 6.4], size=12)

    T.h1("Phụ lục C. Câu hỏi phản biện thường gặp khi bảo vệ")
    T.p(
        "Phụ lục này tổng hợp những câu hỏi mà nhóm dự đoán giám khảo có thể đặt ra, "
        "kèm câu trả lời đã được chuẩn bị. Các câu trả lời được viết theo nguyên tắc "
        "trung thực: nêu rõ số liệu, nêu rõ hạn chế, và không tuyên bố điều mà đồ án "
        "chưa đo được.")

    qa = [
        ("Dữ liệu của em lấy ở đâu, có chắc là thật?",
         "Từ giao diện dữ liệu bảng của Yahoo Finance cho thị trường quốc tế và bảng "
         "giá của SSI iBoard cho thị trường Việt Nam, qua chuỗi chuyển đổi dự phòng. "
         "Mỗi bản ghi tầng ghi thô lưu tên nhà cung cấp và thời điểm thu thập; mỗi mã "
         "có một tệp truy vết. Hệ thống không có dữ liệu mẫu ở bất kỳ đâu: khi "
         "không tìm thấy dữ liệu, nó báo lỗi thay vì trả về số giả, và có một kịch "
         "bản kiểm thử đối chiếu trực tiếp với nguồn ngoài."),
        ("Em có bị nhìn thấy tương lai không?",
         "Không, và đây là ba cơ chế cụ thể. Thứ nhất, cột đáp án luôn được tạo bằng "
         "cách dịch chuỗi đúng một phiên, còn đặc trưng đầu vào chỉ dùng dữ liệu quá "
         "khứ. Thứ hai, tập huấn luyện, kiểm định và kiểm tra được chia theo thứ tự "
         "thời gian, không xáo trộn. Thứ ba, tín hiệu giao dịch được dịch đúng một bước "
         "trước khi mô phỏng. Đề tài còn có bài kiểm thử riêng chứng minh cơ chế ngữ "
         "cảnh khởi động trong kiểm định không rò rỉ."),
        ("Em có tối ưu trên tập kiểm tra không?",
         "Không. Tham số chiến lược được chọn trên đoạn huấn luyện, đoạn kiểm tra "
         "hoàn toàn chưa từng được nhìn thấy. Với các mô hình học máy, cơ chế dừng "
         "sớm dùng tập kiểm định và tập kiểm tra chỉ dùng để đo một lần cuối. Lưu ý "
         "rằng trong phiên bản hiện tại, tham số của hai chiến lược được giữ cố định "
         "theo giá trị mặc định chứ chưa tối ưu tự động trên đoạn huấn luyện – đây là "
         "một hạn chế đã được nêu tường minh trong Bảng 22."),
        ("Con số lợi nhuận hơn ba trăm phần trăm có thật không?",
         "Con số đó đúng về mặt kế toán: hệ thống tự kiểm tra rằng tổng lãi lỗ của "
         "các giao dịch bằng đúng vốn cuối trừ vốn đầu, và sai số tuyệt đối nhỏ hơn "
         "một nghìn phần triệu. Nhưng nó không phải thành tựu của chiến lược: AAPL "
         "tăng mạnh trong thập kỷ đó, và chiến lược mua và giữ cũng được gần như vậy. "
         "Chính vì thế hệ thống có tầng kiểm định walk-forward, và kết quả đa mã của nó "
         "nói rằng trên 91,1% số mã, chiến lược không vượt được đường cơ sở. Nhóm báo "
         "cáo cả hai."),
        ("Kết quả walk-forward không tốt, vậy đồ án có ích không?",
         "Đó là đóng góp chứ không phải hạn chế. Nếu hệ thống chỉ báo con số hơn ba "
         "trăm phần trăm mà thiếu tầng kiểm định này, nó sẽ tạo ấn tượng giả – và "
         "đó chính là lỗi phổ biến nhất trong các đồ án cùng chủ đề. Tầng kiểm định ở "
         "đây đóng hai vai trò: đo xu hướng quá khớp của chiến lược, và chứng minh "
         "tính trung thực của bộ backtest – nếu tầng kiểm định trả về toàn số không, đó "
         "là dấu hiệu bộ backtest sai chứ không phải chiến lược kém."),
        ("Mô hình nào tốt nhất?",
         "Trên tập kiểm tra của AAPL, hồi quy tuyến tính có sai số tuyệt đối trung bình "
         "thấp nhất, là 2,994 đơn vị. Nhưng nhóm không tuyên bố mô hình nào tốt nhất "
         "nói chung, vì cả ba mô hình đều có tỷ lệ đúng hướng quanh năm mươi phần "
         "trăm, tức gần như không có kỹ năng dự đoán hướng vượt quá mức ngẫu nhiên. "
         "Hệ thống hiển thị cả ba mô hình cùng bốn chỉ số trên cùng một tập kiểm tra "
         "để người đọc tự đánh giá."),
        ("Hệ thống chịu được tải không?",
         "Với một người dùng cục bộ thì có, và các nút throttling đã được đo và xử lý: "
         "bộ nhớ đệm dung lượng 256 mục kèm thời gian sống 900 giây, ghi phân vùng "
         "song song, đếm số đối tượng trong tiến trình con, cổng ưu tiên người dùng, "
         "và nhóm tiến trình riêng cho việc nặng. Phép kiểm định một mã rút từ chín "
         "mươi sáu giây xuống khoảng hai giây. Nhóm ghi rõ đây là thiết kế cho môi "
         "trường nghiên cứu một người dùng, không phải hệ thống nhiều người dùng."),
        ("Nếu kho đối tượng không hoạt động thì sao?",
         "Hệ thống có phương án dự phòng lưu trên tệp cục bộ. Một nhà máy chọn phương "
         "án lưu trữ theo cấu hình, và cả hai phương án cài đặt cùng một giao diện "
         "lập trình, nên toàn bộ đường ống dữ liệu không cần biết nó đang nói chuyện "
         "với hệ thống lưu trữ nào. Thiếu kho đối tượng thì hệ thống chậm đi chứ "
         "không sập."),
        ("Vì sao dùng cách gọi công cụ thay vì huấn luyện lại mô hình ngôn ngữ?",
         "Vì mô hình ngôn ngữ không thể biết giá cổ phiếu hôm nay, không thể tự tính "
         "tỷ lệ đúng hướng của một mô hình, và mọi con số do nó sinh ra đều không "
         "kiểm chứng được. Với cơ chế gọi công cụ, mỗi con số trong câu trả lời đến "
         "từ phép tính thật trên kho dữ liệu và có một lời gọi công cụ tương ứng trong "
         "nhật ký. Đó là điểm phân biệt một trình diễn trợ lý với một hệ thống nghiên "
         "cứu."),
        ("Đồ án này có thể dùng để giao dịch thật không?",
         "Không, và đồ án không tuyên bố như vậy. Danh mục chỉ cho phép mua và giữ một "
         "vị thế, không xử lý bán khống, không tính thuế, không tính chi phí vay, và "
         "mọi kết quả đều kèm ghi chú rằng kết quả lịch sử không phải bảo đảm lợi "
         "nhuận tương lai. Những điều còn thiếu cho môi trường sản xuất đã được liệt "
         "kê tường minh ở phần hạn chế."),
    ]

    for i, (q, a) in enumerate(qa, 1):
        T.p(f"Câu hỏi {i}. {q}", indent=0.0, bold=True, before=6, after=0)
        T.p(f"Trả lời: {a}", indent=0.0, after=4)

    T.h1("Phụ lục D. Danh mục hình và bảng")
    T.p(
        "Danh mục đầy đủ các hình và bảng đã được trình bày ở phần Danh mục các hình "
        "ảnh và Danh mục các bảng biểu trong phần đầu tài liệu, với số thứ tự và "
        "số trang được sinh tự động từ nội dung thực tế của tài liệu. Phụ lục này "
        "ghi lại định mốc bố cục để thuận tiện tra cứu khi đọc từng chương.")

    T.table(
        ["Chương", "Nội dung", "Số hình", "Số bảng"],
        [
            ["Phần Mở đầu", "Tính cấp thiết, mục đích, đối tượng và phạm vi nghiên "
             "cứu, công trình liên quan, phương pháp, kết quả dự kiến", "—", "—"],
            ["Chương 1", "Khảo sát thực trạng, hệ thống tương tự, xác định yêu cầu và "
             "phân tích yêu cầu", "1", "2"],
            ["Chương 2", "Cơ sở lý thuyết: kiến trúc kho dữ liệu, quản lý chất lượng, "
             "mô hình dự báo, kiểm thử chiến lược, kiểm định walk-forward, trợ lý AI",
             "1", "—"],
            ["Chương 3", "Phân tích và thiết kế hệ thống: mô tả, kiến trúc, thiết kế "
             "kho dữ liệu, thiết kế dự báo, thiết kế khung kiểm thử, thiết kế trợ lý "
             "AI, thiết kế giao diện, tổng hợp quyết định thiết kế", "3", "8"],
            ["Chương 4", "Cài đặt và xây dựng hệ thống: môi trường, tầng Bronze, tầng "
             "Silver và Gold, bộ dự báo, khung backtest, kiểm định, trợ lý AI, giao diện, "
             "tối ưu hiệu năng", "1", "6"],
            ["Chương 5", "Bộ dự báo, khung kiểm thử chiến lược, phương pháp kiểm định "
             "walk-forward, trợ lý AI", "4", "2"],
            ["Chương 6", "Kiểm thử tự động, đánh giá bộ dự báo, đánh giá chiến lược trên "
             "một mã và đa mã, đánh giá chất lượng dữ liệu, trợ lý AI, hiệu năng, đánh giá "
             "tổng hợp", "6", "6"],
            ["Phần Kết luận", "Kết quả đạt được, ưu điểm và hạn chế, hướng phát triển",
             "—", "1"],
            ["Phụ lục", "Bản đồ mã nguồn, ma trận truy vết, câu hỏi phản biện, định mốc "
             "hình và bảng", "—", "3"],
        ],
        "Bảng 28. Định mốc phân bố hình ảnh và bảng biểu theo từng chương",
        widths=[2.8, 8.0, 2.4, 2.4], size=12)
