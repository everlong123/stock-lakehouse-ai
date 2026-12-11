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
def build_introduction():
    T.part_title("PHẦN MỞ ĐẦU")

    T.h1("1. Tính cấp thiết của đề tài")
    T.p(
        "Sự bùng nổ của dữ liệu tài chính trong thập kỷ vừa qua đã tạo ra một mâu "
        "thuẫn mà các tổ chức nghiên cứu và các công ty môi giới phải đối mặt: "
        "lượng dữ liệu tăng nhanh hơn tốc độ phân tích. Chỉ riêng tại thị trường "
        "chứng khoán Việt Nam, mỗi phiên giao dịch của Sàn giao dịch chứng khoán "
        "Hà Nội và Thành phố Hồ Chí Minh tạo ra hàng nghìn mã niêm yết, mỗi mã lại "
        "có chuỗi dữ liệu giá mở cửa, giá cao nhất, giá thấp nhất, giá đóng cửa và "
        "khối lượng giao dịch. Dữ liệu thô này hoàn toàn có giá trị, nhưng chỉ khi "
        "nó được hệ thống hoá, kiểm chứng và khai thác bằng các thuật toán phù "
        "hợp mới trở thành thông tin ra quyết định.")
    T.p(
        "Tuy nhiên, phần lớn các dữ liệu tài chính được cung cấp công khai trên "
        "thị trường đều tồn tại ba vấn đề mang tính hệ thống. Thứ nhất, dữ liệu bị "
        "phân mảnh: một mã cổ phiếu có thể được cung cấp bởi nhiều nhà cung cấp "
        "với quy ước định dạng, múi giờ và cơ chế điều chỉnh khác nhau, nên việc "
        "tổng hợp thủ công dễ dẫn tới sai lệch âm thầm. Thứ hai, dữ liệu bị bẩn: "
        "tồn tại các dòng có giá bằng không hoặc âm do đổi đơn vị tiền tệ, các "
        "phiên bị ghi trùng do chạy lại tác vụ, các mốc thời gian lệch khỏi giờ "
        "mở cửa của sàn giao dịch, và đặc biệt là các mốc giá bị nhân lên do "
        "cổ phiếu bị chia tách – một hiện tượng mà nếu không phát hiện sẽ làm "
        "sai lệch toàn bộ chỉ báo kỹ thuật tính từ đó. Thứ ba, dữ liệu thiếu "
        "truy vết: khi một con số trên báo cáo bị nghi ngờ, người phân tích "
        "thường không trả lời được câu hỏi con số đó đến từ nguồn nào, được tải "
        "về lúc nào và đã đi qua những bước xử lý nào.")
    T.p(
        "Đó là bối cảnh cho sự ra đời của khái niệm Data Lakehouse – kiến trúc kho "
        "dữ liệu kết hợp ưu điểm của kho dữ liệu dạng tệp (data lake) với khả năng "
        "tổ chức dữ liệu có cấu trúc của kho dữ liệu phân tích (data warehouse). "
        "Nếu bài toán dữ liệu đã được giải quyết ở mức hạ tầng, thì câu hỏi tiếp "
        "theo mà một đồ án khoa học máy thực sự cần trả lời là: làm thế nào để "
        "kiểm chứng một mô hình dự báo hay một chiến lược giao dịch trên dữ liệu "
        "thật mà không rơi vào bẫy tự đánh giá quá mức. Nhiều công trình học thuật "
        "và cả nhiều báo cáo nội bộ trong ngành tài chính đã mắc phải lỗi này: "
        "chiến lược được chọn sau khi đã xem toàn bộ lịch sử, rồi được đánh giá "
        "trên chính lịch sử đó, và kết quả là những con số lợi nhuận rất đẹp nhưng "
        "không có giá trị dự báo.")
    T.p(
        "Bài toán cốt lõi của đề tài này vì vậy không phải là “dự báo giá chính "
        "xác”, một mục tiêu mà các nghiên cứu học thuật thường biết là không khả "
        "thi trên tần suất ngày, mà là xây dựng một nền tảng nghiên cứu đo lường "
        "đúng: dữ liệu phải là dữ liệu thật và truy vết được; mô hình phải được "
        "đánh giá trên dữ liệu nó chưa từng thấy; và hệ thống phải dám báo cáo "
        "cả những kết quả bất lợi cho chính nó. Xây dựng được nền tảng như vậy "
        "không có nghĩa là phủ nhận khả năng dự báo của học sâu, mà ngược lại là "
        "điều kiện tiên quyết để phần học sâu trong đồ án được đánh giá một cách "
        "công bằng.")
    T.p(
        "Xét từ góc độ hiệu quả thị trường, giả định mà phần lớn mô hình dự báo "
        "chứng khoán ngầm đặt ra – rằng thông tin lịch sử có thể được khai thác để "
        "sinh ra lợi nhuận vượt trội – đã bị các công trình phê bình nổi tiếng "
        "bác bỏ: trong mô hình thị trường hiệu quả, giá hiện tại đã phản ánh toàn bộ "
        "thông tin sẵn có [7]; tín hiệu đơn giản dựa trên giá và khối lượng có thể "
        "được giải thích bằng hành vi của các nhà đầu tư nhỏ chứ không phải bởi "
        "năng lực dự báo [45]; và ngay cả trong mô hình có thông tin nội bộ, phần lớn "
        "lợi nhuận của nhà đầu tư chuyên nghiệp đến từ quy mô và chi phí giao dịch "
        "hơn là từ năng lực chọn cổ phiếu [12].")
    T.p(
        "Bên cạnh đó, một xu hướng mới đang dần thay đổi cách con người tiếp cận "
        "với dữ liệu tài chính là sự xuất hiện của các trợ lý hội thoại dựa trên "
        "mô hình ngôn ngữ lớn. Điểm mấu chốt là mô hình ngôn ngữ không thể tự biết "
        "giá cổ phiếu AAPL ngày hôm nay, và cũng không thể tự tính tỷ lệ đúng "
        "hướng của một mô hình dự báo. Giải pháp là trao cho nó quyền gọi các "
        "hàm tính toán thật trong hệ thống nghiệp vụ – tức là kiến trúc dựa trên "
        "cơ chế gọi công cụ (tool calling) [4], [12]. Với kiến trúc đó, mọi con số "
        "trong câu trả lời đều có nguồn gốc truy vết được từ kho dữ liệu, thay vì "
        "là con số do mô hình tự suy diễn. Đây là hướng tiếp cận mà đề tài lựa chọn "
        "để hợp thức hoá phần trợ lý AI trong một hệ thống nghiên cứu tài chính.")

    T.h1("2. Mục đích của đề tài")
    T.p(
        "Mục tiêu tổng quát của đề tài là xây dựng một nền tảng kho dữ liệu phân "
        "tích và dự báo chứng khoán hoàn chỉnh, vận hành được trên dữ liệu thật, "
        "có khả năng truy vết nguồn gốc, kiểm chứng được kết quả dự báo và đo lường "
        "được hiệu quả của các chiến lược giao dịch.")
    T.p("Các mục tiêu cụ thể được đề ra như sau:")
    T.bullet(
        "Xây dựng kiến trúc kho dữ liệu ba tầng theo mô hình Medallion "
        "(Bronze – Silver – Gold) trên nền tảng lưu trữ đối tượng tương thích "
        "S3, với định dạng Parquet phân vùng theo mã cổ phiếu, năm và tháng; "
        "đảm bảo nguyên tắc bất biến ở tầng ghi thô và khả năng truy vết ngược "
        "từ một dòng dữ liệu phân tích về đúng bản ghi gốc đã tạo ra nó.")
    T.bullet(
        "Xây dựng cơ chế quản lý chất lượng dữ liệu gồm bộ lọc hợp lý giá, phát "
        "hiện và sửa lỗi gãy thang giá, chuẩn hoá múi giờ theo phiên giao dịch "
        "từng sàn, loại bỏ bản ghi trùng lặp và cổng chất lượng bảy lớp; đảm bảo "
        "mọi bản ghi bị loại đều được đếm và ghi lại chứ không bị loại bỏ âm thầm.")
    T.bullet(
        "Cài đặt ba nhóm mô hình dự báo giá gồm hồi quy tuyến tính, mô hình ARIMA "
        "và mạng nơ-ron hồi quy LSTM, kèm bộ đánh giá trên tập dữ liệu hold-out "
        "với bốn chỉ số: sai số tuyệt đối trung bình, sai số bình phương trung "
        "bình căn bậc hai, sai số phần trăm tuyệt đối trung bình và tỷ lệ đúng "
        "hướng.")
    T.bullet(
        "Xây dựng khung backtest trung thực với nguyên tắc thực thi ở bar kế "
        "tiếp, mô phỏng phí giao dịch và trượt giá, cùng hai chiến lược mẫu là "
        "giao cắt đường trung bình động và chiến lược chỉ số sức mạnh tương đối; "
        "xây dựng đường cơ sở mua và giữ để làm chuẩn so sánh.")
    T.bullet(
        "Xây dựng phương pháp kiểm định walk-forward đánh giá chiến lược ngoài "
        "mẫu trên nhiều cửa sổ trượt theo thời gian, chạy trên quy mô đa mã "
        "với lấy mẫu phân tầng theo nhóm thị trường.")
    T.bullet(
        "Xây dựng trợ lý AI dựa trên cơ chế gọi công cụ, với các công cụ đọc và "
        "tính toán trực tiếp trên kho dữ liệu để bảo đảm mọi số liệu trong câu "
        "trả lời đều truy vết được và không bị bịa đặt.")
    T.bullet(
        "Xây dựng giao diện web phục vụ tra cứu và trực quan hoá kết quả, đồng "
        "thời vận dụng và phát huy các kiến thức đã học về cơ sở dữ liệu, phân "
        "tích dữ liệu lớn, học sâu và kiểm thử phần mềm; rèn luyện kỹ năng làm "
        "việc nhóm, quản lý dự án và tự nghiên cứu công nghệ mới.")

    T.h1("3. Đối tượng và phạm vi nghiên cứu")
    T.h2("3.1. Đối tượng nghiên cứu")
    T.p(
        "Đối tượng nghiên cứu của đề tài là dữ liệu chứng khoán dạng bar ngày "
        "(OHLCV – giá mở cửa, giá cao nhất, giá thấp nhất, giá đóng cửa và khối "
        "lượng giao dịch) của các mã cổ phiếu niêm yết thuộc mười bốn nhóm thị "
        "trường trên năm châu lục, cùng với bộ chỉ báo kỹ thuật và đặc trưng phái "
        "sinh từ dữ liệu đó. Phương pháp nghiên cứu thuộc loại nghiên cứu ứng "
        "dụng: đề tài xây dựng một sản phẩm phần mềm hoàn chỉnh, có kiểm chứng "
        "số liệu, và được đánh giá bằng phép thực nghiệm trên dữ liệu thật.")

    T.h2("3.2. Phạm vi nghiên cứu")
    T.p("Phạm vi nghiên cứu được giới hạn cụ thể như sau:")
    T.bullet(
        "Về dữ liệu: dữ liệu bar ngày tải từ các nhà cung cấp công khai, đồng "
        "thời có trả phí miễn phí theo giới hạn sử dụng; dữ liệu tài chính cơ "
        "bản của các mã cổ phiếu Việt Nam; và bộ chỉ báo kỹ thuật cùng đặc trưng "
        "macro được tính toán từ dữ liệu giá. Đề tài sử dụng tám nguồn dữ liệu "
        "với cơ chế chuyển đổi dự phòng tự động.")
    T.bullet(
        "Về mô hình: ba nhóm mô hình dự báo nêu trên, được huấn luyện và đánh giá "
        "riêng biệt trên tập hold-out; không sử dụng mạng học sâu quy mô lớn hay "
        "mô hình ngôn ngữ tự sinh để trực tiếp dự báo giá.")
    T.bullet(
        "Về chiến lược: hai chiến lược mẫu với tham số cấu hình được, trong đó "
        "danh mục chỉ được mua (long-only) và chỉ giữ một vị thế tại một thời điểm; "
        "không xử lý bán khống hay đòn bẩy.")
    T.bullet(
        "Về phần mềm: hệ thống được xây dựng cho môi trường nghiên cứu cá nhân "
        "với một người dùng, không phải hệ thống nhiều người dùng hay hệ thống "
        "giao dịch tiền thật. Đề tài không tuyên bố khả năng giao dịch chứng "
        "khoán và không cam kết lợi nhuận.")

    T.h1("4. Phân tích các công trình có liên quan")
    T.p(
        "Nhóm nghiên cứu trước đây có thể chia thành ba hướng tiếp cận khác nhau, "
        "mỗi hướng giải quyết được một phần của bài toán và để lại một khoảng "
        "trống mà đề tài này hướng tới.")
    T.h2("4.1. Hướng tiếp cận dự báo giá chứng khoán")
    T.p(
        "Hướng nghiên cứu phổ biến nhất là dự báo giá tương lai dựa trên dữ liệu "
        "lịch sử. Các mô hình thống kê kinh điển như ARIMA và các biến thể của nó "
        "được sử dụng rộng rãi vì tính giải thích được và yêu cầu lượng dữ liệu "
        "vừa phải [3], [14], [37]. Trong những năm gần đây, các mô hình học sâu như "
        "mạng nơ-ron hồi quy LSTM và các kiến trúc biến đổi (transformer) được áp "
        "dụng vào bài toán này với kỳ vọng nắm b được các quan hệ phi tuyến phức tạp "
        "mà mô hình tuyến tính không thể hiện được [6], [20], [28], [42], [47]. Một "
        "hướng tiếp cận thứ ba là khai thác dữ liệu văn bản đi kèm cổ phiếu, "
        "chẳng hạn thông điệp doanh nghiệp hay tin tức, với giả định rằng từ ngữ "
        "có tín hiệu về sắc thái tài chính của doanh nghiệp [22]. Tuy nhiên, "
        "các nghiên cứu đánh giá lại trên dữ liệu thị trường chứng khoán đều chỉ ra "
        "một điều mà các bài báo ban đầu thường không đề cập tới: trên tần suất "
        "ngày, tỷ lệ đúng hướng của phần lớn mô hình dự báo giá nằm quanh 50%, tức "
        "gần như không có kỹ năng dự đoán chiều đi thị trường vượt quá mức ngẫu "
        "nhiên [7], [11], [35], [45]. Hệ quả là giá trị thực sự của một mô hình dự báo giá "
        "nằm ở sai số tuyệt đối nhỏ chứ không nằm ở khả năng đoán đúng hướng.")
    T.p(
        "Hai bài học rút ra từ hướng này được đề tài tiếp nhận trực tiếp. Thứ nhất, "
        "việc đánh giá phải dựa trên một tập kiểm tra tách theo thứ tự thời gian, "
        "vì hàm chia ngẫu nhiên đưa dữ liệu tương lai vào tập huấn luyện và làm "
        "hỏng mọi kết luận rút ra [2], [21]. Thứ hai, khi đánh giá một mô hình trên "
        "dữ liệu có quy mô lớn, cần báo cáo cả phân phối lỗi chứ không chỉ một "
        "điểm ước lượng tối ưu, và cần cung cấp khoảng tin sai số để người dùng biết "
        "mức độ bất định của dự báo [8], [32].")
    T.h2("4.2. Hướng tiếp cận kiểm thử chiến lược giao dịch")
    T.p(
        "Hướng thứ hai quan tâm tới việc đánh giá một quy tắc giao dịch trên lịch "
        "sử. Các thư viện mã nguồn mở phổ biến như Backtrader hay Zipline cung cấp "
        "khung mô phỏng đầy đủ, nhưng bản thân khung chỉ là công cụ trung tính: nó "
        "đúng hay sai phụ thuộc hoàn toàn vào cách người dùng thiết lập phép thử. "
        "Về mặt phương pháp luận, hướng này đã trải qua một quá trình tiến hoá "
        "đáng chú ý: từ backtest trên toàn bộ lịch sử, ngành nghiên cứu dần chuyển "
        "sang phương pháp kiểm định walk-forward, trong đó mô hình được huấn luyện "
        "và đánh giá liên tục trên các đoạn dữ liệu trượt theo thời gian, nhằm mô "
        "phỏng sát nhất tình huống ra quyết định trong thực tế [21]. Song song với đó, "
        "việc so sánh với đường cơ sở mua và giữ trở thành chuẩn mực bắt buộc, và "
        "nguyên tắc thực thi ở bar kế tiếp được xem là điều kiện tiên quyết để kết "
        "quả backtest có ý nghĩa [21], [36].")
    T.p(
        "Một bài học cụ thể đến từ cảnh báo về các nguy cơ của backtest trong tài "
        "chính: do dữ liệu tài chính có tính chu kỳ, một phép backtest có thể tạo ra "
        "kết quả tốt đẹp chỉ vì chiến lược đã “biết” trước các điều kiện thị "
        "trường của kỳ kiểm tra, và nếu không có đường cơ sở so sánh cùng điều kiện "
        "thì con số thu được không mang ý nghĩa gì [21]. Đề tài vì vậy đặt đường cơ "
        "sở mua và giữ vào một mô-đun dùng chung với bộ backtest, để hai bên chắc "
        "chắn được đo trên cùng những phiên, cùng mức phí và cùng quy ước khớp lệnh.")
    T.h2("4.3. Hướng tiếp cận kiến trúc kho dữ liệu và trợ lý AI")
    T.p(
        "Hướng thứ ba đến từ ngành kho dữ liệu. Kiến trúc Medallion với ba tầng "
        "Bronze – Silver – Gold đã trở thành mô hình de facto cho các đường ống "
        "dữ liệu lớn, nhờ khả năng truy vết, tái dựng được và tách biệt rõ ràng "
        "giữa dữ liệu thô với dữ liệu đã sẵn sàng phân tích [43]. Bên cạnh đó, các "
        "chuẩn định dạng lưu trữ dạng cột như Apache Parquet và Apache Iceberg cho "
        "phép ghi bổ sung, phân vùng và truy vấn theo thời gian trên nền tảng lưu "
        "trữ đối tượng giá rẻ [25], [27], [40]. Nghiên cứu về giá trị của dữ liệu trong học máy "
        "cũng chỉ ra rằng chất lượng và tính nhất quán của dữ liệu có ảnh hưởng "
        "đến hiệu quả mô hình không kém gì việc lựa chọn thuật toán [18]. Ở lớp trên "
        "cùng, ngành công nghệ đã chuyển từ mô hình trợ lý dựa trên truy xuất tài "
        "liệu (retrieval) sang kiến trúc dựa trên cơ chế gọi công cụ, trong đó mô "
        "hình ngôn ngữ được quyền gọi hàm tính toán thật để lấy số liệu [4], [11], [23].")
    T.p(
        "Các công trình trong ba hướng trên tuy khác nhau về công nghệ nhưng chung "
        "một điểm mạnh và điểm yếu. Điểm mạnh là mỗi hướng đều đưa ra một lý thuyết "
        "nền tảng có kiểm chứng được: hiệu quả thị trường và độ nhiễu thị trường "
        "giải thích vì sao tỷ lệ đúng hướng không vượt quá mức ngẫu nhiên [7], [35]; "
        "các nghiên cứu về thanh khoản cho thấy tác động của khủng hoảng đến độ "
        "sâu thị trường khác nhau giữa các thời kỳ [5]; mô hình xếp hạng thời gian "
        "và mạng nơ-ron hồi quy cải thiện dự báo trong các bài toán phân tích "
        "quan hệ giữa các chuỗi [9]. Điểm yếu chung là phần lớn các công trình này "
        "dùng dữ liệu mẫu hoặc dữ liệu tải sẵn một lần, không có cơ chế kiểm chứng "
        "chất lượng dữ liệu, và phần lớn kết quả backtest được báo cáo mà không có "
        "đường cơ sở so sánh cùng điều kiện.")
    T.p(
        "Khoảng trống mà đề tài này hướng tới nằm ở chỗ ba hướng trên thường "
        "được phát triển độc lập, trong khi phần lớn công trình dùng dữ liệu mẫu "
        "hoặc dữ liệu tải sẵn một lần mà không có cơ chế kiểm chứng chất lượng, và "
        "phần lớn kết quả backtest được báo cáo mà không có đường cơ sở so sánh "
        "cùng điều kiện. Đề tài hướng tới việc kết nối ba hướng này thành một "
        "nền tảng thống nhất, với nguyên tắc bất di bất dịch: mọi con số trên "
        "màn hình phải là dữ liệu thật, và hệ thống phải báo cáo trung thực cả "
        "khi kết quả bất lợi.")

    T.h1("5. Phương pháp nghiên cứu")
    T.p(
        "Để thực hiện đề tài, nhóm sử dụng kết hợp năm phương pháp nghiên cứu sau:")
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
        "Kết quả dự kiến của đề tài bao gồm một nền tảng phần mềm hoàn chỉnh với "
        "ba khối chức năng: nền tảng dữ liệu có truy vết và cổng chất lượng; bộ "
        "phân tích gồm ba mô hình dự báo, hai chiến lược kiểm thử và phương pháp "
        "kiểm định walk-forward đa mã; cùng giao diện web bảy trang và trợ lý AI "
        "gọi được các công cụ nghiệp vụ. Bên cạnh sản phẩm, đề tài kỳ vọng đạt "
        "được một bộ số liệu kiểm chứng đo được trên dữ liệu thật, qua đó trả lời "
        "bằng số liệu các câu hỏi cốt lõi: mô hình dự báo nào cho sai số nhỏ hơn "
        "trên tập hold-out, tỷ lệ đúng hướng thực tế là bao nhiêu, chiến lược giao "
        "dịch có vượt được đường cơ sở mua và giữ hay không, và mức độ quá khớp "
        "tham số của chiến lược là bao nhiêu. Nếu kết quả trả lời là không, đề tài "
        "vẫn hoàn thành mục tiêu của mình – đó là cung cấp một công cụ đo lường "
        "đúng, thay vì một con số đẹp.")


# =====================================================================
#  CHUONG 1
# =====================================================================
def build_chapter1():
    T.part_title("PHẦN NỘI DUNG")
    T.chapter("CHƯƠNG 1: KHẢO SÁT THỰC TRẠNG VÀ XÁC ĐỊNH YÊU CẦU", page_break=False)

    T.h1("1.1. Khảo sát thực trạng")
    T.p(
        "Nghiên cứu dữ liệu chứng khoán trên quy mô lớn hiện nay phụ thuộc vào ba "
        "không gian làm việc song song: không gian lưu trữ dữ liệu lịch sử, không "
        "gian tính toán mô hình, và không gian trình bày kết quả cho người sử "
        "dụng. Bài toán của đồ án nằm ở chỗ kết nối ba không gian này sao cho logic "
        "chỉ tồn tại ở một nơi, mọi con số đều truy vết được nguồn gốc, và phép "
        "đo luôn được thực hiện với cùng một quy ước.")
    T.p(
        "Khảo sát các nền tảng phân tích chứng khoán phổ biến cho thấy ba khoảng "
        "trống lặp lại. Một là khoảng trống về tính tái lập: nhiều công cụ cho "
        "phép người dùng tải dữ liệu về máy và tự điều chỉnh mọi tham số của phép "
        "tính, nhưng không cho biết dữ liệu đó đã qua xử lý những gì. Hai là "
        "khoảng trống về sự cô lập giữa các mô hình: khi so sánh ba mô hình dự "
        "báo, nhiều báo cáo dùng các tập dữ liệu khác nhau cho từng mô hình, khiến "
        "phép so sánh trở nên không có ý nghĩa. Ba là khoảng trống về kiểm định: "
        "kết quả backtest thường được trình bày như một con số đơn lẻ, thiếu "
        "đường cơ sở so sánh và thiếu phép đo ngoài mẫu.")
    T.p(
        "Ở phía hạ tầng, các bài toán về tính nhất quán dữ liệu cũng tồn tại "
        "những hình thức riêng. Khi dữ liệu được thu thập từ nhiều nhà cung cấp, "
        "mỗi bên quy ước khác nhau về đơn vị tiền tệ, múi giờ ghi nhận và cách "
        "xử lý ngày nghỉ lễ. Nếu không chuẩn hoá, cùng một phiên giao dịch sẽ bị "
        "ghi nhận thành nhiều bản ghi khác nhau. Nghiêm trọng hơn, hiện tượng gãy "
        "thang giá do cổ phiếu bị chia tách có thể làm giá tăng gấp nhiều lần chỉ "
        "trong một ngày; nếu dữ liệu này đi vào tính toán chỉ báo mà không được "
        "sửa, các đường trung bình động, chỉ số sức mạnh tương đối và biên độ "
        "thật sẽ mang giá trị hoàn toàn sai.")
    T.p(
        "Từ khảo sát này, hệ thống được xây dựng của đồ án tập trung giải quyết "
        "bốn yêu cầu cốt lõi: chuẩn hoá dữ liệu về một biểu diễn thống nhất có "
        "kiểm soát chất lượng; đảm bảo mọi phép so sánh mô hình diễn ra trên "
        "cùng một tập dữ liệu; cung cấp đường cơ sở so sánh cho mọi phép đo chiến "
        "lược; và thực hiện phép đo chiến lược ngoài mẫu để đánh giá mức độ quá "
        "khớp tham số.")

    T.h1("1.2. Hệ thống tương tự và ưu nhược điểm")
    T.p(
        "Để định vị rõ đóng góp của đề tài, nhóm đối chiếu với các hệ thống và "
        "thư viện đại diện cho ba nhóm nhu cầu: nền tảng phân tích dữ liệu tài "
        "chính, thư viện kiểm thử chiến lược giao dịch, và trợ lý hội thoại trên "
        "dữ liệu doanh nghiệp. Bảng so sánh tổng hợp được trình bày tại Bảng 1.")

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
        "Bảng 1. So sánh hệ thống tương tự và ưu nhược điểm",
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
        "Các yêu cầu trên dẫn tới lựa chọn công nghệ cụ thể, trình bày tại Bảng 2. "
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
        "Bảng 2. Danh mục công nghệ sử dụng trong hệ thống", widths=[2.8, 4.6, 8.6],
        size=12)

    T.h1("1.4. Phân tích yêu cầu")
    T.p(
        "Từ bốn nhóm yêu cầu đã xác định, kiến trúc của hệ thống được chia thành "
        "ba khối chức năng với ranh giới trách nhiệm rõ ràng. Khối nền tảng dữ "
        "liệu chịu trách nhiệm thu thập, kiểm soát chất lượng và tổ chức dữ liệu. "
        "Khối bộ phân tích chịu trách nhiệm huấn luyện, dự báo và kiểm định chiến "
        "lược. Khối giao diện và trợ lý AI chịu trách nhiệm trình bày và tra cứu. "
        "Mỗi khối giao tiếp với khối bên dưới qua một giao diện duy nhất – đường dẫn "
        "REST với định dạng trả về thống nhất.")
    T.p(
        "Ranh giới này mang lại một lợi ích cụ thể quan trọng: logic chỉ tồn tại ở "
        "một nơi. Chẳng hạn, chỉ số sức mạnh tương đối được tính đúng một lần ở "
        "tầng dữ liệu; giao diện chỉ đọc kết quả chứ không tự tính lại. Nhờ vậy, "
        "tình trạng biểu đồ mâu thuẫn với bảng số liệu – một lỗi rất hay gặp khi "
        "cùng một phép tính được viết lại ở nhiều nơi – không thể xảy ra.")

    T.figure(os.path.join(FIG, "fig01_kien_truc_tong_the.png"),
              "Hình 1. Kiến trúc tổng thể của hệ thống Stock Lakehouse AI",
              width_cm=16.0)
