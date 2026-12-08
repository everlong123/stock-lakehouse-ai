# -*- coding: utf-8 -*-
"""Phan 5: CHUONG 4 (cai dat) + CHUONG 5 (bo du bao, kiem chung, tro ly AI)."""

# Tạo chương triển khai hệ thống và mô tả dự báo, kiểm chứng, trợ lý.
import os
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, BOMON,
                    KHOA, TRUONG, DE_TAI, THOI_GIAN, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, qn, OxmlElement)

# =====================================================================
#  CHUONG 4
# =====================================================================
def build_chapter4():
    T.chapter("CHƯƠNG 4: CÀI ĐẶT VÀ XÂY DỰNG HỆ THỐNG")

    T.p(
        "Chương này trình bày quá trình cài đặt hệ thống, từ môi trường vận hành, "
        "tổ chức mã nguồn cho tới chi tiết của từng thành phần chính: đường ống dữ "
        "liệu ba tầng, cổng chất lượng, khung backtest, bộ kiểm định walk-forward, "
        "trợ lý AI và giao diện người dùng. Những đoạn nào có con số đo được đều "
        "được trích từ tệp kết quả lưu trong hệ thống, không phải ước lượng.")

    T.h1("4.1. Môi trường vận hành và tổ chức mã nguồn")
    T.h2("4.1.1. Thành phần hạ tầng")
    T.p(
        "Toàn bộ hệ thống được đóng gói bằng Docker Compose gồm bốn dịch vụ: "
        "MinIO cung cấp kho đối tượng tương thích S3, MySQL lưu siêu dữ liệu, "
        "máy chủ FastAPI phục vụ 71 đường dẫn API và máy chủ Vite phục vụ giao diện "
        "web. Cách khởi động được gói trong hai kịch bản PowerShell giúp việc dựng "
        "môi trường cho giám khảo chỉ còn một lệnh.")
    T.table(
        ["Thành phần", "Công nghệ", "Phiên bản", "Vai trò"],
        [
            ["Máy chủ ứng dụng", "FastAPI + Uvicorn", "Python 3.11", "Định tuyến, "
             "nghiệp vụ, truy cập kho dữ liệu, phục vụ 71 đường dẫn API"],
            ["Kho đối tượng", "MinIO", "Bản cộng hồ 2024", "Lưu tệp Parquet của ba "
             "tầng, có phương án dự phòng lưu tệp cục bộ"],
            ["Cơ sở dữ liệu quan hệ", "MySQL", "8.0", "Siêu dữ liệu người dùng, lịch sử "
             "huấn luyện, lịch sử kiểm thử, sổ đăng ký dự báo"],
            ["Giao diện web", "React + Vite + TypeScript", "React 18, Vite 5",
             "Bảy trang tra cứu, trực quan hoá kết quả và trợ lý AI"],
            ["Hàng đợi tác vụ", "APScheduler", "—", "Chạy tác vụ cuối phiên theo lịch "
             "cron khai báo trong tệp cấu hình"],
        ],
        "Bảng 11. Các thành phần hạ tầng của hệ thống", widths=[3.6, 3.8, 3.0, 5.6],
        size=12)

    T.h2("4.1.2. Cấu trúc mã nguồn")
    T.p(
        "Mã nguồn được tổ chức theo kiến trúc phân tầng, mỗi gói có trách nhiệm rõ "
        "ràng để một thay đổi ở tầng trên không lan xuống tầng dưới.")
    T.table(
        ["Gói", "Trách nhiệm", "Vài mô-đun tiêu biểu"],
        [
            ["app/api", "Định tuyến và định dạng trả về thống nhất",
             "endpoints/, deps/"],
            ["app/services", "Lớp nghiệp vụ điều phối giữa API và dữ liệu",
             "market_service, backtest_service, forecast_service, agent_service"],
            ["app/lakehouse", "Đọc ghi ba tầng, quản lý chất lượng, truy vết",
             "bronze, silver, gold, plausibility, session, parquet_manager"],
            ["app/features", "Tính đặc trưng và chỉ báo kỹ thuật",
             "technical_indicators, advanced_features, target_features"],
            ["app/forecasting", "Huấn luyện, đánh giá và dự báo",
             "preprocessing, linear, arima, lstm, multistep, model_registry"],
            ["app/backtesting", "Mô phỏng giao dịch và kiểm định ngoài mẫu",
             "engine, portfolio, strategies, metrics, benchmark, walk_forward"],
            ["app/agent", "Cơ chế gọi công cụ và trợ lý hội thoại",
             "agent, tools/"],
            ["app/core", "Hạ tầng dùng chung: cấu hình, bộ nhớ đệm, tác vụ nặng",
             "config, cache, request_gate, heavy_worker, scheduler"],
            ["app/database", "Mô hình cơ sở dữ liệu và di trú",
             "models/, repositories/, alembic/"],
            ["frontend/src", "Giao diện bảy trang và lớp gọi API",
             "pages/, components/, api/, hooks/"],
        ],
        "Bảng 12. Cấu trúc mã nguồn và trách nhiệm của từng gói",
        widths=[3.4, 6.4, 6.2], size=12)

    T.h2("4.1.3. Cơ chế chuyển đổi nhà cung cấp dữ liệu")
    T.p(
        "Hệ thống kết nối tám nhà cung cấp dữ liệu, trong đó hai nhà cung cấp chính "
        "là giao diện dữ liệu bảng của Yahoo Finance cho thị trường quốc tế và bảng "
        "giá của SSI iBoard cho thị trường Việt Nam. Điểm thiết kế quan trọng là "
        "mỗi bản ghi ở tầng Bronze đều mang cột nguồn, cho phép truy vết đúng nhà "
        "cung cấp đã sinh ra nó.")
    T.p(
        "Để đối phó với việc một nhà cung cấp lỗi hoặc giới hạn tần suất, hệ thống "
        "dùng chuỗi chuyển đổi dự phòng và một cầu dao mạch. Cầu dao mạch theo dõi "
        "tỷ lệ thất bại của từng nhà cung cấp; khi tỷ lệ này vượt ngưỡng trong một "
        "khoảng thời gian, nhà cung cấp đó bị tạm ngưng và các lệnh gọi được chuyển "
        "sang nhà cung cấp kế tiếp. Cơ chế này được kiểm thử bằng bài kiểm thử "
        "riêng cho biên lịch sử nhà cung cấp, nhằm chứng minh rằng hệ thống không "
        "ghi nhận dữ liệu nào khi nhà cung cấp trả về lỗi.")
    T.p(
        "Một chi tiết được ghi nhận là trong quá trình phát triển, hệ thống từng có "
        "một đường dẫn dữ liệu thời gian thực nhận bar qua WebSocket và đẩy xuống "
        "trình duyệt bằng cơ chế dòng sự kiện. Đường dẫn này đã bị gỡ bỏ hoàn toàn "
        "vì đo được bộ nhớ đệm luôn rỗng: không có mã nào, không có bar nào, do "
        "không còn nguồn đẩy dữ liệu vào. Bỏ một màn hình trống còn tốt hơn giữ nó "
        "rồi giải thích rằng đang trong giai đoạn thử nghiệm. Vì dữ liệu thời gian "
        "thực chưa từng ghi vào tầng Bronze, việc gỡ bỏ không làm mất bản ghi nào.")

    T.h1("4.2. Cài đặt tầng Bronze")
    T.h2("4.2.1. Ghi bổ sung và bất biến")
    T.p(
        "Tầng Bronze chỉ ghi thêm và không bao giờ sửa đè. Mỗi bản ghi gồm dữ liệu "
        "bar cùng hai cột truy vết là tên nhà cung cấp và thời điểm thu thập. Để "
        "ghi bổ sung là idempotent – chạy lại cùng một ngày dữ liệu không tạo ra bản "
        "ghi trùng – tệp Parquet được ghi theo nguyên tắc ghi đè toàn bộ tệp của "
        "mã và năm tháng đó sau khi đọc lại nội dung cũ và ghép thêm bản ghi mới.")
    T.p(
        "Cơ chế này có một hệ quả thú vị: nếu một bản ghi sai từng được ghi vào, "
        "lần chạy tiếp theo sẽ viết lại toàn bộ tệp và bản ghi sai vẫn còn đó. Đây "
        "là điểm yếu có ý thức của nguyên tắc bất biến: nó ưu tiên khả năng truy vết "
        "và khả năng tái dựng hơn là tiện lợi trong việc sửa dữ liệu. Hệ thống xử "
        "lý điều đó bằng cách đặt mọi bản ghi bị loại ở tầng Silver vào thư mục lỗi "
        "riêng kèm lý do, thay vì sửa đè tầng Bronze.")

    T.h2("4.2.2. Bộ lọc hợp lý và nhận diện gãy thang giá")
    T.p(
        "Trước khi ghi vào tầng Bronze, mỗi bản ghi đi qua bộ lọc hợp lý kiểm tra "
        "giá có dương không, khối lượng có không âm không, mốc thời gian có nằm "
        "trong phiên giao dịch không, và giá có lệch khỏi mức trung vị lịch sử quá xa "
        "không. Bộ lọc dùng hai mốc tham chiếu riêng biệt: mức đáy của chuỗi giá "
        "và mức trung vị toàn cục, nhằm phân biệt hai câu hỏi khác nhau.")
    T.p(
        "Song song với đó, bộ phát hiện gãy thang giá tìm các bước nhảy cục bộ bất "
        "thường trong chuỗi giá điều chỉnh, kết hợp với độ rộng toàn cục của điểm "
        "gãy để phân biệt với biến động bình thường. Bộ kiểm thử dành riêng mười "
        "bốn trường hợp cho cơ chế này, bao gồm trường hợp gãy thang thật và trường "
        "hợp biến động mạnh nhưng không phải chia tách.")

    T.h2("4.2.3. Phát hiện bar đóng băng giữa phiên")
    T.p(
        "Một tình huống đặc thù đã được phát hiện khi phân tích dữ liệu Việt Nam: "
        "vài bản ghi có giá đóng cửa bằng đúng giá mở cửa và khối lượng bằng không, "
        "đặc biệt là vào những ngày lễ. Quan sát đó cho thấy chúng không phải là "
        "phiên giao dịch hoàn chỉnh mà là ảnh chụp trạng thái giữa phiên của một "
        "phiên đã đóng băng.")
    T.p(
        "Đề tài không xoá các bản ghi này khỏi tầng Bronze, vì xoá ở tầng ghi thô "
        "sẽ phá vỡ nguyên tắc bất biến và làm mất khả năng truy vết. Thay vào đó, "
        "chúng được giữ lại và được đánh dấu bằng quan hệ bao hình giữa giá đóng "
        "cửa, giá cao nhất và giá thấp nhất, để tầng Silver có thể loại chúng ra "
        "một cách có chủ đích. Bộ kiểm thử dành mười bảy trường hợp cho cơ chế "
        "này.")

    T.h1("4.3. Cài đặt tầng Silver và tầng Gold")
    T.h2("4.3.1. Tầng Silver: làm sạch và chuẩn hoá")
    T.p(
        "Tầng Silver thực hiện năm nhóm thao tác: khử trùng lặp theo khóa gồm mã, "
        "mốc thời gian và nhà cung cấp; chuẩn hoá múi giờ và phiên giao dịch theo "
        "từng sàn; sửa lỗi gãy thang giá; loại bỏ bản ghi không hợp lệ; và ghi "
        "tệp truy vết cùng tệp báo cáo chất lượng cho từng mã.")
    T.p(
        "Tệp báo cáo chất lượng ghi lại số bản ghi bị loại theo từng nguyên nhân. "
        "Điểm thiết kế quan trọng là tệp này được cập nhật theo kiểu tích luỹ, "
        "không ghi đè, để có thể trả lời câu hỏi “trong suốt quá trình nạp, hệ "
        "thống đã loại bỏ bao nhiêu bản ghi và vì lý do gì”.")

    T.h2("4.3.2. Tầng Gold: đặc trưng và cột đáp án")
    T.p(
        "Tầng Gold tính toán bộ chỉ báo và đặc trưng, rồi tạo cột đáp án bằng cách "
        "dịch chuỗi giá đóng cửa đúng một phiên về phía trước. Cùng với giá đóng "
        "cửa của phiên kế tiếp, tầng Gold còn sinh tỷ suất sinh lợi của phiên kế "
        "tiếp và nhãn hướng biến động, vốn là nhãn dùng để đánh giá tỷ lệ đúng "
        "hướng.")
    T.p(
        "Yêu cầu quan trọng nhất của tầng Gold là tính lại được. Nếu tầng Silver đã "
        "chứa đặc trưng từ lần chạy trước, lần chạy mới phải khôi phục về đúng tập "
        "cột gốc trước khi tính toán lại, nếu không các đặc trưng cũ và mới sẽ "
        "trộn lẫn. Bộ kiểm thử kiểm tra tính lặp lại này bằng cách chạy hai lần "
        "liên tiếp và so sánh kết quả byte cho byte.")

    T.h2("4.3.3. Cổng chất lượng bảy lớp")
    T.p(
        "Cổng chất lượng chạy bảy lớp kiểm tra độc lập và ghi kết quả vào tệp "
        "`_quality.json`. Bảng 13 trình bày đầy đủ.")
    T.table(
        ["Lớp kiểm tra", "Câu hỏi trả lời", "Hành động khi phát hiện"],
        [
            ["Tính hợp lý", "Giá và khối lượng có nằm trong miền giá trị hợp lý không",
             "Loại bản ghi và đếm vào báo cáo lỗi"],
            ["Khớp tầng", "Giá ở tầng Gold có khớp tầng đang bật không",
             "Loại bản ghi, ghi lại tên nhà cung cấp sai"],
            ["Toàn vẹn", "Chuỗi có bị đứt đoạn hoặc thiếu phiên không",
             "Ghi nhận vào báo cáo, không sửa dữ liệu"],
            ["Tính mới", "Dữ liệu đã được cập nhật trong khoảng thời gian cho phép chưa",
             "Đánh dấu cần chạy lại pipeline"],
            ["Khớp nguồn", "Các nhà cung cấp có thống nhất về giá không",
             "Loại bản ghi xung đột, trừ trường hợp bar giữa phiên"],
            ["Ảnh chụp giữa phiên", "Bản ghi có phải bar đóng băng giữa phiên không",
             "Loại khỏi tầng phân tích, giữ lại ở tầng Bronze"],
            ["Sửa thang giá", "Có điểm gãy thang giá chưa được sửa không",
             "Ghi nhận điểm gãy và mức điều chỉnh đã áp dụng"],
        ],
        "Bảng 13. Bảy lớp kiểm tra của cổng chất lượng dữ liệu",
        widths=[4.0, 6.6, 5.4], size=12)
    T.p(
        "Để giữ được tính khả thi khi tập mã lớn, cổng chạy theo lịch luân phiên: mỗi "
        "lượt kiểm tra một lát cắt của tập mã, và các lát cắt tích luỹ dần nên một "
        "chu kỳ quét đầy đủ vẫn hoàn tất. Trạng thái luân phiên được lưu xuống đĩa "
        "để việc khởi động lại không làm mất phần đã kiểm tra.")

    T.h1("4.4. Cài đặt bộ dự báo")
    T.h2("4.4.1. Tiền xử lý và chia tập theo thời gian")
    T.p(
        "Hàm chia tập của hệ thống cố ý không sử dụng hàm chia ngẫu nhiên của thư "
        "viện học máy. Thay vào đó, nó sắp xếp dữ liệu theo mốc thời gian rồi cắt "
        "theo ba tỷ lệ cấu hình được, mặc định là bảy mươi phần trăm huấn luyện, "
        "mười lăm phần trăm kiểm định và mười lăm phần trăm kiểm tra.")
    T.p(
        "Bộ chuẩn hoá cũng được tách thành hai hàm riêng biệt: một hàm hiệu chỉnh "
        "trên tập huấn luyện và một hàm áp dụng cho tập kiểm định và tập kiểm tra. "
        "Việc tách này được thực hiện cố ý để ngăn chặn tình huống tính lại bộ chuẩn "
        "hoá trên toàn bộ dữ liệu – một thói quen rất phổ biến và rất dễ mắc phải.")

    T.h2("4.4.2. Hồi quy tuyến tính")
    T.p(
        "Mô hình hồi quy tuyến tính được xây dựng theo dạng đường ống của thư viện "
        "scikit-learn, gồm bước chuẩn hoá và bước hồi quy, kèm hạt giống ngẫu "
        "nhiên cố định để kết quả tái lập được. Đây là mô hình chạy chính cho dự "
        "báo phiên kế tiếp trên quy mô toàn bộ tập mã, vì thời gian huấn luyện "
        "đo được chỉ khoảng hai giây trên một mã.")
    T.p(
        "Kết quả đánh giá trên tập kiểm tra của AAPL cho thấy sai số tuyệt đối trung "
        "bình là 3,018 đơn vị, sai số bình phương trung bình căn bậc hai là 4,282, "
        "sai số phần trăm tuyệt đối trung bình là 1,088% và tỷ lệ đúng hướng là "
        "52,53% trên 375 điểm kiểm tra.")

    T.h2("4.4.3. Mô hình ARIMA")
    T.p(
        "Mô hình ARIMA bậc năm, sai số bậc một, sai số bậc không được cài đặt bằng "
        "thư viện thống kê statsmodels, trên nền tảng SARIMAX. Điểm thiết kế đáng "
        "chú ý là mô hình được dự đoán theo lộ trình một bước: với mỗi ngày trong "
        "tập kiểm tra, mô hình được khớp lại với dữ liệu tính đến thời điểm đó rồi "
        "dự đoán phiên kế tiếp, thay vì dự đoán cả chuỗi còn lại từ một lần khớp "
        "duy nhất.")
    T.p(
        "Lý do của lựa chọn này là tính đúng hướng. Khi dự đoán cả chuỗi còn lại từ "
        "một lần khớp, mô hình sẽ tiến dần về trạng thái mà nó cho rằng chuỗi đang "
        "đi, và sai số tích luỹ. Dự đoán từng bước một mô phỏng đúng tình huống "
        "thực tế, với mức độ tin cậy giảm dần theo số bước dự báo.")
    T.p(
        "Trong quá trình triển khai, một lỗi nghiêm trọng đã được phát hiện: tỷ lệ "
        "đúng hướng của mô hình luôn bằng không. Nguyên nhân là cách so sánh được "
        "hiện thực trước đó so sánh giá dự báo với chính giá dự báo của phiên đó, "
        "chứ không phải với giá thực tế của phiên trước. Cách so sánh đúng phải "
        "lấy dấu của biến động giá thực tế giữa hai phiên liền nhau, rồi so với dấu "
        "của biến động giá dự báo. Sau khi sửa, mô hình ARIMA đạt tỷ lệ đúng hướng "
        "50,79% trên 381 điểm kiểm tra.")

    T.h2("4.4.4. Mạng LSTM")
    T.p(
        "Mạng LSTM gồm hai tầng với cửa sổ nhìn lại sáu mươi phiên, được nạp theo "
        "kiểu trì hoãn để tránh lỗi nạp thư viện khi không dùng tới. Cơ chế dừng "
        "sớm theo tập kiểm định với ngưỡng kiên nhị năm vòng.")
    T.p(
        "Quyết định thiết kế quan trọng nhất của mô hình là dự đoán tỷ suất sinh lợi "
        "thay vì dự đoán mức giá. Lý do rất cụ thể: mức giá của một mã có thể nằm "
        "trong dải từ hai mươi sáu đến một trăm chín mươi sáu đơn vị trong tập huấn "
        "luyện, trong khi giá dự đoán có thể rơi vào vùng ba trăm bốn mươi lăm. "
        "Khi mô hình được huấn luyện để dự đoán mức giá, sai số tuyệt đối trung "
        "bình trên tập kiểm tra đo được là 50,48 đơn vị, con số lớn đến mức mô hình "
        "không còn giá trị sử dụng. Sau khi chuyển sang dự đoán tỷ suất và chuyển "
        "ngược lại giá, sai số giảm xuống 4,24 đơn vị – mức ngang với hồi quy "
        "tuyến tính.")
    T.p(
        "Cùng nguyên lý với bộ chuẩn hoá, việc huấn luyện được thực hiện trên tỷ "
        "suất đã chuẩn hoá theo giá tương đối, kết quả có tính đẳng biến với phép "
        "nhân giá: nhân toàn bộ chuỗi giá của một mã với một hằng số thì dự báo "
        "cũng phải được nhân với cùng hằng số đó. Bộ kiểm thử kiểm tra cả hai "
        "tính chất này.")
    T.p(
        "Kết quả trên tập kiểm tra của AAPL: sai số tuyệt đối trung bình 3,294, sai "
        "số bình phương trung bình căn bậc hai 4,628, sai số phần trăm tuyệt đối trung "
        "bình 1,161% và tỷ lệ đúng hướng 46,86% trên 318 điểm kiểm tra. Thời gian "
        "huấn luyện đo được khoảng mười lăm đến hai mươi lăm giây trên bộ xử lý "
        "trung tâm, và đề tài chủ động chọn chạy trên bộ xử lý trung tâm thay vì yêu "
        "cầu thẻ đồ hoạ.")

    T.h2("4.4.5. Dự báo đa bước bằng cơ chế đệ quy")
    T.p(
        "Dự báo nhiều phiên tương lai được sinh bằng cơ chế đệ quy: dự đoán phiên "
        "kế tiếp, nối giá dự đoán đó vào chuỗi lịch sử, rồi lặp lại cho các phiên "
        "tiếp theo. Cách làm này áp dụng được cho cả ba nhóm mô hình, nhưng kết quả "
        "có hình dạng khác nhau: với mô hình tuyến tính, giá dự báo tiến dần về "
        "đường xu hướng dài hạn của chuỗi; với mô hình ARIMA, mỗi bước dự đoán là "
        "một lần khớp mới nên sai số tích luỹ nhanh hơn.")
    T.p(
        "Kết quả trả về gồm hai mảng: một mảng chứa toàn bộ chuỗi lịch sử kèm giá "
        "dự báo trên tập kiểm tra, và một mảng chỉ chứa phần dự báo tương lai với "
        "giá thực tế bằng rỗng. Nhờ vậy, giao diện có thể vẽ ba đường tách bạch "
        "thay vì một đường liên tục – một đường liên tục giữa dữ liệu đã xảy ra và "
        "dự báo tương lai sẽ là một tuyên bố không có cơ sở.")

    T.h2("4.4.6. Sổ đăng ký mô hình")
    T.p(
        "Mỗi mô hình đã huấn luyện được lưu theo cấu trúc thư mục riêng cho từng mã, "
        "gồm tệp siêu dữ liệu tham số và chỉ số, tệp lịch sử các lần huấn luyện, tệp "
        "trí nhớ mô hình, tệp bộ chuẩn hoá và tệp dự báo dạng Parquet. Nhờ vậy, hệ "
        "thống vẫn hoạt động khi cơ sở dữ liệu quan hệ không khả dụng.")

    T.h1("4.5. Cài đặt khung backtest")
    T.h2("4.5.1. Cấu trúc khung")
    T.p(
        "Khung backtest gồm bốn thành phần: lớp chiến lược trừu tượng định nghĩa "
        "giao diện chung mà mọi chiến lược phải tuân theo; bộ mô phỏng khớp lệnh theo "
        "từng phiên và cập nhật danh mục; bộ tính toán năm chỉ số; và lớp danh mục "
        "chỉ cho phép mua và giữ một vị thế tại mỗi thời điểm.")
    T.p(
        "Quy trình thực thi gồm bốn bước: đọc chuỗi giá từ tầng Gold, chuyển ngược "
        "về Silver rồi Bronze nếu chưa có; sinh tín hiệu từ chiến lược trên dữ liệu "
        "đóng cửa; dịch tín hiệu đúng một bước; và mô phỏng với đầy đủ phí, trượt "
        "giá và ghi giá trị tài khoản sau mỗi phiên.")

    T.h2("4.5.2. Hạch toán danh mục")
    T.p(
        "Khi mua, giá thực hiện được đẩy lên bằng trượt giá, số tiền có thể dùng "
        "được chia cho giá đó để suy ra số lượng cổ phiếu, và tổng chi phí bao gồm "
        "giá trị mua cộng phí giao dịch. Phí mua được ghi nhớ lại để trừ khi đóng "
        "vị thế, nhờ đó lãi lỗ của một giao dịch phản ánh đúng chi phí đã trả.")

    T.h2("4.5.3. Kiểm thử bất biến kế toán")
    T.p(
        "Bộ kiểm thử dành mười trường hợp cho hạch toán, trong đó bất biến trung "
        "tâm là mối quan hệ: tổng lãi lỗ của các giao dịch phải bằng đúng vốn cuối "
        "trừ vốn đầu. Bộ kiểm thử này đã bắt được lỗi trừ thiếu phí mua trong "
        "công thức lãi lỗ – một lỗi mà mắt thường không phát hiện được, vì các "
        "con số đều nhìn hợp lý, chỉ có mối quan hệ giữa chúng là sai.")

    T.h2("4.5.4. Chiến lược giao cắt đường trung bình động và chiến lược chỉ số sức mạnh tương đối")
    T.p(
        "Hai chiến lược mẫu được cài đặt đầy đủ. Chiến lược giao cắt đường trung bình "
        "động với tham số hai mươi và năm mươi phiên phát tín hiệu mua khi đường "
        "ngắn hạn cắt lên đường dài hạn và tín hiệu bán khi cắt xuống. Chiến lược "
        "chỉ số sức mạnh tương đối với tham số mười bốn phiên, ngưỡng ba mươi và "
        "bảy mươi, phát tín hiệu mua khi chỉ số dưới ngưỡng quá bán và tín hiệu bán "
        "khi vượt ngưỡng quá mua.")

    T.h1("4.6. Cài đặt phương pháp kiểm định walk-forward")
    T.p(
        "Bộ kiểm định walk-forward lặp qua từng cửa sổ trượt, mỗi cửa sổ gồm một "
        "đoạn huấn luyện và một đoạn kiểm tra liên tiếp. Ba điểm kỹ thuật tinh vi "
        "đã được xử lý trong quá trình triển khai và được bảo vệ bằng bài kiểm thử "
        "hồi quy riêng.")
    T.bullet(
        "Ngữ cảnh khởi động: đoạn kiểm tra mười hai mươi phiên không đủ dữ liệu để "
        "tính đường trung bình động năm mươi phiên, nên tín hiệu luôn bằng rỗng. "
        "Cách sửa là nối phần đuôi của đoạn huấn luyện vào trước đoạn kiểm tra để "
        "khởi động chỉ báo, rồi loại bỏ hoàn toàn phần ngữ cảnh này khỏi tín hiệu "
        "thực thi và khỏi mô phỏng. Số giao dịch đo được tăng từ không lên bốn mươi "
        "mốt giao dịch.")
    T.bullet(
        "Cửa sổ huấn luyện cố định độ dài và trượt cùng cửa sổ kiểm tra, tránh việc "
        "cửa sổ huấn luyện lớn dần vô hạn theo thời gian.")
    T.bullet(
        "Chuẩn hoá theo năm cho cả hai vế của tỷ lệ quá khớp, để lợi nhuận sáu tháng "
        "và lợi nhuận một tháng được so sánh trên cùng thang đo. Tỷ lệ quá khớp đo "
        "được giảm từ bảy trăm chín mươi – một con số vô nghĩa – xuống bốn phẩm "
        "không, tức bốn.")

    T.h1("4.7. Cài đặt trợ lý AI")
    T.h2("4.7.1. Danh mục công cụ và lược đồ hàm")
    T.p(
        "Mỗi công cụ được đăng ký với một lược đồ hàm gồm tên, mô tả, danh sách tham "
        "số và kiểu trả về, để mô hình ngôn ngữ biết chính xác cách gọi. Khi trợ "
        "lý nhận một câu hỏi, vòng lặp bắt đầu bằng việc gửi lịch sử hội thoại cùng "
        "danh mục công cụ tới mô hình ngôn ngữ; mô hình có thể trả lời trực tiếp hoặc "
        "yêu cầu gọi một công cụ; kết quả công cụ được đưa lại vào lịch sử và vòng "
        "lặp tiếp tục, tối đa bốn vòng.")
    T.p(
        "Kết quả trả về cho giao diện gồm câu trả lời, danh sách các lần gọi công "
        "cụ kèm thời gian thực hiện và kết quả, cùng mã định danh cuộc trò chuyện để "
        "tra cứu lại sau. Nhờ danh sách lần gọi công cụ, mọi con số trong câu trả "
        "lời đều có thể được truy ngược về phép tính cụ thể trong hệ thống.")

    T.h2("4.7.2. Quản lý ngân sách thời gian và cắt tỉa kết quả")
    T.p(
        "Hệ thống đặt ngân sách thời gian hai tầng: bốn mươi lăm giây cho toàn bộ "
        "mọi lượt gọi mô hình ngôn ngữ trong một lượt trả lời, và bảy mươi lăm giây "
        "cho hạn mức phía máy chủ. Chỉ số phía trình duyệt đặt là chín mươi giây, "
        "cao hơn phía máy chủ một chút, để thông báo của máy chủ luôn thắng và người "
        "dùng nhận được thông báo có hành động được.")
    T.p(
        "Riêng công cụ kiểm định walk-forward trả về một trăm bảy mươi lăm dòng, "
        "tương đương khối dữ liệu JSON năm mươi ba ki lô-b�yte. Gửi toàn bộ lên mô "
        "hình ngôn ngữ sẽ tốn lượng token và đẩy yêu cầu về sát ngưỡng giới hạn "
        "của nhà cung cấp. Đề tài vì vậy chỉ cắt tỉa bản gửi đi, giữ lại mười hai "
        "dòng đầu và mười hai dòng cuối, vì đó là hai thông tin người đọc quan tâm "
        "nhất. Bản lưu trong nhật ký công cụ và bản trả về giao diện vẫn giữ nguyên, "
        "nên không mất dữ liệu nào.")

    T.h2("4.7.3. Đường dự phòng tất định")
    T.p(
        "Khi hết khoá của nhà cung cấp mô hình ngôn ngữ, trợ lý chuyển sang bộ định "
        "tuyến dựa trên từ khoá xử lý trực tiếp. Bộ định tuyến này hoàn toàn tất "
        "định – cùng một câu hỏi cho cùng một kết quả – và cho phép hệ thống vẫn "
        "trình diễn được trước giám khảo.")

    T.h1("4.8. Cài đặt giao diện người dùng")
    T.h2("4.8.1. Bảy trang và các thành phần dùng chung")
    T.p(
        "Giao diện được xây dựng với React và TypeScript, định dạng bằng "
        "TailwindCSS, biểu đồ vẽ bằng Recharts và quản lý dữ liệu từ máy chủ bằng "
        "TanStack Query. Bảng 14 liệt kê bảy trang và các thành phần chính.")
    T.table(
        ["Trang", "Nội dung", "Thành phần dùng chung"],
        [
            ["Tổng quan", "Thống kê ba tầng, trạng thái bảy dịch vụ, chỉ số thị "
             "trường, dải giá mã theo dõi", "StatCard, ServiceStatus, IndexTicker"],
            ["Dữ liệu thị trường", "Bảng phiên giao dịch theo khoảng thời gian, so "
             "sánh nhiều mã trên cùng thang giá, hồ sơ thống kê tổng quan",
             "StockTable, ComparisonChart, SymbolProfile"],
            ["Phân tích kỹ thuật", "Đường trung bình động, đường trung bình lũy "
             "thừa, chỉ số sức mạnh tương đối, chỉ báo phân kỳ, dải Bollinger",
             "IndicatorChart, IndicatorPanel"],
            ["Huấn luyện và dự báo", "So sánh ba mô hình trên cùng tập kiểm tra, biểu "
             "đồ ba đường tách bạch", "ForecastChart, ModelCompareTable"],
            ["Đánh giá chiến lược", "Hai thẻ: backtest một mã có đường cơ sở mua và "
             "giữ; báo cáo kiểm định đa mã theo phân phối và theo nhóm thị trường",
             "EquityChart, DistributionChart, ExchangeBarChart"],
            ["Trợ lý AI", "Hội thoại, nhật ký lần gọi công cụ, lịch sử cuộc trò "
             "chuyện", "ChatPanel, ToolTrace, SessionList"],
            ["Trạng thái hệ thống", "Kết quả bảy lớp kiểm tra chất lượng, số bản ghi "
             "từng tầng, lịch sử chạy", "QualityPanel, LayerCount, PipelineHistory"],
        ],
        "Bảng 14. Danh mục bảy trang của giao diện người dùng", widths=[3.2, 6.6, 6.2],
        size=12)

    T.h2("4.8.2. Quản lý dữ liệu từ máy chủ")
    T.p(
        "Lớp quản lý dữ liệu của giao diện dựa trên TanStack Query thay vì một thư "
        "viện quản lý trạng thái toàn cục thông thường, vì nhu cầu thực tế của bài "
        "toán này là quản lý trạng thái tải dữ liệu chứ không phải trạng thái giao "
        "diện. Bộ thư viện cung cấp sẵn khoá định danh cache theo mã cổ phiếu, bốn "
        "trạng thái tải, thành công, lỗi và dữ liệu, cơ chế thử lại một lần, vô hiệu "
        "hoá cache khi huấn luyện xong và tự động bỏ qua các yêu cầu trùng lặp.")
    T.p(
        "Một lỗi được ghi nhận trong quá trình phát triển đã cho thấy tầm quan trọng "
        "của chi tiết này: khoá định danh cache ban đầu chỉ chứa tên tác vụ mà "
        "không chứa mã cổ phiếu, nên khi người dùng đổi mã, thư viện trả về cache "
        "của mã cũ và không bao giờ tải lại. Biểu đồ không đổi khi đổi mã, và "
        "nguyên nhân thật là thiếu mã cổ phiếu trong khoá. Cách sửa đúng bản chất là "
        "bổ sung mã vào khoá chứ không phải vá triệu chứng.")

    T.h2("4.8.3. Xử lý lỗi và đa ngôn ngữ")
    T.p(
        "Giao diện phân biệt rõ ba trường hợp lỗi: hết thời gian chờ, mất kết nối và "
        "lỗi máy chủ, với thông báo tương ứng, vì ba trường hợp này đòi hỏi cách xử "
        "lý khác nhau từ phía người dùng. Hệ thống hỗ trợ hai ngôn ngữ Việt Nam và "
        "tiếng Anh, thay đổi được ngay trên thanh điều hướng và lưu lại lựa chọn.")

    T.h1("4.9. Tối ưu hiệu năng")
    T.p(
        "Hiệu năng là một trong những yêu cầu bắt buộc của sản phẩm nghiên cứu, vì "
        "một tính năng đúng về lý thuyết nhưng chậm đến mức không ai dùng thì không "
        "phải là tính năng. Bảng 15 tổng hợp các biện pháp tối ưu đã áp dụng kèm "
        "số đo trước và sau.")

    T.table(
        ["Nội dung", "Trước", "Sau", "Cơ chế"],
        [
            ["Kiểm định walk-forward một mã", "96 giây", "khoảng 2 giây",
             "Tách việc nặng sang tiến trình con, có hai nhóm tiến trình riêng cho "
             "tác vụ tương tác và tác vụ nền"],
            ["Duyệt danh sách gần một nghìn mã", "81 giây", "mức chấp nhận được",
             "Bộ nhớ đệm dung lượng 256 mục kèm thời gian sống 900 giây, thay cho "
             "24 mục gây loại bỏ và nạp lại liên tục"],
            ["Đọc dữ liệu theo khoảng thời gian", "quét toàn bộ lịch sử",
             "chỉ đọc tệp liên quan", "Đọc theo cửa sổ thời gian, ghi bổ sung theo "
             "phần đã thay đổi"],
            ["Đếm số bản ghi của ba tầng", "tuần tự", "song song",
             "Đếm số đối tượng trong một tiến trình con để không giữ khoá chung"],
            ["So sánh nhiều mã trên cùng thang", "tuần tự", "song song",
             "Chạy các phép so sánh đồng thời trên các nhóm mã"],
            ["Tải gói JavaScript của trình duyệt", "một gói lớn", "nhiều gói nhỏ",
             "Chia nhỏ để trình duyệt tải song song và chỉ tải phần cần"],
        ],
        "Bảng 15. Các biện pháp tối ưu hiệu năng và số đo kèm theo",
        widths=[4.0, 2.6, 3.0, 6.4], size=12)

    T.p(
        "Bảng 16 trình bày thời gian thực thi đo được của các tác vụ chính.")
    T.table(
        ["Tác vụ", "Thời gian đo được"],
        [
            ["Huấn luyện hồi quy tuyến tính trên một mã", "khoảng 2 giây"],
            ["Huấn luyện ARIMA trên một mã", "khoảng 12 giây"],
            ["Huấn luyện LSTM trên một mã", "khoảng 15 – 25 giây"],
            ["Backtest mười năm trên một mã", "khoảng 3,5 giây"],
            ["Kiểm định walk-forward 159 cửa sổ", "khoảng 2 giây"],
            ["Kiểm định walk-forward đa mã: 102 mã, 14 nhóm thị trường, "
             "3.722 cửa sổ", "khoảng 2 phút, chạy ngoài và ghi ra tệp"],
            ["Đọc một mã từ kho đối tượng, có bộ nhớ đệm", "dưới 0,1 giây"],
            ["Đọc một mã từ kho đối tượng, không có bộ nhớ đệm",
             "khoảng 0,4 – 3,3 giây với 121 phân vùng"],
        ],
        "Bảng 16. Thời gian thực thi đo được của các tác vụ chính",
        widths=[8.6, 7.4], size=12)

    T.h2("4.9.1. Xử lý tình huống tài nguyên bị giới hạn")
    T.p(
        "Trong quá trình phát triển, một sự cố đáng chú ý đã xảy ra: khi kho đối "
        "tượng đang bận, hiệu năng của hệ thống giảm rõ rệt. Nguyên nhân là các "
        "tác vụ nền vẫn tiếp tục ghi vào kho trong khi người dùng đang đọc. Đề tài "
        "giải quyết bằng cổng ưu tiên người dùng: một bộ giới hạn số yêu cầu đồng "
        "thời, trong đó tác vụ nền bị giới hạn chặt hơn và được đẩy ra sau hàng đợi "
        "của yêu cầu tương tác. Kết quả đo được trong một tình huống tương tự là một "
        "yêu cầu đọc dữ liệu giảm từ tám mươi chín giây xuống còn bốn phần mười "
        "giây.")

    T.h2("4.9.2. Giới hạn số tiến trình con theo bộ nhớ thực tế")
    T.p(
        "Số tiến trình con được tính toán từ bộ nhớ còn trống thật kèm một khoảng "
        "dự phòng, vì trên môi trường không có tệp hoán đổi, các tiến trình vượt "
        "quá giới hạn sẽ bị hệ điều hành kết thúc giữa chừng. Nhóm tiến trình bị "
        "hỏng cũng được dựng lại với một lần thử lại.")

    T.figure(os.path.join(FIG, "fig15_kien_truc_trien_khai.png"),
              "Hình 6. Kiến trúc triển khai trên môi trường vận hành",
              width_cm=16.0)


# =====================================================================
#  CHUONG 5
# =====================================================================
def build_chapter5():
    T.chapter("CHƯƠNG 5: XÂY DỰNG BỘ DỰ BÁO, KIỂM CHỨNG CHIẾN LƯỢC VÀ TRỢ LÝ AI")

    T.p(
        "Chương này đi sâu vào ba khối chức năng cốt lõi của hệ thống. Điểm đáng "
        "chú ý là trong cả ba khối, nguyên tắc thiết kế đều là trung thực với dữ "
        "liệu: mô hình được đánh giá trên tập chưa từng thấy, chiến lược được đo "
        "song song với đường cơ sở trên đúng những phiên của nó, và mọi con số "
        "trong câu trả lời của trợ lý AI đều đến từ phép tính thật trong hệ thống.")

    T.h1("5.1. Bộ dự báo")
    T.h2("5.1.1. Ba nhóm mô hình và đặc trưng đầu vào")
    T.p(
        "Ba nhóm mô hình dùng chung một tập đặc trưng đầu vào gồm bốn nhóm: đặc "
        "trưng giá, đặc trưng kỹ thuật, đặc trưng nâng cao và đặc trưng macro. "
        "Điểm khác biệt giữa ba mô hình nằm ở cách chúng dùng tập đặc trưng này: "
        "hồi quy tuyến tính và LSTM học quan hệ giữa đặc trưng và biến đích một "
        "cách tổng quát, trong khi ARIMA coi chuỗi giá là một quá trình thống kê và "
        "tự xây dựng cấu trúc phụ thuộc thời gian bên trong nó.")
    T.p(
        "Điểm mấu chốt là cả ba mô hình đều tuân theo cùng một nguyên tắc chia tập "
        "theo thời gian và cùng một tập dữ liệu nguồn, nhờ vậy bảng so sánh chỉ khác "
        "nhau ở mô hình chứ không khác nhau ở dữ liệu. Điều kiện tiên quyết này là đủ "
        "để phép so sánh có ý nghĩa.")

    T.h2("5.1.2. Chấm điểm dự báo ngoài tập huấn luyện")
    T.p(
        "Bộ chấm điểm là một thành phần độc lập với bộ huấn luyện, nhằm trả lời một "
        "câu hỏi mà bộ huấn luyện không thể trả lời: dự báo đã công bố trước đó "
        "có đúng không khi phiên đó thực sự xảy ra.")
    T.p(
        "Quy trình gồm ba bước. Bước một, sau khi dự báo phiên kế tiếp, hệ thống "
        "ghi một bản ghi dự báo vào cơ sở dữ liệu với ngày dự báo và ngày sự kiện, "
        "để sau này chấm được. Bước hai, khi dữ liệu giá thực tế của ngày đó xuất "
        "hiện trong tầng Gold, hệ thống đối chiếu và tính sai số. Bước ba, báo cáo "
        "tổng hợp được công bố trên giao diện.")
    T.p(
        "Có một chi tiết tinh vi trong bước hai: giá thực tế phải được đọc từ đúng "
        "tầng và đúng phiên, chứ không phải từ bộ nhớ đệm hay từ tệp dự báo. Nếu "
        "đọc sai, hệ thống sẽ tự chấm điểm cho mình bằng chính dữ liệu nó đã dự "
        "báo, và kết quả sẽ luôn hoàn hảo – một vòng tròn logic rất dễ xảy ra nếu "
        "không kiểm soát chặt.")
    T.p(
        "Một sai sót đã được phát hiện và sửa trong quá trình triển khai: một sổ "
        "tay kiểm chứng chứa hai trăm dòng dự báo bịa – tức các dòng được ghi vào "
        "mà không có dữ liệu thực tế đối chiếu. Sai sót này cho thấy bài học "
        "chung: mọi báo cáo kiểm chứng đều phải sinh ra từ dữ liệu thật và phải có "
        "đường dẫn truy vết tới tệp kết quả gốc.")

    T.h2("5.1.3. Kết quả đánh giá trên tập kiểm tra")
    T.p(
        "Bảng 17 trình bày kết quả đo được trên tập kiểm tra của AAPL. Ba mô hình "
        "đều được huấn luyện và đánh giá theo cùng một nguyên tắc chia tập theo thời "
        "gian, nhưng do khác biệt về cấu trúc đặc trưng đầu vào và về thời điểm chạy "
        "huấn luyện, cửa sổ kiểm tra của mỗi mô hình có độ dài khác nhau. Vì vậy "
        "số điểm kiểm tra trong bảng không giống nhau, và đây là hệ quả trực tiếp "
        "của thiết kế tách bạch, chứ không phải dấu hiệu của một phép so sánh thiếu "
        "công bằng.")
    T.table(
        ["Mô hình", "Sai số tuyệt đối TB", "Sai số bình phương TB căn bậc hai",
         "Sai số phần trăm TB", "Tỷ lệ đúng hướng", "Số điểm kiểm tra"],
        [
            ["Hồi quy tuyến tính", "3,018", "4,282", "1,088%", "52,53%", "375"],
            ["ARIMA (5,1,0)", "2,994", "4,265", "1,091%", "51,17%", "383"],
            ["LSTM", "3,277", "4,607", "1,139%", "44,69%", "320"],
        ],
        "Bảng 17. Kết quả đánh giá ba mô hình trên tập kiểm tra của AAPL",
        widths=[3.4, 3.0, 3.2, 2.6, 2.3, 1.5], size=12,
        note="Nguồn: sổ đăng ký mô hình `backend/data/models/AAPL/*/registry.json`, "
             "đo trên tập kiểm tra theo thứ tự thời gian.")
    T.p(
        "Cách đọc đúng bảng này cần thận trọng, và đây là điểm mà đề tài muốn nhấn "
        "mạnh. Sai số tuyệt đối trung bình thấp nhất thuộc về ARIMA, nhưng chênh "
        "lệch với hồi quy tuyến tính chỉ khoảng 0,024 đơn vị – quá nhỏ để coi là "
        "khác biệt có ý nghĩa trên tập kiểm tra khoảng ba trăm tám mươi điểm. Điểm "
        "đáng chú ý hơn nhiều là tỷ lệ đúng hướng của cả ba mô hình đều quanh năm "
        "mươi phần trăm, tức gần như không có kỹ năng dự đoán chiều đi thị trường "
        "vượt quá mức ngẫu nhiên trên dữ liệu bar ngày.")
    T.p(
        "Điều này không phải là khiếm khuyết của hệ thống mà là đặc điểm đã được "
        "nghiên cứu rộng rãi của bài toán dự báo giá chứng khoán ở tần suất ngày. "
        "Hệ quả thực tiễn là giá trị của một mô hình dự báo giá nằm ở sai số tuyệt "
        "đối nhỏ và ở khả năng cung cấp một ước lượng có khoảng tin sai số, chứ "
        "không nằm ở khả năng đoán đúng hướng. Chính vì vậy, hệ thống báo cáo đủ bốn "
        "chỉ số cho cả ba mô hình, để người đọc tự đánh giá thay vì phải tin vào "
        "một kết luận được chọn lọc.")

    T.figure(os.path.join(FIG, "fig09_so_sanh_3_mo_hinh.png"),
              "Hình 7. So sánh chỉ số của ba mô hình trên tập kiểm tra của AAPL",
              width_cm=16.0)

    T.h1("5.2. Khung kiểm thử chiến lược")
    T.h2("5.2.1. Nguyên tắc thực thi tại bar kế tiếp")
    T.p(
        "Tín hiệu của chiến lược được sinh từ dữ liệu đóng cửa của bar hiện tại, rồi "
        "dịch đúng một bước trước khi mô phỏng. Cơ chế này đảm bảo rằng quyết định "
        "được đưa ra lúc mười lăm giờ ngày đó chỉ khớp lệnh lúc chín giờ ba mươi "
        "sáng hôm sau – thời điểm mà giá tương lai chưa thể biết.")
    T.figure(os.path.join(FIG, "fig04_timeline_backtest.png"),
              "Hình 4. Dòng thời gian thực thi lệnh ở bar kế tiếp", width_cm=16.0)

    T.h2("5.2.2. Sai lệch cộng của số thực và dung sai tiền mặt")
    T.p(
        "Một lỗi tinh vi đã được phát hiện khi kiểm tra hạch toán: tổng chi phí mua "
        "lớn hơn số dư tiền mặt một lượng cực nhỏ, khoảng 1,8 nhân 10 mũ âm mười "
        "hai trên tài khoản mười nghìn đơn vị. Với điều kiện so sánh nghiêm ngặt, mọi "
        "lệnh hợp lệ đều bị từ chối.")
    T.p(
        "Triệu chứng nhìn thấy được đặc biệt đáng chú ý: phép kiểm thử chiến lược báo "
        "chỉ một giao dịch cho một chiến lược bắn mười một tín hiệu trên cùng lịch "
        "sử. Chiến lược trông hỏng trong khi thực tế chưa bao giờ được phép giao "
        "dịch. Nguyên nhân là do lỗi toán học, không phải lỗi chiến lược.")
    T.p(
        "Cách sửa là dùng một dung sai tương đối, nhân với số dư tiền mặt, để dung "
        "sai thay đổi theo quy mô tài khoản. Kết quả là số giao dịch tăng từ một lên "
        "hai mươi chín. Bài học rút ra là kiểm chứng bằng bất biến thay vì kiểm tra "
        "bằng mắt: bất biến ở đây là “một lệnh hợp lệ phải luôn được chấp nhận”, và "
        "kiểm tra bằng mắt sẽ không bao giờ phát hiện ra lỗi này vì các con số vẫn "
        "nhìn đúng.")

    T.h2("5.2.3. Lỗi hạch toán thiếu phí mua")
    T.p(
        "Một lỗi thứ hai là công thức lãi lỗ của giao dịch không trừ phí mua, dù phí "
        "mua đã được trừ khỏi tiền mặt ngay khi mua. Hệ quả là tổng lãi lỗ của các "
        "giao dịch không bằng vốn cuối trừ vốn đầu; trên AAPL mười năm, chênh lệch "
        "là 120,32 đơn vị, đúng bằng tổng phí mua. Nghiêm trọng hơn, một giao dịch "
        "lỗ vẫn có thể được báo là thắng, khiến tỷ lệ thắng và hệ số lợi nhuận đều "
        "sai.")
    T.p(
        "Sau khi sửa, bất biến khớp tuyệt đối: tổng lãi lỗ của các giao dịch bằng "
        "đúng vốn cuối trừ vốn đầu, với sai số tuyệt đối nhỏ hơn một nghìn phần "
        "triệu. Đây là bất biến được kiểm tra bằng kiểm thử tự động trong mỗi lần "
        "chạy, nên một lỗi tương tự không thể lọt vào kết quả mà không bị phát hiện.")

    T.h2("5.2.4. Đường cơ sở mua và giữ")
    T.p(
        "Đường cơ sở mua và giữ được dựng trong một mô-đun riêng, dùng chung cho cả "
        "bộ backtest và bộ kiểm định, nhờ đó hai bên chắc chắn tính theo cùng một "
        "cách. Bốn điều kiện bảo đảm phép so sánh là công bằng, mỗi điều kiện có một "
        "kiểm thử riêng:")
    T.bullet("Cùng tập phiên với chiến lược – kiểm tra mốc thời gian đầu và cuối trùng khớp.")
    T.bullet("Cùng mức phí và cùng độ trượt giá.")
    T.bullet("Cùng quy ước khớp lệnh ở bar kế tiếp, dịch tín hiệu đúng một bước.")
    T.bullet("Buộc đóng vị thế còn mở ở bar cuối kỳ, tính cả phí.")

    T.h1("5.3. Phương pháp kiểm định walk-forward")
    T.h2("5.3.1. Ba lỗi đã tìm và sửa")
    T.p(
        "Quá trình hiện thực hoá phương pháp kiểm định walk-forward phát hiện ba lỗi "
        "mà mỗi lỗi đều dẫn tới một kết luận sai theo hướng không thể nhận ra nếu "
        "chỉ nhìn vào con số.")
    T.h3("a) Mọi cửa sổ đều báo không có giao dịch")
    T.p(
        "Chiến lược giao cắt đường trung bình động cần năm mươi phiên để tính được "
        "đường trung bình dài hạn, trong khi một đoạn kiểm tra ba mươi ngày chỉ "
        "chứa khoảng hai mươi mốt phiên giao dịch. Trong số phiên đó, chỉ báo luôn "
        "bằng rỗng và chiến lược không bao giờ phát tín hiệu. Bức tường số không "
        "nói được điều gì về chiến lược.")
    T.p(
        "Cách sửa là ngữ cảnh khởi động: nối phần đuôi của đoạn huấn luyện vào trước "
        "đoạn kiểm tra để tính chỉ báo, rồi loại bỏ hoàn toàn phần ngữ cảnh này khỏi "
        "tín hiệu thực thi và khỏi mô phỏng. Điều này không phải là cho xem trước "
        "tương lai mà là nhìn lại quá khứ – đúng như cách chỉ báo của bar đầu tháng "
        "thực tế được tính từ các bar trước đó. Ba điều kiện được kiểm chứng bằng "
        "kiểm thử: các dòng ngữ cảnh nằm hoàn toàn trong quá khứ, chúng bị loại "
        "khỏi tín hiệu và khỏi mô phỏng, và đoạn kiểm tra bắt đầu phẳng với vốn của "
        "kỳ kiểm tra. Số giao dịch đo được tăng từ không lên bốn mươi mốt.")

    T.h3("b) Cửa sổ huấn luyện lớn dần vô hạn")
    T.p(
        "Ban đầu, cửa sổ huấn luyện của cửa sổ đầu tiên dài một trăm tám mươi ngày, "
        "nhưng của cửa sổ thứ một trăm bảy mươi lăm lại dài mười năm, vì nó luôn bắt "
        "đầu từ ngày đầu tiên của lịch sử. Hệ quả là tỷ lệ quá khớp chia lợi nhuận "
        "mười năm cho lợi nhuận một tháng, cho ra con số bảy trăm chín mươi – hoàn "
        "toàn vô nghĩa.")
    T.p(
        "Cách sửa gồm hai bước: cửa sổ huấn luyện được đặt cố định độ dài và trượt "
        "cùng cửa sổ kiểm tra; và cả hai vế của tỷ lệ quá khớp được chuẩn hoá theo "
        "năm trước khi lấy tỷ số. Sau khi sửa, tỷ lệ quá khớp giảm từ bảy trăm "
        "chín mươi xuống bốn phẩm không – tức bốn – một con số có thể đọc được và "
        "giải thích.")

    T.h3("c) Các cửa sổ gần nhất bị đánh dấu không đánh giá được")
    T.p(
        "Những cửa sổ mà đoạn kiểm tra quá ngắn bị đánh dấu là không đánh giá được. "
        "Trên AAPL có mười bảy trên một trăm bảy mươi sáu cửa sổ như vậy – và chúng "
        "là các cửa sổ gần nhất, tức đáng quan tâm nhất.")
    T.p(
        "Cách sửa là bỏ qua những cửa sổ không đánh giá được, và phải dùng cơ chế "
        "bỏ qua một cửa sổ chứ không phải dừng toàn bộ vòng lặp. Lý do rất cụ thể: "
        "một đoạn kiểm tra ba mươi ngày chứa khoảng hai mươi mốt phiên, và quanh kỳ "
        "nghỉ lễ có thể xuống mười chín, dưới ngưỡng hai mươi. Nếu dừng vòng lặp tại "
        "đó, mọi cửa sổ phía sau cũng bị bỏ, chỉ còn lại mười một cửa sổ cũ nhất. "
        "Đây là loại lỗi sửa một chỗ làm hỏng một chỗ khác, và vì vậy đề tài bổ "
        "sung một bài kiểm thử hồi quy riêng. Kết quả là không còn cửa sổ nào không "
        "đánh giá được, và một trăm chín mươi chín trên một trăm chín mươi chín cửa "
        "sổ đều cho kết quả.")

    T.h2("5.3.2. Kết quả trên một mã và sự cần thiết của tầng đo đa mã")
    T.p(
        "Bảng 18 trình bày kết quả kiểm định trên AAPL theo ba cấu hình cửa sổ.")
    T.table(
        ["Cấu hình huấn luyện / kiểm tra", "Số cửa sổ", "Lợi nhuận kiểm tra TB",
         "Tính nhất quán", "Tỷ lệ quá khớp", "Số giao dịch", "Thời gian"],
        [
            ["180 ngày / 30 ngày", "159", "0,0021", "0,132", "4,00", "41", "khoảng 2 giây"],
            ["180 ngày / 60 ngày", "174", "0,0079", "0,259", "2,03", "87", "khoảng 1,1 giây"],
            ["365 ngày / 90 ngày", "165", "0,0180", "0,345", "1,73", "120", "khoảng 1,2 giây"],
        ],
        "Bảng 18. Kết quả kiểm định walk-forward trên AAPL theo ba cấu hình cửa sổ",
        widths=[3.3, 2.6, 2.6, 2.4, 2.2, 1.45, 1.45], size=12,
        note="Nguồn: kết quả chạy thật trên dữ liệu AAPL trong kho đối tượng.")
    T.p(
        "Kết quả này cho thấy hai điều. Thứ nhất, tỷ lệ quá khớp bốn nghĩa là chiến "
        "lược kiếm được bốn lần nhiều hơn trên kỳ huấn luyện so với kỳ kiểm tra – "
        "nói cách khác, chiến lược không tổng quát hoá tốt ở cấu hình này. Thứ hai, "
        "khi đoạn kiểm tra dài lên, tỷ lệ quá khớp giảm xuống 1,73. Hiện tượng này "
        "có hai lời giải thích hợp lý: đoạn kiểm tra dài hơn làm trung bình bớt nhiễu, "
        "và khi đánh giá trên cửa sổ ba tháng, phần lớn khả năng sinh lời đến từ xu "
        "hướng dài hạn của AAPL mà chiến lược bắt được một phần. Điều thứ hai không "
        "phải bằng chứng chiến lược tốt.")
    T.p(
        "Tính nhất quán chỉ ở mức mười ba đến ba mươi lăm phần trăm nghĩa là phần "
        "lớn các cửa sổ kiểm tra không sinh lời. Với một chiến lược giao dịch ngắn "
        "hạn trên một cổ phiếu có xu hướng mạnh, đây là con số bình thường – và "
        "chính là lý do ngành nghiên cứu sử dụng phương pháp này.")
    T.p(
        "Nhưng chính vì kết quả trên một mã có tính minh hoạ cao – phần lớn lợi nhuận "
        "đo được có thể đến từ việc cổ phiếu đó tăng chứ không phải từ việc chiến "
        "lược đúng – đề tài xây dựng tầng đo đa mã ở chương 6.")

    T.figure(os.path.join(FIG, "fig05_walk_forward.png"),
              "Hình 5. Phương pháp kiểm định walk-forward với cửa sổ trượt",
              width_cm=16.0)

    T.h1("5.4. Trợ lý AI")
    T.h2("5.4.1. Vì sao dùng cơ chế gọi công cụ thay vì huấn luyện lại mô hình")
    T.p(
        "Có ba lý do khiến kiến trúc dựa trên cơ chế gọi công cụ phù hợp với bài "
        "toán này. Thứ nhất, trợ lý cần dữ liệu thời gian hiện tại, trong khi mô hình "
        "ngôn ngữ không thể biết giá cổ phiếu AAPL ngày hôm nay. Thứ hai, cơ chế gọi "
        "công cụ mang lại khả năng truy vết: mỗi câu trả lời gắn với những lời gọi "
        "hàm cụ thể, có thể kiểm tra lại. Thứ ba, cơ chế này bảo đảm tính xác thực: "
        "mọi con số do phía máy chủ tính từ kho dữ liệu, còn mô hình ngôn ngữ chỉ "
        "đóng vai trò diễn giải.")
    T.p(
        "Sự phân biệt này là điểm khác biệt giữa một trình diễn trợ lý và một hệ "
        "thống nghiên cứu: trong trường hợp thứ hai, con số trong câu trả lời luôn "
        "kèm theo một lời gọi công cụ có thể truy vết.")

    T.h2("5.4.2. Quy trình xử lý một câu hỏi")
    T.p(
        "Quy trình gồm năm bước. Bước một, trợ lý nhận câu hỏi của người dùng cùng "
        "mã cổ phiếu đang chọn trên giao diện. Bước hai, mô hình ngôn ngữ nhận lịch "
        "sử hội thoại cùng danh mục công cụ. Bước ba, mô hình quyết định hoặc gọi "
        "một công cụ; công cụ đó chạy trong phía máy chủ, đọc kho dữ liệu thật và "
        "tính toán thật. Bước bốn, kết quả được cắt tỉa nếu cần rồi đưa lại vào lịch "
        "sử, và vòng lặp tiếp tục nếu mô hình cần thêm thông tin. Bước năm, mô hình "
        "viết câu trả lời cuối cùng dựa trên số liệu đã nhận.")
    T.figure(os.path.join(FIG, "fig16_chi_tiet_goi_cong_cu.png"),
              "Hình 10. Cơ chế gọi công cụ của trợ lý AI và vòng lặp truy vết kết quả",
              width_cm=16.0)

    T.h2("5.4.3. Đường dự phòng và nhật ký công cụ")
    T.p(
        "Khi không có khoá của nhà cung cấp mô hình ngôn ngữ, trợ lý chuyển sang bộ "
        "định tuyến dựa trên từ khoá. Bộ định tuyến xử lý trực tiếp câu hỏi và trả về "
        "kết quả có cấu trúc, đảm bảo hệ thống vẫn hoạt động để trình diễn trước "
        "giám khảo – một yêu cầu thực tế quan trọng với một đồ án.")
    T.p(
        "Nhật ký công cụ ghi lại tên công cụ, tham số, thời gian thực hiện và kết quả "
        "trả về. Nhờ vậy, một câu trả lời bất kỳ đều có thể được kiểm tra lại bằng "
        "cách đọc lại nhật ký và tự chạy lại phép tính tương ứng.")
