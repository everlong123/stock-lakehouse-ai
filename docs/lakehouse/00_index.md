# Mục 2 — Luồng dữ liệu Lakehouse

> Phần này là bộ tài liệu riêng về luồng dữ liệu quan trọng nhất khi phản biện. Nội dung bám theo `docs/UPGRADE_PIPELINE_2026.md`, `docs/lakehouse.md`, `docs/architecture.md` và code hiện tại trong `backend/app/lakehouse/`, `backend/app/pipelines/`, `orchestration/dags/`.
>
> **Mục tiêu:** giải thích được dữ liệu đi từ nguồn thị trường đến API/frontend qua các mốc kiểm soát: Bronze → Silver → Reconcile → Freeze → Gold → Quality Gate → Catalog/Snapshot → Serving.

## 1. Bộ file phần 2

| File | Cụm kiến thức | Bước chính | Kết quả cần đạt |
|---|---|---|---|
| `01_source_bronze.md` | Nguồn dữ liệu và landing/raw zone | Nguồn thị trường → Bronze | Giải thích provider, contract đầu vào, landing evidence, schema Bronze, dedupe và lineage. |
| `02_silver_reconcile.md` | Làm sạch và xác nhận phiên | Silver → Reconcile | Phân biệt transform OHLCV với đối soát phiên/nguồn; hiểu invalid rows, timezone và restatement. |
| `03_freeze_gold.md` | Cố định input và tạo dữ liệu phân tích | Freeze benchmark → Gold candidate | Hiểu cutoff/available_at, benchmark `^GSPC`, feature/target, incremental rebuild và Gold version. |
| `04_quality_catalog.md` | Cổng chất lượng và công bố snapshot | Quality Gate → Catalog/commit | Giải thích PASS/WARNING/FAIL, head, batch, member, compare-and-swap, rollback và giới hạn nguyên tử. |
| `05_serving_api.md` | Đọc dữ liệu đã công bố | API → Frontend | Lần theo snapshot/version từ catalog qua service/API đến React; phân biệt dữ liệu candidate, committed và stale. |

Mỗi file kiến thức tuân thủ cùng format:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ ASCII/Mermaid cùng các bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm, chỉ dùng đường dẫn đã đối chiếu.
4. Tư duy thiết kế và trade-off, gồm khi nào lựa chọn sai hoặc không đủ.
5. Điểm gãy và câu hỏi phản biện, kèm câu trả lời ngắn.
6. Quiz tự kiểm tra 12–15 câu; mỗi câu có đáp án, giải thích đúng và vì sao các lựa chọn khác sai.

## 2. Thứ tự luồng dữ liệu bắt buộc

```text
1. Nguồn dữ liệu thị trường
        ↓
2. Bronze — lưu response gần nguồn và bằng chứng landing
        ↓
3. Silver — làm sạch, chuẩn hóa phiên, ghi quality
        ↓
4. Reconcile — đối soát phiên, source, ngày và dữ liệu liên tầng
        ↓
5. Freeze — cố định benchmark/cutoff/input cho batch
        ↓
6. Gold — tạo feature, target và bản candidate có version
        ↓
7. Quality Gate — kiểm tra chất lượng và quyết định PASS/WARNING/FAIL
        ↓
8. Catalog — commit snapshot, cập nhật head và membership
        ↓
9. API / Frontend — chỉ đọc dữ liệu đã công bố theo version/snapshot
```

> Lưu ý: `Airflow` điều phối thứ tự các bước; logic thực hiện nằm trong Python job/layer/service. `Catalog` lưu quyết định publication trong MySQL; các file dữ liệu và Gold version vẫn nằm trong object storage.

## 3. Sơ đồ tổng quát

```mermaid
flowchart LR
    P["Yahoo / SSI / provider khác"] --> B["Bronze\nraw + landing + lineage"]
    B --> S["Silver\nclean OHLCV + session"]
    S --> R["Reconcile\nđối soát phiên/nguồn"]
    R --> F["Freeze\nbenchmark + cutoff"]
    F --> G["Gold candidate\nfeatures + targets + contract"]
    G --> Q["Quality Gate\nPASS/WARNING/FAIL"]
    Q --> C["Catalog commit\nbatch + members + head"]
    C --> X["Pinned snapshot"]
    X --> API["FastAPI services"]
    API --> UI["React frontend"]
    C --> ML["Forecast / settle / walk-forward"]
```

### Cách đọc sơ đồ

- Mũi tên dữ liệu đi từ object/file qua các layer; mũi tên catalog biểu thị quyết định bản nào được phép đọc.
- Candidate Gold có thể đã tồn tại trong MinIO nhưng chưa được serving nếu chưa qua commit.
- `head` là con trỏ snapshot đang được công bố; API không nên chỉ đọc file mới nhất theo timestamp.
- Các consumer sau commit phải pin run/snapshot để tránh mỗi nhánh đọc một batch khác nhau.

## 4. Các câu trả lời cốt lõi của phần 2

### 4.1. Vì sao không đi thẳng từ provider đến Gold?

Vì cần giữ bằng chứng response gốc, chuẩn hóa phiên và ghi nhận lỗi trước khi tính feature. Nếu chỉ giữ Gold, không thể phân biệt lỗi provider, lỗi transform hay lỗi feature; cũng khó rebuild khi nguồn sửa giá quá khứ.

### 4.2. Reconcile khác Silver thế nào?

Silver biến đổi và kiểm tra từng bản ghi OHLCV thành dữ liệu chuẩn hóa. Reconcile trả lời câu hỏi rộng hơn: phiên nào đáng lẽ phải có, phiên đã nhận có đúng source/time/cutoff không, các tầng có cùng quan sát không và benchmark có được dùng đúng thời điểm không.

### 4.3. Freeze có phải copy toàn bộ dữ liệu không?

Không nhất thiết. Freeze là cố định phạm vi/cutoff/benchmark/input reference để các bước sau dùng cùng điều kiện quan sát. Nó có thể tạo bản Silver/benchmark được pin hoặc metadata xác định input; không được hiểu đơn giản là “đóng băng mọi file bằng cách copy toàn bộ”.

### 4.4. Quality Gate và Catalog có cùng vai trò không?

Không. Quality Gate đánh giá candidate và tạo quyết định chất lượng. Catalog ghi quyết định publication vào batch/member/head, để reader biết snapshot nào được phép đọc. Một báo cáo quality riêng không tự động đổi head.

### 4.5. Commit snapshot có làm toàn bộ hệ thống ACID không?

Không. Catalog có transaction SQL cho membership và head theo thiết kế compare-and-swap. Atomicity này áp dụng cho danh sách Gold đã duyệt trong publication boundary; Bronze/Silver, object writes, MySQL nghiệp vụ khác và các nhánh consumer vẫn có vòng đời riêng.

## 5. Quy tắc chống bịa cho phần 2

- Chỉ gọi một bước là “đang chạy” khi có bằng chứng từ DAG/code hiện tại; không dùng tên stage lịch sử như thể nó chắc chắn vẫn được gọi trong mọi mode.
- Phân biệt **candidate**, **committed snapshot**, **current head** và **historical batch**.
- Không gọi `_lineage.json` là time travel; lineage chỉ ghi nguồn/provenance.
- Không gọi `quality_gate` là bằng chứng model chính xác hoặc sinh lời.
- Không gọi `head` là snapshot nguyên tử của mọi dữ liệu trong toàn hệ thống.
- Khi mô tả số liệu benchmark/audit, phải nêu thời điểm đo và phạm vi; không biến số liệu một lần chạy thành SLA chung.

## 6. Trạng thái phần 2

- Mục lục và kế hoạch file đã được tạo.
- Các file `01_source_bronze.md` đến `05_serving_api.md` sẽ được viết riêng, không gộp vào một file lớn.
