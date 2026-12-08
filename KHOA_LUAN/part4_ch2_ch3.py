# -*- coding: utf-8 -*-
"""Phan 4: CHUONG 2 (co so ly thuyet) + CHUONG 3 (phan tich thiet ke)."""

# Ghi các chương cơ sở lý thuyết và phân tích thiết kế theo thứ tự nội dung.
import os
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, BOMON,
                    KHOA, TRUONG, DE_TAI, THOI_GIAN, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, qn, OxmlElement)

# =====================================================================
#  CHUONG 2
# =====================================================================
def build_chapter2():
    T.chapter("CHƯƠNG 2: CƠ SỞ LÝ THUYẾT")

    T.p(
        "Chương này trình bày những nền tảng lý thuyết mà đề tài sử dụng. Mỗi "
        "phần đều đi từ định nghĩa và nguyên lý cốt lõi, sau đó chỉ ra vì sao nguyên "
        "lý đó quan trọng đối với hệ thống đang xây dựng, và cuối cùng là cách "
        "đề tài thực thi nguyên lý ấy trong mã nguồn.")

    T.h1("2.1. Kiến trúc kho dữ liệu và mô hình Medallion")
    T.h2("2.1.1. Kho dữ liệu và kiến trúc Lakehouse")
    T.p(
        "Kho dữ liệu (data warehouse) lưu trữ dữ liệu đã được cấu trúc theo một "
        "lược đồ cố định, tối ưu cho việc truy vấn phân tích. Ưu điểm của nó là "
        "truy vấn nhanh và dễ kiểm soát; hạn chế là chi phí nhập dữ liệu cao và "
        "kém linh hoạt với dữ liệu có cấu trúc chưa xác định. Ngược lại, kho dữ "
        "liệu dạng tệp (data lake) lưu dữ liệu thô ở dạng tệp trên kho đối tượng, "
        "giữ nguyên tính chất của dữ liệu nguồn và chi phí lưu trữ rất thấp; hạn "
        "chế là dữ liệu trở nên khó quản lý và dễ sinh nhiều bản sao.")
    T.p(
        "Kiến trúc Lakehouse ra đời để dung hòa hai ưu điểm trên: lưu trữ dữ liệu "
        "theo kiểu kho đối tượng nhưng tổ chức nó theo kiểu kho phân tích. Trong "
        "đề tài này, kiến trúc được cụ thể hoá theo mô hình Medallion với ba tầng, "
        "mỗi tầng thực hiện một chức năng khác nhau [43]:")
    T.bullet(
        "Tầng Bronze là tầng ghi thô: dữ liệu được giữ nguyên đúng như nhà cung "
        "cấp trả về, không sửa một giá trị nào, kèm theo thông tin nguồn và thời "
        "điểm thu thập. Tầng này bất biến – mọi thay đổi về sau đều được thực hiện "
        "bằng cách dựng lại tầng mới chứ không sửa đè bản ghi gốc.",
        level=0)
    T.bullet(
        "Tầng Silver là tầng làm sạch: loại bỏ bản ghi không hợp lệ, chuẩn hoá múi "
        "giờ và quy tắc phiên giao dịch, sửa lỗi gãy thang giá và khử trùng lặp. "
        "Bản ghi bị loại không bị xoá vứt mà được ghi riêng vào thư mục lỗi.",
        level=0)
    T.bullet(
        "Tầng Gold là tầng phân tích: tính toán chỉ báo kỹ thuật và đặc trưng phái "
        "sinh, cùng cột đáp án dùng cho huấn luyện, được ghi ở định dạng tối ưu cho "
        "việc đọc lại.", level=0)
    T.p(
        "Điểm mấu chốt của mô hình này là khả năng truy vết. Vì tầng Bronze giữ "
        "nguyên dữ liệu gốc kèm dấu vết nguồn, nếu một đặc trưng ở tầng Gold được "
        "nghi ngờ là sai, có thể truy ngược lại tệp Parquet gốc và đối chiếu. Đề "
        "tài hiện thực hoá cơ chế này bằng tệp `_lineage.json` đi kèm mỗi mã cổ "
        "phiếu, ghi lại nguồn dữ liệu và mốc thời gian thu thập cho từng lần ghi.")

    T.h2("2.1.2. Định dạng Parquet và kho đối tượng")
    T.p(
        "Parquet là định dạng lưu trữ dữ liệu theo chiều cột, nén bằng thuật toán "
        "từ điển giống cây và tối ưu cho phép đọc chỉ những cột cần dùng [40]. Với dữ "
        "liệu tài chính có đặc điểm số cột lớn nhưng số dòng trung bình mỗi mã "
        "khá ít, định dạng này giảm đáng kể dung lượng lưu trữ và thời gian đọc so "
        "với định dạng hàng. Đề tài sử dụng Parquet với sơ đồ phân vùng theo mã cổ "
        "phiếu, năm và tháng, giúp việc truy vấn một mã trong một khoảng thời gian "
        "chỉ phải đọc các tệp liên quan thay vì toàn bộ dữ liệu.")
    T.p(
        "Kho đối tượng MinIO cung cấp giao diện tương thích với dịch vụ lưu trữ đối "
        "tượng S3 của Amazon, cho phép hệ thống thay đổi nơi lưu trữ bằng cách đổi "
        "cấu hình mà không phải sửa mã nguồn [25]. Điều quan trọng là đề tài còn hiện "
        "thực một phương án dự phòng lưu trên tệp cục bộ với cùng một giao diện lập "
        "trình, nhờ đó toàn bộ pipeline không cần biết nó đang nói chuyện với hệ "
        "thống lưu trữ nào. Khi MinIO không khả dụng, hệ thống chậm đi nhưng không "
        "sập. Cách tổ chức này thuộc họ nguyên tắc thiết kế cho hệ thống dữ liệu "
        "phân tán, nơi độ bền và khả năng tái dựng được quan trọng hơn tối ưu hoá "
        "tốc độ [27].")

    T.h1("2.2. Quản lý chất lượng dữ liệu")
    T.h2("2.2.1. Bộ lọc hợp lý và hai mốc tham chiếu")
    T.p(
        "Bộ lọc hợp lý là lớp kiểm tra đầu tiên, đặt ngay trước khi ghi vào tầng "
        "Bronze, nhằm chặn những bản ghi không thể là dữ liệu thị trường thật: giá "
        "bằng không hoặc âm, khối lượng âm, mốc thời gian nằm ngoài mọi phiên giao "
        "dịch hợp lệ, hay giá lệch khỏi mức trung vị lịch sử quá xa.")
    T.p(
        "Một chi tiết thiết kế đáng lưu ý là bộ lọc này dùng hai mốc tham chiếu "
        "riêng biệt thay vì một. Mốc đáy của chuỗi giá trả lời câu hỏi “giá này có "
        "thấp bất thường so với chính mã này không”, còn mốc trung vị trả lời câu "
        "hỏi “giá này có hợp lý so với thị trường không”. Dùng một mốc sẽ hoặc loại "
        "bỏ nhầm các bản ghi hợp lệ, hoặc cho phép lọt các bản ghi sai. Trong quá "
        "trình kiểm thử, một tỷ lệ 10:1 giữa giá đáy và giá trung vị bị áp dụng và "
        "khiến một số bản ghi hợp lệ bị từ chối; điều chỉnh lại ngưỡng đã khôi "
        "phục được việc chấp nhận các bản ghi đúng. Cách xử lý này phản ánh một "
        "nguyên tắc chung của kỹ thuật dữ liệu hiện đại: mọi bộ lọc đều là "
        "công cụ ước lượng, và độ chính xác của nó phải được đo chứ không được "
        "giả định [48].")

    T.h2("2.2.2. Xử lý lỗi gãy thang giá")
    T.p(
        "Khi một công ty chia tách cổ phiếu theo tỷ lệ một đổi hai, giá điều chỉnh "
        "trên sàn giảm một nửa trong một ngày. Trong chuỗi dữ liệu thô, điều này "
        "tạo ra một bước nhảy giá khổng lồ không gắn với bất kỳ sự kiện kinh tế "
        "nào. Nếu đưa dữ liệu như vậy vào tính toán chỉ báo, chỉ số sức mạnh tương "
        "đối sẽ báo động quá mua ở ngay ngày chia tách, biên độ thật sẽ bị phình "
        "vọt, và đường trung bình động sẽ bị méo trong suốt cửa sổ tính. Đề tài "
        "vì vậy hiện thực một bộ phát hiện dựa trên tỷ lệ nhảy giá bất thường kết "
        "hợp với lịch sử chia tách, và điều chỉnh lại chuỗi giá tương ứng. Về mặt "
        "phương pháp luận, bước chuẩn hoá này tương đương với việc đưa dữ liệu về "
        "trạng thái dừng để các phép kiểm định thống kê sau đó có ý nghĩa [31], [34].")

    T.h2("2.2.3. Chuẩn hoá phiên giao dịch theo sàn")
    T.p(
        "Mỗi sàn giao dịch có múi giờ, lịch giao dịch và danh sách ngày nghỉ lễ "
        "riêng. Nếu quy đổi mọi mốc thời gian về giờ quốc tế phối hợp một cách máy "
        "móc mà không biết múi giờ của sàn, các phiên giao dịch sẽ bị lệch nhau và "
        "một số phiên sẽ bị ghi nhận thành hai phiên. Đề tài xây dựng bảng ánh xạ "
        "múi giờ theo từng sàn, kết hợp danh sách ngày giao dịch thực tế được suy "
        "ra từ chính lịch sử dữ liệu của mã đó, để chuẩn hoá mọi bản ghi về đúng "
        "phiên giao dịch của nó.")
    T.p(
        "Một tình huống tinh vi hơn là bar chụp giữa phiên: giá tại thời điểm mười "
        "hai giờ hai mươi chín giờ chưa phải giá chốt của ngày và có thể khác với "
        "giá đóng cửa. Nếu coi bar đó là dữ liệu hoàn chỉnh, hệ thống sẽ báo cáo "
        "một sự xung đột giữa các nhà cung cấp, trong khi thực tế đây chỉ là hai "
        "trạng thái khác nhau của cùng một phiên. Đề tài vì vậy phân biệt riêng "
        "trường hợp này thay vì gộp vào nhóm xung đột dữ liệu.")

    T.h2("2.2.4. Cổng chất lượng dữ liệu")
    T.p(
        "Các kiểm tra nêu trên đều cần được chạy thủ công nếu chỉ đặt trong mã. "
        "Nhưng kiểm tra thủ công mà không có ai theo dõi thì hệ thống vẫn có thể sai "
        "mà vẫn trông bình thường. Đề tài vì vậy xây dựng một cổng chất lượng trả "
        "lời cho câu hỏi “dữ liệu hiện tại trong kho có sạch không, và sạch từ khi "
        "nào”, với sáu lớp kiểm tra độc lập vì chúng hỏng theo những nguyên nhân "
        "khác nhau. Bảng 13 trình bày chi tiết từng lớp.")
    T.p(
        "Một điểm thiết kế đáng chú ý là cổng chất lượng không quét lại toàn bộ tập "
        "mã mỗi lần chạy, vì phép đo đó đòi hỏi một lệnh mạng cho từng mã. Thay "
        "vì vậy, cổng chạy theo lịch luân phiên: mỗi lượt kiểm tra một lát cắt của "
        "tập mã và các lát cắt tích luỹ dần, nên một lượt đơn lẻ vẫn rẻ nhưng một "
        "chu kỳ quét đầy đủ vẫn hoàn tất. Trạng thái luân phiên được lưu xuống đĩa "
        "để việc khởi động lại không làm mất phần đã kiểm tra.")

    T.h1("2.3. Học máy và dự báo chuỗi thời gian")
    T.h2("2.3.1. Hồi quy tuyến tính")
    T.p(
        "Hồi quy tuyến tính ước lượng quan hệ tuyến tính giữa một hoặc nhiều biến "
        "độc lập và biến phụ thuộc bằng phương pháp bình phương nhỏ nhất [15]. Trong bối "
        "cảnh dự báo giá, biến phụ thuộc là giá đóng cửa của phiên kế tiếp, còn "
        "biến độc lập là các đặc trưng kỹ thuật và giá của phiên hiện tại. Ưu điểm "
        "lớn nhất của mô hình này là số học minh bạch, hệ số có thể diễn giải được "
        "và quá trình huấn luyện nhanh; hạn chế là khả năng nắm bắt quan hệ phi tuyến "
        "rất hạn chế. Trong hệ thống, đây là mô hình chạy chính cho dự báo phiên kế "
        "tiếp trên quy mô toàn bộ tập mã. Việc chuẩn hoá đặc trưng và lựa chọn "
        "mô hình được thực hiện bằng các công cụ quen thuộc của hệ sinh thái học máy "
        "khoa học Python [29], [30], [24].")

    T.h2("2.3.2. Mô hình ARIMA")
    T.p(
        "Mô hình ARIMA kết hợp ba thành phần: phần tự hồi quy cấp p để mô tả quan "
        "hệ giữa các giá trị quá khứ gần nhất, phần sai số sai lệch cấp d để mô tả "
        "xu hướng, và phần trung bình động cấp q để mô tả nhiễu. Mô hình được ước "
        "lượng bằng phương pháp tối đa hoá khả năng, tức tối đa hoá khả năng quan sát "
        "được dữ liệu [3], [14]. ARIMA có ưu điểm là hiệu quả với chuỗi có xu hướng và tự "
        "tương quan rõ ràng, nhưng yêu cầu chuỗi tương đối dài và các tham số phải "
        "được chọn cẩn thận.")

    T.h2("2.3.3. Mạng nơ-ron hồi quy LSTM")
    T.p(
        "LSTM là biến thể của mạng nơ-ron hồi quy, bổ sung cơ chế cổng cho phép mạng "
        "quyết định thông tin nào nên được ghi nhớ và thông tin nào nên bị quên [6], "
        "[20]. Nhờ "
        "vậy, mạng có khả năng giữ được thông tin của các bước trước rất xa, điều mà "
        "mạng hồi quy thuần túy không làm được và dẫn tới hiện tượng mất dần thông "
        "tin. Trong hệ thống, mạng LSTM được xây dựng gồm hai tầng với cơ chế dừng "
        "sớm dựa trên tập kiểm định, đồng thời được nạp theo kiểu trì hoãn để tránh "
        "lỗi nạp thư viện khi không dùng tới [26].")

    T.h2("2.3.4. Nguyên tắc chia tập dữ liệu theo thời gian")
    T.p(
        "Đây là nguyên lý quan trọng nhất trong toàn bộ phần dự báo. Với dữ liệu "
        "chuỗi thời gian, việc chia tập huấn luyện và kiểm tra bằng hàm chia ngẫu "
        "nhiên – một thông lệ hoàn toàn hợp lý với bài toán phân loại – là sai lầm "
        "nghiêm trọng [2], [21]. Hàm chia ngẫu nhiên đưa dữ liệu của tháng mười hai năm "
        "năm ngoái vào tập huấn luyện, trong khi dữ liệu của tháng mười hai năm "
        "này lại nằm trong tập kiểm tra; mô hình khi đó đã “biết” tương lai của "
        "chính nó. Cách chia đúng đặt mốc theo thời gian: một đoạn đầu để huấn "
        "luyện, một đoạn kế tiếp để kiểm định và dừng sớm, và một đoạn cuối cùng "
        "chưa từng được nhìn thấy để đo lần cuối.")
    T.p(
        "Cùng nguyên lý này áp dụng cho bộ chuẩn hoá: bộ chuẩn hoá phải chỉ được "
        "hiệu chỉnh trên tập huấn luyện, rồi áp dụng nguyên vẹn cho tập kiểm định "
        "và tập kiểm tra. Nếu tính lại bộ chuẩn hoá trên tập kiểm định thì thông "
        "tin của tập kiểm định đã thấm vào quá trình huấn luyện. Đề tài tách riêng "
        "hai hàm cho hai mục đích này nhằm ngăn chặn nhầm lẫn.")

    T.h2("2.3.5. Cột đáp án không rò rỉ")
    T.p(
        "Khi xây dựng tập dữ liệu cho mô hình dự báo, cột đáp án được hình thành "
        "bằng cách dịch chuỗi giá đóng cửa đúng một phiên về phía trước. Điểm mấu "
        "chốt là mọi đặc trưng đầu vào cũng phải được dịch tương ứng, sao cho tại "
        "mỗi dòng, đầu vào chỉ chứa thông tin có trước thời điểm dự báo và đáp án "
        "là giá của phiên kế tiếp. Bảng 6 trình bày cụ thể tập đặc trưng đầu vào "
        "của ba mô hình.")
    T.p(
        "Nguyên lý này còn được củng cố bởi yêu cầu idempotence của quá trình tạo "
        "đặc trưng: nếu tầng Silver đã chứa đặc trưng từ lần chạy trước, lần "
        "chạy mới phải khôi phục về đúng tập cột gốc trước khi tính toán lại. Nếu "
        "không, các đặc trưng cũ và mới sẽ trộn lẫn và kết quả sẽ không tái lập "
        "được.")
    T.p(
        "Khi một dòng bị thiếu giá trị ở một số đặc trưng, hệ thống không điền "
        "bằng giá trị trung bình của toàn bộ tập dữ liệu, vì làm vậy sẽ tạo ra "
        "thông tin rò rỉ từ tập kiểm tra vào tập huấn luyện. Thay vào đó, giá trị "
        "thiếu được giữ nguyên trạng thái thiếu và dòng đó bị loại khỏi tập huấn "
        "luyện một cách có kiểm soát. Nguyên tắc này cùng với cách xử lý giá trị "
        "thiếu theo chuỗi của Van Buuren và Groothuis-Oudshoorn [41] là lý do đề tài "
        "ghi rõ trong tài liệu rằng chất lượng dữ liệu và tính trung thực của phép "
        "đo là hai mối quan tâm riêng biệt, không phải một.")

    T.h1("2.4. Kiểm thử chiến lược giao dịch")
    T.h2("2.4.1. Nguyên tắc thực thi ở bar kế tiếp")
    T.p(
        "Đây là nguyên lý trung tâm của phương pháp backtest. Tín hiệu mua hoặc bán "
        "được sinh ra khi bar hiện tại đã đóng cửa, tức là vào thời điểm mà người "
        "giao dịch chỉ có thông tin của các bar trước đó. Vì vậy lệnh phải được "
        "khớp ở bar kế tiếp, tại giá mở cửa của bar đó [21], [36].")
    T.p(
        "Hãy xét một ví dụ để thấy rõ hậu quả. Giả sử giá ngày một thấp hơn giá "
        "ngày hai. Nếu dùng giá đóng cửa ngày một để ra tín hiệu “mua”, rồi lại "
        "khớp lệnh ngay tại giá đóng cửa ngày một, thì quyết định đã dựa trên việc "
        "biết trước ngày một tăng hay giảm. Đó chính xác là định nghĩa của thiên lệch "
        "nhìn thấy tương lai, và kết quả backtest theo cách đó sẽ đẹp một cách vô "
        "nghĩa. Với cơ chế dịch tín hiệu đúng một bước, tín hiệu sinh ra lúc mười "
        "lăm giờ ngày đó sẽ khớp lệnh lúc chín giờ ba mươi sáng hôm sau – một thời "
        "điểm mà giá ngày mai chưa thể biết.")

    T.h2("2.4.2. Mô phỏng phí giao dịch và trượt giá")
    T.p(
        "Một backtest coi là mua bán miễn phí sẽ cho ra lợi nhuận cao hơn thực tế. "
        "Đề tài mô phỏng hai thành phần chi phí: phí giao dịch tính theo tỷ lệ phần "
        "trăm trên mỗi lần mua hoặc bán, và trượt giá thể hiện việc giá khớp lệnh "
        "thực tế lệch khỏi giá báo. Giá mua thực hiện được đẩy lên bằng trượt giá, "
        "giá bán thực hiện được đẩy xuống.")
    T.p(
        "Có một điểm tinh tế trong hạch toán: khi tính lãi lỗ của một giao dịch, "
        "phải trừ cả phí mua lẫn phí bán. Trong quá trình triển khai, một lỗi đã "
        "được phát hiện và sửa: tổng lãi của các giao dịch không bằng vốn cuối trừ "
        "vốn đầu, mà chênh lệch đúng bằng tổng phí mua. Hệ quả là tỷ lệ thắng và "
        "hệ số lợi nhuận đều sai, và một giao dịch lỗ vẫn có thể bị báo là thắng. "
        "Bản chất của lỗi này cho thấy vì sao bất biến kế toán phải được kiểm chứng "
        "bằng test tự động thay vì bằng mắt: các con số nhìn vẫn đúng, chỉ có "
        "mối quan hệ giữa chúng là sai.")

    T.h2("2.4.2.1. Sai số cộng của số thực và dung sai khi so tiền mặt")
    T.p(
        "Trong toán học lý tưởng, tổng chi phí mua bằng đúng số tiền có thể dùng, "
        "không vượt quá số dư. Trên máy tính, với số thực dấu phẩy, hai vế lệch "
        "nhau một lượng rất nhỏ – khoảng 1,8 nhân 10 mū âm mười hai trên tài khoản "
        "mười nghìn đơn vị. Lượng đó nhỏ hơn một xu, nhưng đủ để phá vỡ hệ thống: với "
        "điều kiện so sánh nghiêm ngặt, lệnh hợp lệ bị từ chối; và vì danh mục "
        "chỉ giữ được một vị thế, mọi lệnh mua sau đó cũng bị bỏ qua.")
    T.p(
        "Triệu chứng nhìn thấy được là phép backtest chỉ báo một giao dịch cho một "
        "chiến lược bắn mười một tín hiệu trên cùng lịch sử – chiến lược trông "
        "hỏng trong khi thực tế chưa bao giờ được phép giao dịch. Cách sửa là dùng "
        "một dung sai tương đối, nhân với số dư tiền mặt, để dung sai thay đổi theo "
        "quy mô tài khoản. Kết quả là số giao dịch tăng từ một lên hai mươi chín.")

    T.h2("2.4.3. Năm bộ chỉ số đánh giá chiến lược")
    T.p(
        "Công thức tính của năm chỉ số được trình bày tại Bảng 8. Công thức này làm "
        "theo quy ước chuẩn trong thống kê tài chính và thống kê kinh tế lượng: đặc "
        "nhân phí rủi ro được chuẩn hoá theo lãi suất phi rủi ro và đo theo chu kỳ "
        "năm, còn độ sâu sụt giảm được đo trên đường giá trị danh mục chứ không "
        "phải trên chuỗi giá của tài sản [16].")

    T.h2("2.4.4. Đường cơ sở mua và giữ")
    T.p(
        "Một chiến lược chỉ nên được đánh giá trong mối so sánh với phương án đơn "
        "giản nhất có thể: mua từ đầu kỳ và giữ đến cuối kỳ. Đường cơ sở này đặt ra "
        "một câu hỏi mà mọi phép đo phải trả lời – chiến lược có tạo ra lợi nhuận "
        "vượt trội so với việc không làm gì cả, hay chỉ đang phân bổ lại rủi ro? "
        "Đây cũng là cách kiểm chứng chuẩn trong nghiên cứu dự báo: một mô hình "
        "chỉ được xem là có giá trị khi vượt qua được đường cơ sở đơn giản nhất, "
        "và đường cơ sở dùng để so sánh phải được dựng trên cùng tập dữ liệu và "
        "cùng thông tin đã biết tại thời điểm dự báo [1].")
    T.p(
        "Điểm mấu chốt là đường cơ sở phải được mô phỏng trên đúng những phiên, cùng "
        "mức phí và cùng quy ước khớp lệnh mà chiến lược sử dụng. Nếu không, phép "
        "so sánh trở thành so sánh hai định nghĩa khác nhau. Đề tài vì vậy đặt đường "
        "cơ sở vào một mô-đun dùng chung, để cả bộ backtest và bộ kiểm định tính "
        "theo cùng một cách.")

    T.h1("2.5. Phương pháp kiểm định walk-forward")
    T.h2("2.5.1. Vấn đề với phép đo trên toàn bộ lịch sử")
    T.p(
        "Phép backtest trên toàn bộ lịch sử có một lỗi logic khó nhận ra: chiến "
        "lược và tham số của nó đã được chọn sau khi nhìn toàn bộ lịch sử, rồi lại "
        "được đánh giá trên chính lịch sử đó. Đây giống như đoán đề sau khi đã có "
        "đáp án [21]. Phương pháp walk-forward sửa lỗi này bằng cách lặp lại quy trình "
        "trên từng đoạn nhỏ: một đoạn dùng để huấn luyện và chọn tham số, một đoạn "
        "kế tiếp dùng để đo và chưa từng được nhìn thấy, rồi trượt cả hai đoạn về "
        "phía trước và lặp lại cho tới hết lịch sử. Kết quả cuối cùng là trung bình "
        "của tất cả các đoạn kiểm tra.")
    T.p(
        "Đây chính là mô phỏng trung thực nhất cho tình huống triển khai thật, bởi "
        "khi ra quyết định thực tế, người ta chỉ có dữ liệu quá khứ. Về mặt lý "
        "thuyết, đây là cách tiếp cận của học tăng cường trong đó hành động được "
        "chọn dựa trên trạng thái quan sát được, điểm phí thưởng tích luỹ theo "
        "thời gian và chính sách được cập nhật liên tục [39]. Khác biệt là trong "
        "bài toán này không có phần thưởng ngoài môi trường thật: phần thưởng là "
        "chính lợi nhuận sau phí và trượt giá, do đó mọi phép đo đều phải tính trên "
        "cùng bộ quy tắc mà chiến lược thật sẽ gặp.")

    T.h2("2.5.2. Ngữ cảnh khởi động và cửa sổ trượt")
    T.p(
        "Khi triển khai phương pháp này, ba vấn đề kỹ thuật tinh vi đã xuất hiện và "
        "được giải quyết. Vấn đề thứ nhất là ngữ cảnh khởi động: chiến lược cắt "
        "đường trung bình động cần năm mươi phiên dữ liệu để tính được đường trung "
        "bình dài hạn, trong khi một đoạn kiểm tra ba mươi ngày chỉ chứa khoảng hai "
        "mươi mốt phiên giao dịch; trong số phiên đó chỉ báo luôn bằng không và chiến "
        "lược không bao giờ phát tín hiệu. Cách giải quyết là lấy phần đuôi của đoạn "
        "huấn luyện làm ngữ cảnh khởi động để tính chỉ báo, rồi loại bỏ hoàn toàn "
        "phần ngữ cảnh này khỏi tín hiệu thực thi và khỏi mô phỏng. Điều này không "
        "phải là cho xem trước tương lai, mà là nhìn lại quá khứ – đúng như cách mà "
        "chỉ báo của bar đầu tháng thực tế được tính từ các bar trước đó.")
    T.p(
        "Vấn đề thứ hai là cửa sổ huấn luyện phải trượt cùng cửa sổ kiểm tra và "
        "giữ độ dài cố định. Nếu cửa sổ huấn luyện luôn bắt đầu từ ngày đầu tiên "
        "của lịch sử, nó sẽ dài dần vô hạn, và tỷ lệ quá khớp chia lợi nhuận mười "
        "năm cho lợi nhuận một tháng sẽ cho ra một con số vô nghĩa. Vấn đề thứ ba là "
        "hai vế của tỷ lệ quá khớp phải cùng đơn vị, nên cả hai về đều được chuẩn "
        "hoá theo năm trước khi lấy tỷ số. Khi đó tỷ lệ quá khớp trả lời đúng câu "
        "hỏi: chiến lược có giữ được hiệu quả ngoài mẫu hay chỉ chạy được trên kỳ "
        "mà nó được tinh chỉnh.")

    T.h1("2.6. Trợ lý AI và cơ chế gọi công cụ")
    T.h2("2.6.1. Vì sao không huấn luyện lại mô hình")
    T.p(
        "Có ba lý do khiến kiến trúc dựa trên cơ chế gọi công cụ phù hợp hơn với "
        "bài toán này. Thứ nhất, trợ lý cần dữ liệu thời gian hiện tại, trong khi "
        "mô hình ngôn ngữ không thể biết giá cổ phiếu hôm nay. Thứ hai, cơ chế gọi "
        "công cụ mang lại khả năng truy vết: mỗi câu trả lời gắn với những lệnh "
        "gọi hàm cụ thể, có thể kiểm tra lại [4], [11]. Thứ ba, cơ chế này bảo đảm tính xác "
        "thực: mọi con số do phía máy chủ tính từ kho dữ liệu, còn mô hình ngôn ngữ "
        "chỉ đóng vai trò diễn giải.")

    T.h2("2.6.2. Ngân sách thời gian và cắt tỉa kết quả")
    T.p(
        "Một trợ lý hội thoại có thể gọi nhiều công cụ qua nhiều vòng lặp, và mỗi "
        "lần gọi dịch vụ ngôn ngữ đều tiêu tốn thời gian. Nếu không đặt trần, một "
        "sự cố ở nhà cung cấp có thể khiến một lượt trả lời kéo dài vượt hạn mà "
        "máy chủ cho phép. Đề tài vì vậy đặt hai tầng thời gian: một hạn mức tổng "
        "cho mọi lượt gọi ngôn ngữ trong một lượt trả lời, và một hạn mức phía máy "
        "chủ cao hơn một chút so với thời gian chờ phía trình duyệt, để thông báo "
        "của máy chủ luôn thắng và người dùng nhận được thông báo có hành động "
        "được thay vì một câu chung chung.")
    T.p(
        "Cùng lý do đó, kết quả trả về của công cụ được cắt tỉa trước khi gửi lên "
        "mô hình ngôn ngữ, bởi một khối dữ liệu lớn sẽ tốn nhiều token và đẩy "
        "yêu cầu về sát ngưỡng giới hạn của nhà cung cấp. Điều quan trọng là chỉ "
        "bản gửi đi bị cắt; bản lưu trong nhật ký công cụ và trả về giao diện vẫn "
        "giữ nguyên, nên không mất dữ liệu nào. Hai phần đầu và cuối được giữ lại "
        "vì cửa sổ đầu và cửa sổ cuối là hai thông tin người đọc quan tâm nhất.")

    T.h1("2.7. Ngăn chặn rò rỉ dữ liệu")
    T.p(
        "Rò rỉ dữ liệu là hiện tượng thông tin từ tập đánh giá lọt vào quá trình "
        "huấn luyện, khiến kết quả đánh giá trở nên vô nghĩa. Đề tài xây dựng ba "
        "lớp bảo vệ như Hình 2, mỗi biện pháp đều kèm theo một bài kiểm thử tương "
        "ứng để chứng minh rằng nó thực sự có tác dụng.")
    T.figure(os.path.join(FIG, "fig06_ba_lop_chong_ro_ri.png"),
              "Hình 2. Ba lớp bảo vệ chống rò rỉ dữ liệu", width_cm=16.0)


# =====================================================================
#  CHUONG 3
# =====================================================================
def build_chapter3():
    T.chapter("CHƯƠNG 3: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")

    T.h1("3.1. Mô tả hệ thống")
    T.p(
        "Hệ thống Stock Lakehouse AI là một nền tảng nghiên cứu tài chính bao gồm "
        "ba khối chức năng. Khối nền tảng dữ liệu thu thập dữ liệu giá lịch sử từ "
        "nhiều nhà cung cấp, kiểm soát chất lượng, tổ chức theo ba tầng và cung cấp "
        "khả năng truy vết. Khối bộ phân tích huấn luyện và đánh giá ba mô hình dự "
        "báo, mô phỏng hai chiến lược giao dịch và thực hiện phép kiểm định ngoài "
        "mẫu trên quy mô đa mã. Khối giao diện và trợ lý AI trình bày kết quả qua "
        "bảy trang web và cho phép tra cứu bằng ngôn ngữ tự nhiên.")
    T.p(
        "Hệ thống được thiết kế theo nguyên tắc nền tảng dữ liệu là nguồn sự thật "
        "duy nhất. Trình duyệt không tự tính toán bất cứ điều gì; nó chỉ hỏi máy chủ "
        "rồi vẽ lại kết quả. Nhờ vậy, một quy tắc nghiệp vụ chỉ cần sửa ở một nơi, "
        "và tình trạng biểu đồ mâu thuẫn với bảng số liệu không thể xảy ra.")

    T.h2("3.1.1. Thành phần chính của hệ thống")
    T.p("Đối với người dùng:")
    for x in ["Xem và lọc danh sách mã cổ phiếu cùng hồ sơ thống kê tổng quan.",
              "Tra cứu toàn bộ bảng phiên giao dịch theo khoảng thời gian tuỳ "
              "chọn, kèm biểu đồ so sánh nhiều mã trên cùng trục.",
              "Xem các chỉ báo kỹ thuật đường trung bình động, đường trung bình lũy "
              "thừa, chỉ số sức mạnh tương đối, chỉ báo phân kỳ và dải Bollinger.",
              "Huấn luyện mô hình, so sánh ba mô hình trên cùng tập hold-out và "
              "xem biểu đồ ba đường tách bạch: thực tế, dự báo và dự báo tương lai.",
              "Chạy phép mô phỏng chiến lược cho một mã cổ phiếu và so sánh với "
              "đường cơ sở mua và giữ trên cùng trục.",
              "Xem báo cáo kiểm định walk-forward đa mã theo phân phối, theo nhóm thị "
              "trường và theo từng mã.",
              "Tra cứu bằng ngôn ngữ tự nhiên qua trợ lý AI, xem lại lịch sử hội "
              "thoại và nhật ký các công cụ đã gọi.",
              "Theo dõi trạng thái bảy dịch vụ, số lượng bản ghi theo từng tầng và "
              "kết quả kiểm tra chất lượng dữ liệu."]:
        T.bullet(x, level=0)
    T.p("Đối với quản trị viên và vận hành:")
    for x in ["Kích hoạt chạy pipeline nạp và xử lý dữ liệu cho một danh sách mã.",
              "Theo dõi lịch sử chạy pipeline, số bản ghi đã xử lý và số lỗi phát "
              "sinh trên cơ sở dữ liệu quan hệ.",
              "Theo dõi lịch sử huấn luyện mô hình cùng các chỉ số đánh giá trên "
              "tập kiểm tra của từng lần chạy.",
              "Theo dõi lịch sử kiểm định chiến lược cùng tham số cấu hình của từng "
              "phép đo.",
              "Kiểm tra kết quả bảy lớp kiểm tra chất lượng dữ liệu và lịch sử "
              "các lần kiểm tra."]:
        T.bullet(x, level=0)

    T.h2("3.1.2. Luồng hoạt động chính")
    T.p("Luồng dự báo phiên kế tiếp, diễn ra tự động theo lịch:")
    for i, x in enumerate([
        "Bộ đếm thời gian kích hoạt tác vụ cuối phiên sau khi sàn giao dịch đóng "
        "cửa.",
        "Pipeline nạp dữ liệu ngày mới từ nhà cung cấp, chạy qua bộ lọc hợp lý và "
        "ghi bổ sung vào tầng Bronze kèm dấu vết nguồn.",
        "Tầng Silver làm sạch và chuẩn hoá, tầng Gold dựng lại đặc trưng.",
        "Hệ thống dự báo giá đóng cửa của phiên kế tiếp cho toàn bộ tập mã và "
        "ghi bản ghi dự báo vào cơ sở dữ liệu quan hệ.",
        "Khi phiên kế tiếp đóng cửa, hệ thống chấm điểm dự báo bằng giá đóng cửa "
        "thật đọc từ tầng Gold.",
        "Báo cáo độ chính xác được cập nhật và hiển thị trên giao diện.",
    ], 1):
        T.numbered(i, x)

    T.h2("3.1.3. Sơ đồ use case")
    T.figure(os.path.join(FIG, "fig03_use_case.png"),
              "Hình 3. Sơ đồ Use Case tổng quát của hệ thống", width_cm=16.0)

    T.h1("3.2. Kiến trúc hệ thống")
    T.h2("3.2.1. Kiến trúc phân tầng")
    T.p(
        "Kiến trúc hệ thống theo mô hình Client – Server, gồm ba tầng: tầng giao "
        "diện, tầng ứng dụng và tầng dữ liệu. Tầng giao diện xây dựng bằng React "
        "kết hợp TypeScript, TailwindCSS và TanStack Query, hiển thị bảy trang web. "
        "Tầng ứng dụng xây dựng bằng FastAPI trên Python 3.11, gồm lớp định tuyến, "
        "lớp nghiệp vụ và lớp truy cập kho dữ liệu. Tầng dữ liệu gồm kho dữ liệu "
        "Parquet trên MinIO và cơ sở dữ liệu metadata MySQL.")
    T.p(
        "Hệ thống giao tiếp với người dùng qua đường dẫn REST với định dạng trả về "
        "thống nhất gồm ba trường: trạng thái thành công, dữ liệu và thông báo. "
        "Định dạng này giúp phía giao diện chỉ cần một nhánh xử lý lỗi duy nhất, "
        "và cho phép máy chủ viết thông báo lỗi bằng tiếng Việt có ngữ cảnh thay "
        "vì câu lạnh lùng mặc định của thư viện HTTP.")
    T.p(
        "Đề tài cân nhắc sử dụng GraphQL cho các truy vấn phức tạp nhưng lựa chọn "
        "REST. Lý do là hệ thống có 71 đường dẫn với kiểu dữ liệu rất khác nhau – "
        "dữ liệu giá, chỉ báo, sàn giao dịch, báo cáo tài chính, kết quả dự báo, kết "
        "quả kiểm định – và mỗi loại có đặc thù riêng; GraphQL sẽ thêm một tầng "
        "trừu tượng mà không giải quyết vấn đề nào, trong khi REST kết hợp kiểu dữ "
        "liệu TypeScript đã đủ và dễ kiểm thử.")

    T.h2("3.2.2. Quản lý tải và tách tác vụ nặng")
    T.p(
        "Hệ thống phải vừa phục vụ các yêu cầu tương tác của người dùng, vừa chạy "
        "nền các tác vụ nặng như nạp dữ liệu, huấn luyện mô hình hay kiểm định đa "
        "mã. Đề tài giải quyết bài toán này bằng ba cơ chế.")
    T.bullet(
        "Cổng ưu tiên người dùng: một bộ giới hạn số yêu cầu đồng thời, trong đó "
        "tác vụ nền bị giới hạn chặt hơn và được đẩy ra sau hàng đợi của yêu cầu "
        "tương tác. Đo được khi thiếu cơ chế này, một yêu cầu đọc dữ liệu có thể "
        "mất tám mươi chín giây thay vì bốn phần mười giây.")
    T.bullet(
        "Tách việc nặng sang tiến trình con: các tác vụ tiêu tốn nhiều thời gian "
        "được thực hiện trong một tiến trình riêng thay vì chiếm chỗ của tiến trình "
        "chính. Điểm mấu chốt là phải có hai nhóm tiến trình riêng biệt, một cho "
        "tác vụ tương tác và một cho tác vụ nền, để tác vụ nền không được xếp trước "
        "yêu cầu của người dùng. Kết quả đo được: phép kiểm định walk-forward rút "
        "từ chín mươi sáu giây xuống còn khoảng hai giây.")
    T.bullet(
        "Giới hạn số tiến trình con theo bộ nhớ thực tế: số lượng tiến trình được "
        "tính toán từ bộ nhớ còn trống thật, kèm một khoảng dự phòng, vì trên môi "
        "trường không có tệp hoán đổi, các tiến trình vượt quá giới hạn sẽ bị hệ "
        "điều hành kết thúc giữa chừng. Nhóm tiến trình bị hỏng cũng được dựng lại "
        "với một lần thử lại.")

    T.h2("3.2.3. Bộ nhớ đệm và tối ưu truy vấn")
    T.p(
        "Một phép đo đáng chú ý cho thấy bộ nhớ đệm với dung lượng hai mươi bốn "
        "mục gây hiện tượng liên tục loại bỏ và nạp lại khi duyệt một danh sách gần "
        "một nghìn mã, khiến phép đo mất tám mươi mốt giây. Tăng dung lượng lên hai "
        "trăm năm mươi sáu mục kèm thời gian sống chín trăm mười lăm giây đã giải "
        "quyết vấn đề, với chi phí bộ nhớ khoảng ba megabyte cho mỗi mã.")
    T.p(
        "Ngoài bộ nhớ đệm, tối ưu tốc độ được thực hiện ở nhiều lớp: đọc dữ liệu "
        "theo cửa sổ thời gian thay vì quét toàn bộ lịch sử, ghi phân vùng song "
        "song, giữ bộ nhớ đệm ấm xuyên suốt một lượt chạy, đếm số đối tượng tầng "
        "trong một tiến trình con để không giữ khoá chung, và chia nhỏ các gói "
        "JavaScript gửi tới trình duyệt. Một điểm được ghi nhận là hiệu năng giảm "
        "khi MinIO đang bận; đề tài ghi nhận giới hạn này và đề xuất hướng khắc phục "
        "ở phần hướng phát triển.")

    T.h1("3.3. Thiết kế kho dữ liệu")
    T.h2("3.3.1. Nguyên tắc thiết kế và truy vết")
    T.p(
        "Thiết kế kho dữ liệu dựa trên ba nguyên tắc. Thứ nhất, tầng Bronze bất "
        "biến: mọi thay đổi đều được thực hiện bằng cách dựng lại, không sửa đè, "
        "nhờ đó có thể khôi phục lại đặc trưng khi thuật toán thay đổi. Thứ hai, mọi "
        "bản ghi bị loại đều được đếm và ghi lại chứ không bị loại bỏ âm thầm, nhờ đó "
        "luôn biết mình đã mất bao nhiêu dữ liệu. Thứ ba, tiền tố phân vùng phải "
        "kết thúc bằng dấu gạch chéo, một chi tiết nhỏ nhưng có hậu quả lớn: khi "
        "mã tìm kiếm khớp tiền tố mà không có dấu gạch chéo, mã ba mươi lẻ sẽ khớp "
        "cả các phân vùng mã ba trăm, mã ba trăm mười lăm, mã ba trăm hai mươi… "
        "Trong quá trình triển khai, lỗi này đã được phát hiện khi biểu đồ vẽ ra dữ "
        "liệu trộn của năm mươi mốt mã.")

    T.h2("3.3.2. Mô hình dữ liệu cơ sở dữ liệu quan hệ")
    T.p(
        "Cơ sở dữ liệu MySQL lưu toàn bộ siêu dữ liệu của hệ thống, trong khi dữ "
        "liệu giá lịch sử nằm hoàn toàn trong kho dữ liệu. Các bảng chính được mô "
        "tả tại Bảng 3, Bảng 4 và Bảng 5. Việc tách metadata ra khỏi dữ liệu giống "
        "đúng cấu trúc Lakehouse: dữ liệu lớn nằm ở nơi phù hợp với truy vấn cột, "
        "siêu dữ liệu nhỏ nằm ở nơi phù hợp với cập nhật và truy vấn theo chỉ mục.")

    T.table(
        ["Tên trường", "Kiểu dữ liệu", "Mô tả và ràng buộc"],
        [
            ["id", "Số nguyên, khóa chính", "Định danh tự tăng, hệ thống tự sinh"],
            ["username", "Chuỗi 64 ký tự, duy nhất", "Tên đăng nhập, bắt buộc, không trùng lặp"],
            ["email", "Chuỗi 120 ký tự, duy nhất", "Địa chỉ thư điện tử, bắt buộc, không trùng lặp"],
            ["password_hash", "Chuỗi 255 ký tự", "Băm mật khẩu bằng bcrypt, không lưu dạng rõ"],
            ["role", "Enum: admin, user", "Vai trò trong hệ thống, mặc định là user"],
            ["created_at", "Kiểu thời gian", "Thời điểm tạo tài khoản, hệ thống tự sinh"],
            ["updated_at", "Kiểu thời gian", "Thời điểm cập nhật gần nhất, hệ thống tự sinh"],
        ],
        "Bảng 3. Cấu trúc bảng dữ liệu người dùng trong cơ sở dữ liệu MySQL",
        widths=[3.8, 4.2, 8.0], size=12)

    T.table(
        ["Tên trường", "Kiểu dữ liệu", "Mô tả và ràng buộc"],
        [
            ["id", "Số nguyên, khóa chính", "Định danh tự tăng"],
            ["symbol", "Chuỗi 16 ký tự", "Mã cổ phiếu, bắt buộc"],
            ["model_name", "Enum: linear_regression, arima, lstm", "Tên mô hình được huấn luyện"],
            ["train_start, train_end", "Kiểu ngày", "Mốc thời gian đoạn huấn luyện, theo thứ tự thời gian"],
            ["validation_start, validation_end", "Kiểu ngày", "Mốc thời gian đoạn kiểm định"],
            ["test_start, test_end", "Kiểu ngày", "Mốc thời gian đoạn kiểm tra, chưa từng dùng để huấn luyện"],
            ["features", "Kiểu JSON", "Danh sách tên đặc trưng đầu vào"],
            ["parameters", "Kiểu JSON", "Tham số siêu tham số của mô hình"],
            ["mae, rmse, mape, directional_accuracy", "Số thực", "Bốn chỉ số đánh giá trên tập kiểm tra"],
            ["model_path", "Chuỗi 255 ký tự", "Đường dẫn tệp trí nhớ mô hình đã huấn luyện"],
        ],
        "Bảng 4. Cấu trúc bảng dữ liệu lịch sử huấn luyện mô hình",
        widths=[5.0, 4.0, 7.0], size=12)

    T.table(
        ["Tên trường", "Kiểu dữ liệu", "Mô tả và ràng buộc"],
        [
            ["id", "Số nguyên, khóa chính", "Định danh tự tăng"],
            ["symbol", "Chuỗi 16 ký tự", "Mã cổ phiếu, bắt buộc"],
            ["strategy", "Enum: ma_crossover, rsi_strategy", "Chiến lược được kiểm thử"],
            ["start_date, end_date", "Kiểu ngày", "Khoảng thời gian kiểm thử"],
            ["initial_capital, final_capital", "Số thực", "Vốn đầu và vốn cuối của phép mô phỏng"],
            ["total_return", "Số thực", "Tổng lợi nhuận tính bằng phần trăm"],
            ["win_rate", "Số thực", "Tỷ lệ giao dịch có lãi"],
            ["sharpe_ratio, maximum_drawdown", "Số thực", "Chỉ số rủi ro điều chỉnh và mức sụt giảm lớn nhất"],
            ["number_of_trades", "Số nguyên", "Tổng số giao dịch đã đóng"],
            ["profit_factor", "Số thực", "Tổng lãi chia cho tổng lỗ"],
            ["parameters", "Kiểu JSON", "Tham số cấu hình của chiến lược"],
        ],
        "Bảng 5. Cấu trúc bảng dữ liệu kết quả kiểm định chiến lược",
        widths=[5.0, 4.4, 6.6], size=12)

    T.h2("3.3.3. Luồng dữ liệu ba tầng")
    T.figure(os.path.join(FIG, "fig02_luong_du_lieu_3_tang.png"),
              "Hình 2. Luồng dữ liệu ba tầng theo kiến trúc Medallion", width_cm=16.0)

    T.h1("3.4. Thiết kế hệ thống dự báo")
    T.h2("3.4.1. Tập đặc trưng đầu vào")
    T.p(
        "Đặc trưng đầu vào được chia thành bốn nhóm: đặc trưng giá gồm tỷ suất "
        "sinh lợi, tỷ suất lợi kép và các biên độ; đặc trưng kỹ thuật gồm các "
        "đường trung bình động, chỉ số sức mạnh tương đối, chỉ báo phân kỳ và dải "
        "Bollinger; đặc trưng nâng cao gồm biên độ thật trung bình, chỉ số xu hướng "
        "trung bình và động lượng; và đặc trưng macro gồm tỷ giá, giá vàng, giá dầu "
        "kèm phân loại trạng thái thị trường. Bảng 6 liệt kê chi tiết.")

    T.table(
        ["Nhóm đặc trưng", "Nội dung", "Vai trò"],
        [
            ["Đặc trưng giá", "Tỷ suất sinh lợi, tỷ suất lợi kép, biên độ trong ngày, "
             "khoảng cách giá đóng cửa so với trung bình",
             "Mô tả trạng thái giá gần nhất trên nhiều thang đo"],
            ["Đặc trưng kỹ thuật", "Đường trung bình động 5, 10, 20, 50 phiên; đường "
             "trung bình lũy thừa 12, 26; chỉ số sức mạnh tương đối 14 phiên; chỉ báo "
             "phân kỳ; dải Bollinger",
             "Làm cơ sở cho hai chiến lược giao dịch và cung cấp tín hiệu cho mô hình"],
            ["Đặc trưng nâng cao", "Biên độ thật trung bình 14 phiên; chỉ số xu hướng "
             "trung bình; động lượng; mẫu hình nến; hồ sơ khối lượng",
             "Bổ sung thông tin về biến độ và cấu trúc thị trường"],
            ["Đặc trưng macro", "Tỷ giá USD/VND; giá vàng; giá dầu; phân loại trạng "
             "thái tăng hoặc giảm kết hợp biến độ cao hoặc thấp",
             "Đưa bối cảnh vĩ mô vào mô hình thay vì chỉ dựa trên giá nội tại"],
            ["Cột đáp án", "Giá đóng cửa phiên kế tiếp, tỷ suất sinh lợi phiên kế "
             "tiếp, hướng biến động phiên kế tiếp",
             "Được tạo bằng cách dịch chuỗi đúng một phiên, không dùng làm đầu vào"],
        ],
        "Bảng 6. Đặc trưng đầu vào của các mô hình dự báo", widths=[3.2, 6.4, 6.4],
        size=12)

    T.h2("3.4.2. Bốn bộ chỉ số đánh giá")
    T.p(
        "Đánh giá mô hình dự báo bằng bốn chỉ số bổ trợ nhau, được trình bày tại "
        "Bảng 7. Sai số tuyệt đối trung bình cho biết độ lớn của sai số nhưng dễ "
        "bị ảnh hưởng bởi giá trị đơn vị của mã; sai số phần trăm tuyệt đối trung "
        "bình khắc phục nhược điểm đó bằng cách chuẩn hoá theo giá thực tế. Sai số "
        "bình phương trung bình căn bậc hai phạt nặng các sai số lớn nên nhạy cảm hơn. "
        "Tỷ lệ đúng hướng đo khả năng dự đoán chiều biến động, và là chỉ số phản "
        "ánh giá trị thực tế nhất đối với người giao dịch.")

    T.table(
        ["Chỉ số", "Ý nghĩa", "Đặc điểm", "Cách dùng"],
        [
            ["Sai số tuyệt đối trung bình", "Trung bình giá trị tuyệt đối của sai số",
             "Đơn vị phụ thuộc giá của mã", "So sánh các mô hình trên cùng một mã"],
            ["Sai số bình phương trung bình căn bậc hai",
             "Căn bậc hai của trung bình bình phương sai số",
             "Phạt nặng sai số lớn", "Đánh giá xu hướng ổn định của dự báo"],
            ["Sai số phần trăm tuyệt đối trung bình",
             "Trung bình sai số tuyệt đối chia cho giá thực tế",
             "Độc lập đơn vị tiền tệ", "So sánh giữa các mã có giá khác nhau"],
            ["Tỷ lệ đúng hướng", "Phần trăm số phiên dự đoán đúng chiều biến động",
             "Phải so với phiên liền trước", "Đánh giá khả năng dự đoán chiều đi thị trường"],
        ],
        "Bảng 7. Bốn bộ chỉ số đánh giá kết quả dự báo", widths=[4.2, 4.6, 3.4, 3.8],
        size=12)

    T.h2("3.4.3. Đăng ký mô hình và dự báo phiên kế tiếp")
    T.p(
        "Sổ đăng ký mô hình lưu trên đĩa theo cấu trúc thư mục cho từng mã, mỗi mô "
        "hình gồm tệp siêu dữ liệu tham số và chỉ số, tệp lịch sử các lần huấn "
        "luyện, tệp trí nhớ mô hình, tệp bộ chuẩn hoá và tệp dự báo dạng Parquet. "
        "Cơ chế này hoạt động được cả khi cơ sở dữ liệu quan hệ không khả dụng, đảm "
        "bảo khả năng phục hồi.")
    T.p(
        "Điểm đáng lưu ý là dự báo phiên kế tiếp được sinh bởi đúng một hàm dùng "
        "chung cho cả bảng điều khiển và bảng dự báo, không huấn luyện lại mô hình mà "
        "chỉ dùng mô hình đã có sẵn trên đĩa. Khi một mã chưa có mô hình, hệ thống "
        "báo là không có chứ không dựng một con số thay thế. Nhờ vậy, mọi bản ghi "
        "dự báo trong cơ sở dữ liệu đều có thể truy vết tới đúng mô hình đã sinh ra nó.")

    T.h1("3.5. Thiết kế khung kiểm thử chiến lược")
    T.h2("3.5.1. Cấu trúc và nguyên tắc thực thi")
    T.p(
        "Khung kiểm thử gồm bốn thành phần: lớp chiến lược định nghĩa giao diện chung "
        "mà mọi chiến lược phải tuân theo; bộ mô phỏng khớp lệnh theo từng phiên và "
        "cập nhật danh mục; bộ tính toán chỉ số; và lớp danh mục chỉ cho phép mua và "
        "giữ một vị thế. Mọi chiến lược đều sinh tín hiệu từ dữ liệu đóng cửa của "
        "bar hiện tại, và bộ mô phỏng khớp tín hiệu đó ở bar kế tiếp tại giá mở "
        "cửa, với phương án thay thế dùng giá đóng cửa nếu giá mở cửa không có.")
    T.p(
        "Hai chiến lược mẫu được cài đặt là giao cắt đường trung bình động, với "
        "mua khi đường ngắn hạn cắt lên đường dài hạn và bán khi cắt xuống; và chiến "
        "lược chỉ số sức mạnh tương đối, với mua khi chỉ số dưới ngưỡng quá bán và "
        "bán khi vượt ngưỡng quá mua.")

    T.h2("3.5.2. Công thức tính chỉ số")
    T.table(
        ["Chỉ số", "Công thức", "Ý nghĩa"],
        [
            ["Tổng lợi nhuận", "(Vốn cuối − Vốn đầu) / Vốn đầu",
             "Mức sinh lời tổng thể của phép mô phỏng"],
            ["Hệ số Sharpe", "Lợi nhuận trung bình / Độ lệch chuẩn lợi nhuận",
             "Lợi nhuận đạt được trên mỗi đơn vị rủi ro"],
            ["Sụt giảm lớn nhất", "min (Giá trị tài khoản / Đỉnh tích luỹ − 1)",
             "Mức lỗ lớn nhất trong toàn bộ chu kỳ"],
            ["Tỷ lệ thắng", "Số giao dịch lãi / Tổng số giao dịch",
             "Phần trăm giao dịch sinh lời"],
            ["Hệ số lợi nhuận", "Tổng lãi / Tổng lỗ",
             "So sánh quy mô lãi với quy mô lỗ"],
        ],
        "Bảng 8. Công thức tính năm chỉ số đánh giá chiến lược",
        widths=[3.6, 6.0, 6.4], size=12)

    T.h2("3.5.3. Kiểm định walk-forward đa mã")
    T.p(
        "Một phép kiểm định trên một mã cổ phiếu chỉ là phép minh hoạ, không phải "
        "bằng chứng khoa học, bởi phần lớn lợi nhuận đo được có thể đến từ việc cổ "
        "phiếu đó tăng chứ không phải từ việc chiến lược đúng. Đề tài vì vậy xây "
        "dựng tầng đo đa mã với lấy mẫu phân tầng theo nhóm thị trường, để không nhóm "
        "thị trường nào chiếm ưu thế trong mẫu.")
    T.p(
        "Kết quả phép đo được ghi vào tệp báo cáo, và đường dẫn API chỉ đọc tệp "
        "đó. Lý do là phép đo này mất khoảng hai phút, và tính lại mỗi lần mở trang "
        "web sẽ gây thời gian chờ quá hạn. Khi tệp báo cáo chưa có, đường dẫn trả về "
        "thông báo rõ ràng cùng lệnh cần chạy, thay vì trả về số liệu giả.")

    T.h1("3.6. Thiết kế trợ lý AI")
    T.p(
        "Trợ lý AI được thiết kế quanh một danh mục mười bảy công cụ, chia thành bốn "
        "nhóm theo loại dữ liệu, cùng bốn công cụ mô tả trạng thái của chính hệ "
        "thống. Bảng 9 liệt kê đầy đủ. Mỗi công cụ được mô tả bằng lược đồ hàm "
        "bao gồm tên, tham số và kiểu trả về, để mô hình ngôn ngữ biết chính xác "
        "cách gọi.")

    T.table(
        ["Nhóm", "Công cụ", "Chức năng"],
        [
            ["Dữ liệu thị trường", "Truy vấn dữ liệu cổ phiếu; Tóm tắt thị trường; "
             "Chỉ số thị trường; Sổ lệnh",
             "Lấy chuỗi giá, thống kê tổng quan, chỉ số chứng khoán phổ biến và "
             "sổ lệnh tức thời"],
            ["Chỉ báo kỹ thuật", "Tính chỉ báo",
             "Tính đường trung bình động, đường trung bình lũy thừa, chỉ số sức mạnh "
             "tương đối, chỉ báo phân kỳ và dải Bollinger trên một mã bất kỳ"],
            ["Dự báo và kiểm thử", "Dự báo cổ phiếu; So sánh mô hình; Chạy kiểm thử "
             "chiến lược; Chạy kiểm định walk-forward",
             "Sinh dự báo, so sánh ba mô hình trên cùng tập kiểm tra, mô phỏng "
             "chiến lược và chạy kiểm định ngoài mẫu ngay trong hội thoại"],
            ["Báo cáo tài chính", "Chỉ số tài chính cơ bản; Báo cáo kết quả kinh "
             "doanh; Báo cáo tình hình tài chính; Báo cáo lưu chuyển tiền tệ",
             "Truy xuất số liệu tài chính cơ bản của mã cổ phiếu Việt Nam"],
            ["Hệ thống", "Thông tin mã; Mô hình đã huấn luyện; Kiến trúc hệ thống; "
             "Thống kê lưu trữ",
             "Trả lời câu hỏi về chính hệ thống: có những mã nào, đã huấn luyện mô "
             "hình nào, kiến trúc ra sao, dung lượng lưu trữ thế nào"],
        ],
        "Bảng 9. Danh mục 17 công cụ của trợ lý AI", widths=[3.0, 5.6, 7.4],
        size=12)

    T.p(
        "Khi hết khoá API của nhà cung cấp, trợ lý chuyển sang bộ định tuyến dựa "
        "trên từ khoá xử lý trực tiếp. Điều này giúp hệ thống vẫn hoạt động để "
        "demo trước giám khảo, một yêu cầu thực tế quan trọng với một đồ án.")
    T.figure(os.path.join(FIG, "fig12_luu_do_ai_agent.png"),
              "Hình 5. Luồng xử lý của trợ lý AI từ câu hỏi đến số liệu truy vết được",
              width_cm=16.0)

    T.h1("3.7. Thiết kế giao diện người dùng")
    T.p(
        "Giao diện gồm bảy trang, mỗi trang phục vụ một nhóm nhu cầu: trang tổng "
        "quan, trang dữ liệu thị trường, trang phân tích kỹ thuật, trang huấn luyện "
        "và so sánh mô hình, trang đánh giá chiến lược, trang trợ lý AI và trang "
        "trạng thái hệ thống.")
    T.p(
        "Quản lý dữ liệu từ máy chủ do TanStack Query đảm nhiệm thay vì một thư viện "
        "quản lý trạng thái toàn cục thông thường. Lý do là nhu cầu thực tế của bài "
        "toán này là quản lý trạng thái tải dữ liệu, không phải trạng thái giao diện: "
        "bộ thư viện chuyên biệt cung cấp sẵn khoá định danh cache theo mã cổ "
        "phiếu, bốn trạng thái tải, thành công, lỗi và dữ liệu, cơ chế thử lại một "
        "lần, vô hiệu hoá cache khi huấn luyện xong, và tự động bỏ qua các yêu cầu "
        "trùng lặp.")
    T.p(
        "Chi tiết đáng lưu ý là khoá định danh cache phải chứa mã cổ phiếu. Nếu "
        "khoá chỉ chứa tên tác vụ thì khi đổi mã, thư viện sẽ trả về cache của mã cũ "
        "và không bao giờ tải lại. Lỗi biểu đồ không đổi khi đổi mã có nguyên nhân "
        "chính xác là thiếu mã cổ phiếu trong khoá, và cách sửa đúng bản chất là bổ "
        "sung mã vào khoá chứ không phải vá triệu chứng.")
    T.p(
        "Giao diện còn phân biệt rõ ba trường hợp lỗi: hết thời gian chờ, mất kết "
        "nối và lỗi máy chủ, với thông báo tương ứng. Biểu đồ dự báo vẽ ba đường "
        "tách bạch là giá thực tế, giá dự báo trên tập kiểm tra và giá dự báo tương "
        "lai; việc vẽ chung một đường liên tục giữa dữ liệu đã xảy ra và dự báo "
        "tương lai sẽ là một tuyên bố không có cơ sở.")
    T.p(
        "Toàn bộ giao diện được thiết kế theo các nguyên tắc khả năng tiếp cận của "
        "W3C, bao gồm đủ tương phản màu, hỗ trợ điều hướng bằng bàn phím và thông "
        "báo cho trình đọc màn hình, để giao diện dùng được với người khiếm thị và "
        "để việc kiểm tra tự động không trở thành gánh nặng [44]. Về mặt kiến trúc, "
        "giao diện được chia thành các thành phần dùng chung để tránh lặp lại logic "
        "hiển thị, và mọi quyết định về ranh giới giữa tầng giao diện với tầng "
        "nghiệp vụ đều dựa trên nguyên tắc chung của các hệ thống dữ liệu lớn: "
        "giao diện chỉ biểu diễn, quyết định thuộc về tầng nghiệp vụ [27].")

    T.h1("3.8. Tổng hợp các quyết định thiết kế")
    T.p(
        "Bảng 10 tổng hợp các quyết định thiết kế trọng yếu, lý do lựa chọn và "
        "bằng chứng đo được kèm theo. Điểm chung của các quyết định này là không "
        "quyết định nào được biện minh bằng “vì thông thường người ta làm vậy”; "
        "mỗi quyết định đều gắn với một số đo cụ thể.")

    T.table(
        ["#", "Quyết định", "Lý do", "Bằng chứng"],
        [
            ["1", "Không xáo trộn chuỗi thời gian", "Xáo trộn là cho xem đáp án rồi "
             "đi thi", "Hàm chia tập chỉ cắt theo chỉ số trên khung đã sắp xếp"],
            ["2", "Thực thi ở bar kế tiếp", "Không được biết giá ngày mai lúc quyết "
             "định hôm nay", "Dịch tín hiệu đúng một bước trước khi mô phỏng"],
            ["3", "Ngữ cảnh khởi động cho kiểm định", "Cần năm mươi phiên để tính "
             "trung bình mà cửa sổ kiểm tra chỉ có hai mươi mốt phiên",
             "Số giao dịch tăng từ không lên bốn mươi mốt; số cửa sổ lỗi giảm từ mười "
             "bảy xuống không"],
            ["4", "Cửa sổ huấn luyện cố định và chuẩn hoá theo năm",
             "So sánh sáu tháng với một tháng thì tỷ lệ vô nghĩa",
             "Tỷ lệ quá khớp giảm từ bảy trăm chín mươi xuống bốn"],
            ["5", "LSTM dự đoán tỷ lệ thay vì mức giá",
             "Dạy trên giá hai mươi sáu đến một trăm chín mươi sáu rồi hỏi giá ba "
             "trăm bốn mươi lăm thì mạng không dám đoán",
             "Sai số tuyệt đối giảm từ năm mươi phẩm bốn tám xuống bốn phẩm hai mươi tư"],
            ["6", "Tách riêng hàm hiệu chỉnh và hàm áp dụng bộ chuẩn hoá",
             "Tính lại bộ chuẩn hoá trên tập kiểm định là để tập kiểm định thấm vào "
             "quá trình huấn luyện", "Hai hàm riêng biệt với kiểm thử hồi quy"],
            ["7", "Đánh giá đúng hướng so với phiên liền trước",
             "Tăng hay giảm phải so với hôm qua, không phải so với chính nó",
             "Tỷ lệ đúng hướng tăng từ không lên năm mươi phẩy bảy chín phần trăm"],
            ["8", "Trừ phí mua trong lãi lỗ", "Tổng lãi phải bằng vốn cuối trừ vốn "
             "đầu", "Chênh lệch một trăm hai mươi phẩm ba mươi hai được khớp tuyệt đối"],
            ["9", "Dung sai khi so số dư tiền mặt", "Sai số cộng của số thực đủ để chặn "
             "nhầm lệnh hợp lệ", "Số giao dịch tăng từ một lên hai mươi chín"],
            ["10", "Tiền tố phân vùng kết thúc bằng dấu gạch chéo",
             "Mã ba mươi lẻ khớp mã ba trăm và mã ba trăm mười lăm",
             "Năm ngàn tám trăm mốt phân vùng bị đọc nhầm giảm xuống một"],
            ["11", "Không có dữ liệu giả ở bất kỳ đâu",
             "Giá trị nghiên cứu của đồ án phụ thuộc vào dữ liệu thật",
             "Lỗi không tìm thấy dữ liệu thay cho đường dẫn dự phòng; quét mã nguồn "
             "không còn chỗ sinh dữ liệu ngẫu nhiên"],
            ["12", "Đếm bản ghi bị loại thay vì loại âm thầm",
             "Không biết mình đã mất dữ liệu hay chưa", "Tệp báo cáo chất lượng riêng "
             "cho từng mã"],
            ["13", "Tách việc nặng sang tiến trình con, có hai nhóm riêng",
             "Tác vụ nền không được xếp trước yêu cầu của người dùng",
             "Phép kiểm định rút từ chín mươi sáu giây xuống khoảng hai giây"],
            ["14", "Bộ nhớ đệm dung lượng lớn kèm thời gian sống",
             "Bộ nhớ đệm nhỏ gây liên tục loại bỏ và nạp lại khi duyệt gần một nghìn mã",
             "Phép đo rút từ tám mươi mốt giây xuống mức chấp nhận được"],
            ["15", "Ngân sách thời gian cho mô hình ngôn ngữ",
             "Bốn vòng lặp mỗi vòng ba mươi lăm giây vượt hạn bảy mươi lăm giây",
             "Hạn mức tổng bốn mươi lăm giây cho mọi lượt gọi"],
            ["16", "Báo cáo kết quả bất lợi một cách trung thực",
             "Giấu kết quả xấu làm suy yếu toàn bộ giá trị nghiên cứu của đồ án",
             "Báo cáo đa mã công bố nguyên văn kết luận chiến lược không vượt được "
             "đường cơ sở"],
        ],
        "Bảng 10. Các quyết định thiết kế trọng yếu và bằng chứng kèm theo",
        widths=[0.9, 3.9, 5.3, 5.9], size=12)
