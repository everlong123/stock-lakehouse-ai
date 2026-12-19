# Mục 1 — Tổng quan kiến trúc cho người mới

> Bộ tài liệu này dùng để học và luyện phản biện về kiến trúc hệ thống Anchor. Nội dung bám theo trạng thái được mô tả trong `docs/architecture.md`, `docs/BAN_DO_MA_NGUON.md`, `docs/LY_DO_KIENTRUC.md` và `docs/tech_stack_matrix.md`.
>
> **Phạm vi hiện tại:** dữ liệu giá được xử lý theo lô cuối ngày qua Airflow, đi qua Bronze → Silver → Gold; Parquet được lưu trên MinIO; MySQL lưu metadata và các bản ghi nghiệp vụ; FastAPI phục vụ API cho React; ML tạo dự báo và backtest; AI Agent gọi các công cụ backend. Kafka, Iceberg và streaming WebSocket là các thành phần đã gỡ khỏi triển khai hiện tại.

## 1. Bộ file

| File | Cụm kiến thức | Thành phần chính | Kết quả cần đạt |
|---|---|---|---|
| `01_kien_truc_end_to_end.md` | Bức tranh toàn hệ thống và hai luồng chính | Cả hệ thống | Kể được dữ liệu đi từ nguồn đến màn hình, phân biệt luồng chuẩn bị dữ liệu với luồng phục vụ người dùng. |
| `02_frontend_backend.md` | Từ thao tác trên web đến xử lý Python | React, FastAPI | Lần theo được một request từ React qua router, endpoint, schema, service và dữ liệu trả về. |
| `03_lakehouse_storage.md` | Lưu trữ, làm sạch và truy vết dữ liệu | MySQL, MinIO, Parquet | Giải thích đúng vì sao dữ liệu giá dùng Bronze/Silver/Gold và vì sao không dồn mọi thứ vào một database duy nhất. |
| `04_airflow_ml.md` | Lịch chạy, dự báo và đánh giá | Airflow, Machine Learning | Phân biệt orchestration với logic nghiệp vụ; hiểu train, predict, scoring, backtest và các rủi ro leakage. |
| `05_ai_agent_phan_bien.md` | Agent, tool calling và câu hỏi gài | AI Agent + tích hợp các khối | Giải thích Agent như lớp điều phối có kiểm chứng, không nhầm câu trả lời ngôn ngữ với nguồn dữ liệu sự thật. |

Mỗi file kiến thức sẽ tuân thủ cùng một cấu trúc:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ ASCII/Mermaid cùng các bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm, chỉ dùng đường dẫn đã được đối chiếu.
4. Tư duy thiết kế và trade-off, bao gồm khi nào lựa chọn đó không còn phù hợp.
5. Điểm gãy và câu hỏi phản biện, kèm câu trả lời ngắn.
6. Quiz tự kiểm tra 12–15 câu; mỗi câu có đáp án, giải thích đúng và lý do các lựa chọn khác sai.

## 2. Ma trận phân vai tám thành phần

| Thành phần | Vai trò chính | Dữ liệu vào | Kết quả tạo/đọc | Không nên gán nhầm |
|---|---|---|---|---|
| **Frontend React** | Nhận thao tác, gọi API, quản lý trạng thái truy vấn và hiển thị bảng/biểu đồ | Lựa chọn của người dùng và response từ FastAPI | Màn hình, biểu đồ, trạng thái tải/lỗi | Không trực tiếp truy cập MySQL hoặc MinIO; không phải nơi quyết định tính đúng của dữ liệu. |
| **Backend FastAPI** | Cổng API và lớp điều phối nghiệp vụ | HTTP request từ React, dữ liệu từ kho/DB, yêu cầu Agent | JSON/API response, stream chat, lệnh chạy nghiệp vụ | Không đồng nghĩa với toàn bộ pipeline; endpoint nên gọi service thay vì chứa toàn bộ logic. |
| **MySQL** | Lưu metadata và bản ghi nghiệp vụ có cấu trúc | Lịch sử pipeline/model/backtest, dự báo, hội thoại | Có thể truy vấn trạng thái, dự báo đã lưu và lịch sử chat | Không phải kho chính cho các file OHLCV/feature lớn của lakehouse trong thiết kế hiện tại. |
| **MinIO** | Object storage tương thích S3 cho các file lakehouse | Các file Parquet và manifest theo phiên bản | Bronze, Silver, Gold và dữ liệu có thể đọc lại theo `data_version` | Không tự cung cấp giao dịch ACID chung với MySQL hay snapshot nguyên tử toàn bộ mã. |
| **Parquet** | Định dạng file dạng cột cho dữ liệu phân tích | DataFrame sau ingest/transform | File phân vùng có thể đọc chọn cột/khoảng dữ liệu | Không phải database server và không tự giải quyết catalog, concurrency hay nghiệp vụ. |
| **Airflow** | Lập lịch, biểu diễn phụ thuộc, retry, log và trạng thái task | DAG `lakehouse_daily` và các tham số chạy | Các task EOD, forecast, quality gate, walk-forward theo điều kiện | Không thay thế code xử lý dữ liệu; Airflow chỉ điều phối các chương trình/tác vụ. |
| **Machine Learning** | Tạo và đánh giá dự báo từ dữ liệu lịch sử đã chuẩn hóa | Gold, feature/target, model đã train và các cửa sổ thời gian | Dự báo, metric, model run, kết quả backtest/walk-forward | Sai số dự báo không tự chứng minh chiến lược sinh lời; phải so baseline và xét chi phí. |
| **AI Agent** | Hiểu câu hỏi, chọn tool, lấy bằng chứng và diễn đạt câu trả lời | Câu hỏi, ngữ cảnh hội thoại, tool registry và dữ liệu backend | Tool result, câu trả lời, lịch sử/feedback | Không phải nguồn sự thật độc lập; LLM không được tự bịa giá thay cho tool dữ liệu. |

## 3. Hai câu trả lời cốt lõi

### 3.1. Hệ thống giải quyết bài toán gì?

Hệ thống biến dữ liệu giá cổ phiếu từ nhiều nguồn thành một chuỗi có thể **lưu lại, làm sạch, kiểm tra, phân tích và dùng để dự báo**. Người dùng có thể xem dữ liệu và biểu đồ trên React, gọi các chức năng phân tích/backtest qua FastAPI, xem các dự báo đã công bố và hỏi AI Agent bằng ngôn ngữ tự nhiên.

Điểm quan trọng không phải chỉ là “dự đoán giá ngày mai”, mà là bảo đảm có thể trả lời các câu hỏi kiểm chứng:

- Giá này đến từ nguồn nào và thuộc phiên nào?
- Dữ liệu đã qua bước làm sạch và kiểm tra nào?
- Dự báo được tạo từ phiên bản Gold và model nào?
- Khi có giá thực tế, dự báo được chấm như thế nào?
- Kết quả hiển thị trên web đang là trạng thái hệ thống hay chỉ là câu trả lời diễn giải?

Luồng tóm tắt:

```text
Nguồn giá
   → Airflow / tác vụ Python
   → Bronze (bản ghi theo nguồn)
   → Silver (chuẩn hóa và kiểm tra)
   → Gold (feature và phiên bản dữ liệu)
   → ML / backtest / quality gate
   → MySQL lưu bản công bố, metadata và lịch sử
   → FastAPI
   → React hoặc AI Agent
```

### 3.2. Tại sao không dùng một database duy nhất?

Vì hai nhóm dữ liệu có tính chất khác nhau:

- **Parquet trên MinIO** phù hợp với dữ liệu chuỗi giá và feature dạng bảng lớn: có thể lưu theo phân vùng, đọc theo cột/khoảng thời gian, giữ các tầng Bronze/Silver/Gold và dựng lại feature từ dữ liệu đã chuẩn hóa.
- **MySQL** phù hợp với bản ghi nghiệp vụ nhỏ, có quan hệ và cần truy vấn cập nhật rõ ràng: `pipeline_runs`, `model_runs`, `backtest_runs`, `predictions`, `agent_conversations` và metadata liên quan.

Dùng một MySQL duy nhất **vẫn có thể làm được ở quy mô nhỏ**, nhưng sẽ làm trộn hai mục đích: kho file phân tích với lịch sử nghiệp vụ. Thiết kế hiện tại đổi sự đơn giản của một database duy nhất lấy khả năng truy vết theo tầng, lưu file phân tích và tách vòng đời dữ liệu. Đổi lại, hệ thống phải tự quản lý manifest/version và **không có giao dịch ACID chung giữa MinIO và MySQL**.

Câu trả lời phản biện ngắn:

> “Không tách vì MySQL không lưu được OHLCV, mà vì hai loại dữ liệu có cách sử dụng khác nhau. Parquet/MinIO phục vụ dữ liệu phân tích theo tầng và đọc theo file; MySQL phục vụ metadata, lịch sử chạy và bản ghi nghiệp vụ. Trade-off là phải quản lý đồng bộ, manifest và phiên bản giữa hai nơi.”

## 4. Các ranh giới cần nhớ khi phản biện

1. **Batch EOD không phải realtime.** Web có thể hiển thị trạng thái mới, nhưng dữ liệu giá phụ thuộc phiên đã đóng và thời điểm provider phát hành.
2. **Airflow không phải nơi chứa toàn bộ nghiệp vụ.** DAG mô tả phụ thuộc; Python service/layer mới thực hiện ingest, transform, forecast và kiểm tra.
3. **Gold không phải “sự thật tuyệt đối”.** Gold là dữ liệu đã xử lý và có version; vẫn cần biết `data_version`, thời điểm quan sát và nguồn.
4. **MySQL không phải bản sao của MinIO.** Một dự báo trong MySQL có thể tham chiếu phiên bản Gold khác với lần đọc hiện tại.
5. **ML cần baseline và kiểm tra theo thời gian.** MAE/MAPE thấp không đủ để kết luận chiến lược giao dịch hiệu quả.
6. **Agent không thay thế API kiểm chứng.** Câu trả lời phải truy được mã, ngày, tool và dữ liệu bằng chứng.

## 5. Quy tắc chống bịa trong các file tiếp theo

- Chỉ ghi đường dẫn, class, hàm, endpoint và cấu hình đã được đối chiếu trong tài liệu tham chiếu hoặc repository.
- Nếu cần nêu một chi tiết chưa có bằng chứng, phải ghi nguyên nhãn: **`[CHƯA XÁC NHẬN - CẦN ĐỐI CHIẾU REPO]`**.
- Không dùng các thành phần đã gỡ — Kafka, Iceberg, streaming WebSocket hoặc pipeline tin tức trong Lakehouse — như thể chúng đang chạy.
- Không biến số liệu của một lần audit thành cam kết chung cho mọi lần chạy.

---

**Trạng thái lượt này:** chỉ tạo mục lục và kế hoạch chia file. Các file `01_*.md` đến `05_*.md` chưa được viết.
