# -*- coding: utf-8 -*-
"""Phan 3: PHAN MO DAU + CHUONG 1 + CHUONG 2."""

# Thêm phần mở đầu và chương giới thiệu vào bản khóa luận.
import os
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, BOMON,
                    KHOA, TRUONG, DE_TAI, THOI_GIAN, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, qn, OxmlElement)

# =====================================================================
#  PHAN MO DAU
# =====================================================================
# Trong thân hàm có lời gọi T.p trong khối xử lý.
def build_introduction():
    T.part_title("PHẦN MỞ ĐẦU")

    T.h1("1. Tính cấp thiết của đề tài")
    T.p(
        "Khi làm bài tập học máy trên giá cổ phiếu, em thấy dữ liệu công khai "
        "dùng được nhưng khó tin. Cùng một mã, các nhà cung cấp ghi khác múi giờ, "
        "khác đơn vị, đôi khi trùng phiên. Sau ngày chia tách, chuỗi giá nhảy "
        "mạnh; SMA và RSI tính trên chuỗi đó sai. Có số trên báo cáo thì không "
        "biết lấy từ tệp nào.")
    T.p(
        "Em chọn kiến trúc Lakehouse, cụ thể là Medallion ba tầng Bronze – Silver "
        "– Gold, lưu Parquet. Tầng thô ghi nguyên bản; tầng sạch có nhật ký loại "
        "bản ghi; tầng phân tích mới tính chỉ báo và cột giá phiên sau. Mục tiêu "
        "của khóa luận là đo mô hình và chiến lược trên dữ liệu thật, đúng thứ "
        "tự thời gian. Dự báo đúng chiều giá ngày, theo tài liệu, vốn rất khó "
        "[7], [45].")
    T.p(
        "Nhiều bài backtest chọn tham số sau khi đã xem hết lịch sử rồi đánh giá "
        "lại trên chính lịch sử đó. Em làm ngược: tách tập theo thời gian, khớp "
        "lệnh ở phiên kế tiếp, so với mua và giữ trên cùng những phiên, và ghi "
        "cả kết quả kém. Trợ lý hội thoại chỉ được trả lời khi gọi hàm lấy số "
        "từ kho [4], [12].")

    T.h1("2. Mục đích của đề tài")
    T.p(
        "Đề tài xây dựng một hệ thống kho dữ liệu chứng khoán, dự báo giá và "
        "kiểm tra chiến lược trên dữ liệu thật, có thể lần lại nguồn từng con số.")
    T.p("Công việc cụ thể gồm:")
    T.bullet(
        "Kho ba tầng Medallion trên object storage tương thích S3, Parquet "
        "chia theo mã, năm, tháng; tầng Bronze không sửa đè.")
    T.bullet(
        "Lọc giá bất hợp lý, sửa gãy thang do chia tách, chuẩn múi giờ theo "
        "sàn, loại trùng; bản ghi loại được ghi lại, không xóa im lặng.")
    T.bullet(
        "Ba mô hình: hồi quy tuyến tính, ARIMA, LSTM. Đánh giá trên tập hold-out "
        "theo thời gian với MAE, RMSE, MAPE và tỷ lệ đúng hướng.")
    T.bullet(
        "Backtest khớp lệnh phiên sau, có phí và trượt giá; hai chiến lược "
        "mẫu (giao cắt SMA, RSI); đường mua và giữ làm mốc so sánh.")
    T.bullet(
        "Walk-forward trên nhiều mã, lấy mẫu theo nhóm thị trường.")
    T.bullet(
        "Trợ lý AI gọi công cụ trên kho; giao diện web để xem số liệu và biểu đồ.")

    T.h1("3. Đối tượng và phạm vi nghiên cứu")
    T.h2("3.1. Đối tượng nghiên cứu")
    T.p(
        "Đối tượng là chuỗi giá ngày OHLCV (mở, cao, thấp, đóng, khối lượng) "
        "của các mã niêm yết thuộc 14 nhóm thị trường, kèm chỉ báo kỹ thuật tính "
        "từ chuỗi đó. Đề tài thuộc dạng ứng dụng: viết phần mềm chạy được, đo "
        "trên dữ liệu thật.")

    T.h2("3.2. Phạm vi nghiên cứu")
    T.p("Phạm vi được giới hạn như sau.")
    T.bullet(
        "Dữ liệu: bar ngày từ nguồn công khai (một số nguồn có hạn mức miễn phí), "
        "báo cáo cơ bản một số mã Việt Nam, chỉ báo tính từ giá. Tám nguồn, có "
        "chuyển nguồn khi một bên lỗi.")
    T.bullet(
        "Mô hình: hồi quy tuyến tính, ARIMA, LSTM trên tập hold-out theo thời "
        "gian. Không dùng mạng lớn hay mô hình ngôn ngữ để đoán giá.")
    T.bullet(
        "Chiến lược: hai quy tắc mẫu, chỉ mua, một vị thế. Không bán khống, "
        "không đòn bẩy.")
    T.bullet(
        "Phần mềm phục vụ nghiên cứu một người dùng. Không kết nối sàn thật, "
        "không cam kết lợi nhuận.")

    T.h1("4. Phân tích các công trình có liên quan")
    T.p(
        "Tài liệu liên quan em chia theo việc làm: dự báo giá, kiểm tra chiến "
        "lược, và kho dữ liệu kèm trợ lý hỏi đáp.")
    T.h2("4.1. Hướng tiếp cận dự báo giá chứng khoán")
    T.p(
        "ARIMA và biến thể vẫn dùng nhiều vì dễ giải thích, không đòi hỏi dữ liệu "
        "quá lớn [3], [14], [37]. LSTM và transformer được thử với kỳ vọng bắt quan hệ "
        "phi tuyến [6], [20], [28], [42], [47]. Có công trình gắn thêm tin tức, giả định "
        "sắc thái văn bản chứa tín hiệu [22]. Khi đánh giá lại trên giá ngày, tỷ lệ "
        "đúng hướng thường quanh 50% [7], [11], [35], [45]. Em lấy hai điểm thực hành: "
        "chia tập theo thời gian, không chia ngẫu nhiên [2], [21]; báo cáo sai số kèm "
        "phân phối, không chỉ một con số đẹp [8], [32].")
    T.h2("4.2. Hướng tiếp cận kiểm thử chiến lược giao dịch")
    T.p(
        "Backtrader và Zipline mô phỏng lệnh khá đủ, nhưng kết quả đúng hay sai "
        "phụ thuộc cách lập phép thử. Tài liệu khuyến nghị walk-forward: huấn luyện "
        "rồi đo trên đoạn chưa thấy, trượt dần theo thời gian [21]. Mua và giữ phải "
        "tính trên cùng phiên, cùng phí; lệnh khớp ở bar sau [21], [36]. Em để đường "
        "cơ sở chung một mô-đun với backtest để tránh so hai phép đo khác nhau.")
    T.h2("4.3. Hướng tiếp cận kiến trúc kho dữ liệu và trợ lý AI")
    T.p(
        "Medallion tách dữ liệu thô và dữ liệu dùng để phân tích [43]. Parquet "
        "và Iceberg ghi theo cột, phân vùng, đọc trên object storage [25], [27], [40]. "
        "Chất lượng dữ liệu ảnh hưởng mô hình không kém chọn thuật toán [18]. Trợ "
        "lý hỏi đáp gần đây hay gọi hàm thay vì chỉ tìm đoạn văn [4], [11], [23].")
    T.p(
        "Phần lớn bài em đọc dùng một bộ dữ liệu tải sẵn, ít ghi nguồn từng dòng, "
        "backtest ít khi kèm mua và giữ cùng điều kiện. Khóa luận gắn kho, mô hình "
        "và phép đo vào một hệ thống; số trên màn hình phải lấy từ kho đã nạp.")

    T.h1("5. Phương pháp nghiên cứu")
    T.p(
        "Em kết hợp các cách làm sau.")
    T.bullet(
        "Phương pháp nghiên cứu tài liệu và kế thừa công nghệ: đọc tài liệu kỹ "
        "thuật chính thức, các bài báo khoa học và mã nguồn mở của các thư viện "
        "được kế thừa, bao gồm framework FastAPI, thư viện Parquet, thư viện "
        "thống kê statsmodels và nền tảng học sâu PyTorch [13], [15], [24], [33], [46].")
    T.bullet(
        "Phương pháp khảo sát thực nghiệm và so sánh đối chiếu: khảo sát các nền "
        "tảng phân tích chứng khoán và các thư viện kiểm thử chiến lược hiện có, "
        "từ đó rút ra những điểm cần cải thiện về tính trung thực của phép đo và "
        "khả năng truy vết dữ liệu [12], [17], [36].")
    T.bullet(
        "Phương pháp thiết kế và lập trình: kết nối các công nghệ thành một kiến "
        "trúc phân tách với ranh giới trách nhiệm rõ ràng giữa tầng giao diện, tầng "
        "nghiệp vụ, tầng kho dữ liệu và tầng lưu trữ; mỗi quyết định thiết kế đều "
        "được kiểm chứng bằng bài kiểm thử tự động tương ứng. Cách tiếp cận này "
        "dựa trên nhận thức rằng phần lớn chi phí của một hệ thống học máy không "
        "nằm ở thuật toán mà nằm ở hạ tầng dữ liệu và giám sát vận hành [38].")
    T.bullet(
        "Phương pháp thực nghiệm trên dữ liệu thật: mọi kết luận trong đồ án đều "
        "dựa trên phép đo chạy thật trên dữ liệu lấy từ các nhà cung cấp bên "
        "ngoài, lưu lại đầy đủ để kiểm tra lại; các phép đo nặng được thực hiện "
        "bằng tác vụ chạy ngoài và lưu kết quả ra tệp để tránh thời gian chờ quá "
        "hạn khi truy cập qua giao diện.")
    T.bullet(
        "Phương pháp đối chiếu và kiểm chứng kết luận: mọi kết luận được đối chiếu "
        "với đường cơ sở và với nghiên cứu đã công bố trước đó, đồng thời phản "
        "biện chính các kết luận của mình bằng bộ câu hỏi phản biện ở Phụ lục C. "
        "Cách làm này kế thừa tinh thần của các nghiên cứu khoa học về quy trình "
        "kiểm chứng lý thuyết [19] và nguyên tắc kiểm định bằng thống kê xếp hạng "
        "khi giả định phân phối chuẩn không còn phù hợp [10].")

    T.h1("6. Kết quả dự kiến đạt được")
    T.p(
        "Sản phẩm gồm kho có nguồn, ba mô hình, hai chiến lược, walk-forward, "
        "giao diện và trợ lý gọi công cụ. Số liệu cần trả lời: mô hình nào sai số "
        "nhỏ hơn trên hold-out, tỷ lệ đúng hướng bao nhiêu, chiến lược có hơn mua "
        "và giữ hay không. Nếu câu trả lời là không, báo cáo vẫn ghi đúng số đo được.")


# =====================================================================
#  CHUONG 1
# =====================================================================
# Trong thân hàm có lời gọi T.figure trong khối xử lý.
def build_chapter1():
    T.part_title("PHẦN NỘI DUNG")
    T.chapter("CHƯƠNG 1: KHẢO SÁT THỰC TRẠNG VÀ XÁC ĐỊNH YÊU CẦU", page_break=False)

    T.h1("1.1. Khảo sát thực trạng")
    T.p(
        "Khi nghiên cứu giá cổ phiếu, em phải có chỗ lưu lịch sử, chỗ chạy mô "
        "hình, và chỗ xem kết quả. Nếu mỗi chỗ tự tính một kiểu, số liệu sẽ lệch.")
    T.p(
        "Các công cụ phổ biến cho tải dữ liệu về máy nhưng ít ghi đã xử lý những "
        "gì. So sánh mô hình đôi khi dùng tập khác nhau. Backtest hay in một con "
        "số lợi nhuận, thiếu mua và giữ, thiếu đo ngoài mẫu.")
    T.p(
        "Nhiều nguồn thì lệch đơn vị, múi giờ, ngày nghỉ. Chia tách cổ phiếu làm "
        "giá nhảy trong một phiên; nếu không sửa, SMA, RSI, ATR đều sai. Hệ thống "
        "trong đồ án chuẩn hóa một lần, so mô hình trên cùng tập, có đường cơ sở, "
        "và đo chiến lược bằng walk-forward.")

    T.h1("1.2. Hệ thống tương tự và ưu nhược điểm")
    T.p(
        "Em đối chiếu với LEAN, Zipline/Backtrader, Delta Lake/Iceberg, nguồn "
        "giá mở và một số trợ lý hội thoại. Chi tiết ở Bảng 1.1.")

    T.table(
        ["Hệ thống / Thư viện", "Nhóm nhu cầu", "Ưu điểm", "Hạn chế"],
        [
            ["QuantConnect LEAN", "Nền tảng phân tích và kiểm thử chiến lược",
             "Kiến trúc sự kiện đầy đủ; hỗ trợ nhiều tài sản; có cộng đồng lớn",
             "Yêu cầu tài khoản và hạn mức dữ liệu; khó tự kiểm soát tầng dữ liệu "
             "và truy vết nguồn gốc"],
            ["Zipline / Backtrader", "Thư viện backtest chiến lược",
             "Mô hình sự kiện kinh điển; tài liệu phong phú; dễ tích hợp thư viện "
             "phân tích",
             "Mặc định tải dữ liệu một lần; không kèm cổng chất lượng dữ liệu; "
             "dễ mắc lỗi nhìn thấy tương lai nếu cấu hình thiếu cẩn trọng"],
            ["Delta Lake / Apache Iceberg", "Quản lý bảng trên kho đối tượng",
             "Hỗ trợ cập nhật, xoá và truy vấn theo thời gian; quản lý lịch sử phiên bản",
             "Yêu cầu dịch vụ catalog riêng; thêm thành phần phải vận hành; "
             "không giải quyết vấn đề chất lượng dữ liệu đầu vào"],
            ["Dữ liệu mở của các nhà cung cấp", "Nguồn dữ liệu thô",
             "Miễn phí hoặc rẻ; có dữ liệu thật của hàng nghìn mã; được cập nhật "
             "hằng ngày",
             "Lịch sử hạn chế; định dạng khác nhau; thiếu metadata mô tả nguồn; "
             "có lỗi đơn vị và trùng lặp; cần cơ chế chuyển đổi dự phòng"],
            ["Ứng dụng trợ lý AI doanh nghiệp", "Hỏi đáp bằng ngôn ngữ tự nhiên",
             "Trải nghiệm hội thoại thuận tiện; không cần biết cấu trúc dữ liệu",
             "Thường trả lời bằng kiến thức đã học, không truy xuất dữ liệu sống; "
             "khó kiểm chứng nguồn số liệu; dễ sinh con số bịa"],
        ],
        "Bảng 1.1. So sánh hệ thống tương tự và ưu nhược điểm",
        widths=[3.7, 3.5, 4.3, 4.5], size=12,
        note="Bảng tổng hợp từ khảo sát tài liệu chính thức của các hệ thống nêu trên.")

    T.h1("1.3. Xác định yêu cầu của hệ thống")
    T.h2("1.3.1. Yêu cầu chức năng")
    T.bullet(
        "Nạp dữ liệu giá lịch sử từ nhiều nhà cung cấp với cơ chế chuyển đổi dự "
        "phòng tự động và mạch bảo vệ khi một nhà cung cấp lỗi.")
    T.bullet(
        "Kiểm soát chất lượng dữ liệu ở ba tầng: lọc giá không thể có, phát hiện "
        "và sửa lỗi gãy thang giá, chuẩn hoá phiên giao dịch theo múi giờ từng "
        "sàn, loại bỏ bản ghi trùng lặp.")
    T.bullet(
        "Tính toán bộ chỉ báo kỹ thuật và đặc trưng phái sinh phục vụ mô hình, "
        "đồng thời xây dựng cột đáp án mà không làm lộ thông tin tương lai.")
    T.bullet(
        "Huấn luyện, so sánh và đánh giá ba mô hình dự báo trên cùng một tập "
        "hold-out, kèm bốn chỉ số đánh giá và biểu đồ trực quan.")
    T.bullet(
        "Mô phỏng kiểm thử chiến lược giao dịch với phí và trượt giá, hiển thị "
        "đường giá trị danh mục, mức sụt giảm lớn nhất và so sánh với đường cơ sở "
        "mua và giữ trên cùng chuỗi giá.")
    T.bullet(
        "Kiểm định chiến lược ngoài mẫu bằng phương pháp walk-forward trên quy mô "
        "đa mã, lấy mẫu phân tầng theo nhóm thị trường.")
    T.bullet(
        "Trợ lý AI trả lời câu hỏi bằng tiếng Việt, trong đó mọi số liệu đều được "
        "truy xuất từ kho dữ liệu thật qua cơ chế gọi công cụ.")
    T.bullet(
        "Giao diện web bảy trang hiển thị dữ liệu thị trường, phân tích kỹ thuật, "
        "so sánh mô hình, đánh giá chiến lược, trợ lý AI và trạng thái hệ thống.")

    T.h2("1.3.2. Yêu cầu phi chức năng")
    T.bullet(
        "Tính truy vết: mọi số liệu trên giao diện phải truy được về tệp dữ liệu "
        "hoặc bản ghi cơ sở dữ liệu cụ thể, kèm thông tin nguồn và thời điểm thu "
        "thập.")
    T.bullet(
        "Tính tái lập: chạy lại pipeline trên cùng dữ liệu đầu vào phải cho ra "
        "cùng kết quả đầu ra.")
    T.bullet(
        "Tính trung thực: không dùng thông tin tương lai ở bất kỳ bước nào; khi "
        "hạ tầng không chạy, hệ thống báo lỗi có nguyên nhân thay vì trả về giá "
        "trị thay thế.")
    T.bullet(
        "Tính ổn định: các tác vụ nặng phải được tách khỏi luồng xử lý yêu cầu "
        "của người dùng để giao diện không bị nghẽn.")
    T.bullet(
        "Tính kiểm thử được: mỗi quyết định thiết kế trọng yếu phải kèm theo "
        "bài kiểm thử tự động bảo vệ bất biến tương ứng.")
    T.bullet(
        "Tính khả dụng: hệ thống phải khởi động và vận hành ổn định trên môi "
        "trường phát triển cục bộ, có tài liệu vận hành và kịch bản khởi động "
        "một lệnh.")

    T.h2("1.3.3. Yêu cầu về công nghệ")
    T.p(
        "Các yêu cầu trên dẫn tới lựa chọn công nghệ cụ thể, trình bày tại Bảng 1.2. "
        "Tiêu chí lựa chọn là: có cộng đồng và tài liệu đầy đủ, có thể vận hành "
        "trên hạ tầng phổ biến, không đòi hỏi giấy phép thương mại, và phù hợp với "
        "quy mô dữ liệu của một đồ án nghiên cứu.")

    T.table(
        ["Tầng", "Công nghệ", "Vai trò trong hệ thống"],
        [
            ["Giao diện", "React 18, Vite 5, TypeScript, TailwindCSS, TanStack "
             "Query, Recharts", "Bảy trang web; quản lý trạng thái dữ liệu từ máy "
             "chủ; vẽ biểu đồ tương tác; hỗ trợ đa ngôn ngữ Việt – Anh"],
            ["Ứng dụng", "Python 3.11, FastAPI, Pydantic v2, Uvicorn",
             "71 đường dẫn API thuộc 12 nhóm; lớp nghiệp vụ; xử lý bất đồng bộ"],
            ["Cơ sở dữ liệu metadata", "MySQL 8, SQLAlchemy 2, Alembic",
             "Lưu người dùng, lịch sử chạy pipeline, lịch sử huấn luyện mô hình, "
             "kết quả kiểm định, lịch sử hội thoại; có cơ chế di trú phiên bản"],
            ["Kho dữ liệu", "Apache Parquet, MinIO (tương thích S3), FastAPI",
             "Lưu dữ liệu lịch sử dạng cột, phân vùng theo mã/năm/tháng; có "
             "phương án dự phòng lưu trên tệp cục bộ"],
            ["Học máy", "scikit-learn, statsmodels, PyTorch",
             "Hồi quy tuyến tính; ARIMA; mạng LSTM hai tầng có dừng sớm; "
             "bốn chỉ số đánh giá"],
            ["Trợ lý AI", "Gemini Free API (gemini-2.0-flash-exp)",
             "Cơ chế gọi công cụ với 17 công cụ; có đường dự phòng cục bộ khi hết "
             "khoá API"],
            ["Hạ tầng", "Docker Compose, PowerShell, cron",
             "Launcher chạy MySQL và MinIO trong WSL, FastAPI và Vite trên Windows; "
             "cron là phương án tùy chọn"],
        ],
        "Bảng 1.2. Danh mục công nghệ sử dụng trong hệ thống", widths=[2.8, 4.6, 8.6],
        size=12)

    T.h1("1.4. Phân tích yêu cầu")
    T.p(
        "Hệ thống tách ba khối: kho dữ liệu, bộ phân tích, và giao diện kèm trợ lý. "
        "Giao tiếp qua REST. RSI chỉ tính một lần ở tầng dữ liệu; trang web đọc "
        "kết quả, không tính lại, để biểu đồ khớp bảng.")

    T.figure(os.path.join(FIG, "fig01_kien_truc_tong_the.png"),
              "Hình 1.1. Kiến trúc tổng thể hệ thống Anchor",
              width_cm=16.0)
