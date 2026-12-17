"""Tài liệu công khai của Anchor. Tên chủ đề dùng chung khi tra trực tiếp và tìm theo nghĩa."""

# Mỗi mục gồm các cách gọi tương đương và đoạn hướng dẫn. Không đưa số liệu đang thay đổi
# vào đây. Trạng thái hôm nay phải lấy từ công cụ, lịch sử mô phỏng từ lượt đã kiểm tra.
TOPICS = {
    "coverage": (
        ("thiếu dữ liệu", "thiếu giá", "thiếu mã", "không đủ mã", "không đủ dữ liệu", "không có giá",
         "độ phủ", "khuyết dữ liệu", "chưa đủ mã", "không đủ giá"),
        "Danh sách theo dõi có thể lớn hơn số mã có giá trong một ngày. Mỗi sàn có lịch nghỉ riêng. "
        "Một mã cũng có thể chưa niêm yết, tạm ngừng giao dịch hoặc nguồn gửi dữ liệu muộn. "
        "Cần kiểm tra lịch sàn, mã và ngày cụ thể trước khi kết luận. Điền lại giá cũ như giá thật sẽ làm sai kết quả."),
    "quality": (
        ("data quality", "chất lượng dữ liệu", "bản ghi trùng", "dữ liệu trùng", "quality gate"),
        "Dữ liệu trùng có thể làm một phiên bị tính hai lần. Khi kiểm tra, cần đối chiếu mã, ngày giao dịch, "
        "giá và khối lượng, đồng thời kiểm tra phiên bị thiếu. Một lần tải thành công chưa chứng minh dữ liệu đầy đủ."),
    "airflow": (
        ("airflow", "dag", "lập lịch", "điều phối tác vụ"),
        "Airflow lập lịch và theo dõi các tác vụ. Trong Anchor, sơ đồ DAG quy định việc nào cần chạy trước, "
        "ví dụ phải có giá đầu vào trước khi tính chỉ báo. Khi một bước lỗi, có thể xem nhật ký của chính bước đó."),
    "minio": (
        ("minio", "object storage", "bucket"),
        "MinIO lưu tệp dưới dạng đối tượng trong các vùng chứa gọi là bucket. Anchor dùng nó để lưu trữ dữ liệu "
        "của Lakehouse. Ví dụ, tệp nguồn và tệp đã làm sạch có thể được đọc lại để đối chiếu khi phát hiện sai lệch."),
    "etl": (
        ("etl", "pipeline dữ liệu", "luồng dữ liệu", "quy trình xử lý dữ liệu"),
        "ETL gồm lấy dữ liệu, biến đổi và nạp vào nơi phục vụ tra cứu. Anchor giữ cả bản nguồn trước khi chuẩn hóa. "
        "Ví dụ, giá từ nhà cung cấp được chuẩn hóa theo mã và phiên, sau đó dùng để tính chỉ báo."),
    "api": (
        ("fastapi", "rest api", "react", "frontend", "backend"),
        "React hiển thị giao diện. Khi bạn yêu cầu xem giá, trình duyệt gửi yêu cầu đến API của FastAPI. "
        "Backend kiểm tra tham số, gọi dịch vụ dữ liệu rồi trả kết quả để React cập nhật màn hình."),
    "docker": (
        ("docker", "container"),
        "Docker đóng gói dịch vụ và các thư viện cần thiết vào môi trường riêng. Docker Compose giúp khởi động "
        "nhiều dịch vụ liên quan như MySQL, MinIO và Airflow với cùng cấu hình."),
    "rag": (
        ("rag", "hybrid search", "truy xuất tăng cường", "tìm kiếm kết hợp"),
        "RAG giúp trợ lý tìm tài liệu liên quan trước khi viết câu trả lời. Anchor kết hợp tìm từ khóa và tìm "
        "theo nghĩa để tra hướng dẫn. Giá, chỉ báo và kết quả mô phỏng cần công cụ dữ liệu riêng. "
        "Tìm thấy một tài liệu chưa bảo đảm nội dung đó trả lời đúng câu hỏi."),
    "embedding": (
        ("embedding", "vector", "e5", "tìm kiếm ngữ nghĩa"),
        "Embedding biến văn bản thành một dãy số gọi là vector. Hai câu gần nghĩa thường có vector gần nhau, "
        "giúp tìm hướng dẫn dù bạn dùng từ khác. Độ gần không cho biết giá nào là thật hay mã nào chính xác."),
    "function": (
        ("function calling", "tool calling", "gọi công cụ", "gọi hàm"),
        "Function calling cho phép mô hình đề xuất một công cụ và các tham số. Ví dụ, để tra giá theo ngày, "
        "backend kiểm tra mã và ngày rồi gọi hàm đã đăng ký. Mô hình không tự ghi giá vào kho."),
    "memory": (
        ("conversation memory", "bộ nhớ hội thoại", "ghi nhớ hội thoại", "nhớ ngữ cảnh"),
        "Anchor đọc tối đa bốn lượt gần nhất trong cuộc trò chuyện. Khi đổi chiến lược, trợ lý có thể dùng lại "
        "mã và vốn từ lần mô phỏng đã xác minh. Nếu đổi sang mã dùng đồng tiền khác, bạn cần nhập vốn mới."),
    "leakage": (
        ("data leakage", "rò rỉ dữ liệu", "nhìn trước", "look ahead", "dữ liệu tương lai"),
        "Khi huấn luyện trên dữ liệu lịch sử, giá ngày mai có thể là đáp án để mô hình học. "
        "Rò rỉ dữ liệu xảy ra khi dùng thông tin tương lai làm đầu vào mà tại thời điểm dự báo chưa thể biết. "
        "Ví dụ, dùng giá đóng cửa ngày mai để đoán chính giá đó. Cần chia tập theo thời gian, chỉ học từ dữ liệu "
        "đã có tại từng mốc và đối chiếu với dự báo lưu trước phiên."),
    "baseline": (
        ("baseline", "giữ nguyên giá", "mốc so sánh", "mô hình ngây thơ", "mai bằng hôm nay"),
        "Mốc đơn giản là dùng giá đóng cửa hiện tại làm dự báo cho phiên kế tiếp. Nếu mô hình có MAE lớn hơn "
        "trên đúng các phiên đó, mô hình chưa cải thiện sai số trung bình. Cần kiểm tra thêm giai đoạn khác "
        "và tách riêng từng kỳ hạn. Mốc dự báo này khác với chiến lược mua và giữ trong mô phỏng."),
    "lstm": (
        ("lstm", "mạng hồi tiếp", "mạng nơ ron hồi quy"),
        "LSTM là mạng nơ-ron học từ chuỗi có thứ tự thời gian. Nó có cơ chế chọn thông tin cần ghi nhớ hoặc bỏ qua "
        "từ các phiên trước. Giá dự báo vẫn có sai số. Hãy so với cách giữ nguyên giá trên cùng tập kiểm tra."),
    "arima": (
        ("arima", "hồi quy tuyến tính", "linear regression"),
        "ARIMA dùng các giá trị quá khứ và sai số trước đó của chuỗi, có thể lấy sai phân để xử lý xu hướng. "
        "Hồi quy tuyến tính dự báo bằng tổng có trọng số của các đặc trưng đầu vào. Muốn chọn giữa hai cách, "
        "hãy so sai số trên cùng mã, kỳ hạn và các phiên chưa dùng để học."),
    "liquidity": (
        ("thanh khoản", "liquidity"),
        "Thanh khoản cho biết bạn có thể mua hoặc bán nhanh đến đâu mà ít làm giá thay đổi. "
        "Khối lượng giao dịch là một dấu hiệu. Chênh lệch giữa giá mua và giá bán cũng quan trọng."),
    "returns": (
        ("tỷ suất sinh lời", "lợi suất", "tỷ suất lợi nhuận"),
        "Tỷ suất sinh lời đo mức thay đổi so với số vốn ban đầu. Từ 100 lên 115 là lãi 15% cả kỳ. "
        "Nếu kỳ đó kéo dài nhiều năm, 15% là mức của toàn giai đoạn."),
}
