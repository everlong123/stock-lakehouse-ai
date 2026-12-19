# 03 — Replay và acceptance

> **Mục tiêu:** hiểu replay DAG dùng để kiểm chứng pipeline thế nào, khác production run ra sao và vì sao replay không tự chứng minh provider live độc lập.

## 1. Tóm tắt 30 giây và bài toán thực tế

`lakehouse_replay.py` là manual acceptance DAG, chạy từng stage trong Docker container với `STORAGE_BACKEND=local`, volume data riêng và `REPLAY_RUN_ID` riêng. Nó có bản sample và full (`lakehouse_replay_966`), chạy từ initialize/ingest/Silver đến commit_snapshot/serving. Replay giúp kiểm graph, contract, failure behavior và snapshot publication mà không ghi vào lakehouse production.

```text
Airflow trigger thủ công
   ↓
private replay run id
   ↓
DockerOperator + local storage volume
   ↓
initialize → ingest groups → silver → reconcile → freeze → gold
   → quality_gate → commit_snapshot → serving
   ↓
logs/replay report + isolated catalog/data
```

Replay hiện không chạy các nhánh ML/forecast trong DAG acceptance; không phải full production EOD.

## 2. Mental model và luồng dữ liệu

### 2.1. Production DAG và replay DAG

```mermaid
flowchart LR
    P["lakehouse_daily"] --> PM["MinIO + production MySQL\nproduction batch"]
    R["lakehouse_replay_sample/full"] --> RM["local storage + replay catalog\nisolated output"]
    P -. same stage contracts .-> R
```

Cả hai dùng cùng stage names/entrypoint pattern nhưng khác runtime boundary. Replay cố tình không thay production data.

### 2.2. Replay task graph

```text
initialize
  ├─ ingest_vn
  ├─ ingest_us
  ├─ ingest_international
  └─ ingest_crypto
        ↓
      silver
        ↓
reconcile → freeze → gold → quality_gate → commit_snapshot → serving
```

Mỗi task gọi:

```text
python -m scripts.rehearse_daily --stage <stage> [--sample]
```

Replay DAG có `schedule=None`, `max_active_runs=1`, retry 1 lần delay 2 phút và execution timeout 2 giờ/task.

### 2.3. Storage/catalg isolation

Environment replay:

```text
STORAGE_BACKEND=local
REPLAY_RUN_ID={{ run_id }}
volume = stock_lakehouse_replay_data
```

Logs mount riêng; data output nằm volume riêng; replay không nên dùng production `ANCHOR_PIN_RUN`/MinIO publication. Mỗi run cần report/log riêng để so sánh và giữ bằng chứng.

### 2.4. Replay kiểm được gì?

- DAG graph/order và stage command.
- Contract giữa stage và exit status.
- Bronze/Silver/Gold transform trên input replay.
- Quality Gate decision/membership completeness.
- Catalog commit/compare-and-swap trong môi trường cô lập.
- Serving không trả đủ approved universe thì task fail theo acceptance policy.
- Restart/retry/replay behavior.

### 2.5. Replay không kiểm được gì?

- Provider live độc lập nếu nguồn replay là Silver/MinIO đã lưu.
- Production network/container/volume performance nếu output local.
- Full production MySQL/MinIO failure mode.
- Forecast/ML branch nếu replay DAG không gọi chúng.
- Concurrency toàn universe hoặc SLA thật.

Tài liệu acceptance ghi rõ replay dùng nguồn Silver đã lưu và đích SQLite/Parquet riêng trong các lần đo; không dùng để xác nhận độc lập provider.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Replay DAG | [`orchestration/dags/lakehouse_replay.py`](../../orchestration/dags/lakehouse_replay.py) |
| Replay stage script | [`backend/scripts/rehearse_daily.py`](../../backend/scripts/rehearse_daily.py) |
| Production stage orchestration | [`backend/app/services/batch_flow.py`](../../backend/app/services/batch_flow.py) |
| DAG graph tests | [`backend/tests/test_airflow_dag_graph.py`](../../backend/tests/test_airflow_dag_graph.py) |
| Acceptance tests | [`backend/tests/test_managed_pipeline.py`](../../backend/tests/test_managed_pipeline.py) |
| Acceptance evidence | [`docs/audits/LAKEHOUSE_ACCEPTANCE.md`](../audits/LAKEHOUSE_ACCEPTANCE.md) |

### Pattern cần hiểu

- `build_replay(sample=False)` tạo hai DAG id khác nhau để sample không che lỗi full.
- `replay(stage, sample)` tạo DockerOperator với private volume.
- `schedule=None` nghĩa manual trigger, không chạy theo cron.
- `--sample` là subset có chủ đích, không đại diện 966 mã.
- Replay task vẫn trả exit code/status để Airflow bắt failure.

## 4. Tư duy thiết kế và trade-off

### Vì sao replay phải cô lập?

Acceptance không được làm đổi head/Parquet/forecast production. Cô lập cho phép thử lỗi, rerun, rollback và so output mà không ảnh hưởng user.

**Đánh đổi:** replay không đo đúng mọi network/storage production; cần đọc giới hạn thay vì dùng replay time làm SLA.

### Vì sao có sample và full?

Sample nhanh để phát triển/debug; full kiểm coverage/điều kiện nghiệm thu gần production hơn. Sample chủ đích có thể chứa case lỗi nhưng không đại diện tỷ lệ toàn universe.

### Vì sao không chạy ML trong replay?

Replay acceptance tập trung data publication/serving contract và tránh làm bộ acceptance quá dài/nặng. ML cần workflow/evaluation riêng; không được nói replay đã kiểm mọi nhánh.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Replay pass | Chứng minh flow trong phạm vi replay/runtime, không tự chứng minh live provider/model. |
| Replay sample | Không ngoại suy 966 mã. |
| Replay output | Phải nằm storage/catalog riêng, không đổi production head. |
| Full replay fail serving | Có thể tạo data nhưng acceptance vẫn fail nếu thiếu approved universe. |
| Replay source Silver | Không phải provider verification độc lập. |
| Replay timeout | Kiểm task/resource/log, không đổi ngưỡng mù. |

**Câu hỏi gài:** “Replay 966 mã pass thì production chắc chắn pass?”

> Không. Replay kiểm stage contract và data path trong môi trường cô lập. Production còn provider live, network, MinIO/MySQL, scheduler/volume và resource khác; cần nêu scope của replay.

## 6. Quiz tự kiểm tra

### Câu 1 — Replay DAG chạy thế nào?

A. Theo cron hằng ngày.
B. Manual `schedule=None`.
C. Khi React mở.
D. Khi MySQL down.

**Đáp án: B.**

**Giải thích đúng:** Replay acceptance được trigger thủ công.

**Vì sao lựa chọn khác sai:** A/C/D không đúng định nghĩa DAG.

### Câu 2 — Replay storage backend mặc định là gì?

A. Production MinIO.
B. Local storage riêng.
C. Browser cache.
D. Gemini.

**Đáp án: B.**

**Giải thích đúng:** Replay dùng `STORAGE_BACKEND=local` và volume riêng.

**Vì sao lựa chọn khác sai:** A phá isolation; C/D không phải storage.

### Câu 3 — `REPLAY_RUN_ID` dùng làm gì?

A. Tách output/log/replay run.
B. Chọn stock.
C. Đặt password.
D. Tắt quality.

**Đáp án: A.**

**Giải thích đúng:** Mỗi replay cần định danh riêng.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Replay graph có commit_snapshot không?

A. Có, trong catalog replay riêng.
B. Không bao giờ có commit.
C. Commit production head.
D. Chỉ khi React.

**Đáp án: A.**

**Giải thích đúng:** Replay kiểm publication trong môi trường cô lập.

**Vì sao lựa chọn khác sai:** B sai graph; C phá isolation; D sai.

### Câu 5 — Replay pass chứng minh gì?

A. Mọi provider live đúng.
B. Flow/stage contract trong scope replay đạt.
C. Model sinh lời.
D. SLA production.

**Đáp án: B.**

**Giải thích đúng:** Phải nêu giới hạn runtime/source.

**Vì sao lựa chọn khác sai:** A/C/D vượt bằng chứng.

### Câu 6 — Vì sao sample không đại diện universe?

A. Là subset chủ đích.
B. Vì Airflow không có graph.
C. Vì Parquet nhỏ.
D. Vì MySQL.

**Đáp án: A.**

**Giải thích đúng:** Sample dùng debug/nhanh, không suy rộng tỷ lệ.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 7 — Replay có chạy nhánh ML production không?

A. Có luôn.
B. DAG acceptance hiện tại không chạy nhánh ML.
C. Chỉ chạy LSTM.
D. Chỉ chạy forecast.

**Đáp án: B.**

**Giải thích đúng:** Replay tập trung data publication/serving.

**Vì sao lựa chọn khác sai:** A/C/D sai scope.

### Câu 8 — Nếu replay serving tạo data nhưng approved count thiếu?

A. Task vẫn pass.
B. Acceptance có thể fail để phát hiện thiếu coverage.
C. Điền mã cũ.
D. Đổi status bằng tay.

**Đáp án: B.**

**Giải thích đúng:** Acceptance policy kiểm điều kiện coverage.

**Vì sao lựa chọn khác sai:** C/D che lỗi; A sai policy.

### Câu 9 — Replay source là Silver đã lưu thì không kiểm được gì?

A. Stage contract.
B. Provider live độc lập.
C. Catalog transaction.
D. Serving flow.

**Đáp án: B.**

**Giải thích đúng:** Source không độc lập với lakehouse.

**Vì sao lựa chọn khác sai:** A/C/D vẫn có thể kiểm trong replay.

### Câu 10 — Vì sao mỗi replay cần private output?

A. Tránh đổi production head/data.
B. Để chart đẹp.
C. Để tắt logs.
D. Để bỏ retry.

**Đáp án: A.**

**Giải thích đúng:** Isolation là safety boundary.

**Vì sao lựa chọn khác sai:** B/C/D không phải mục tiêu.

### Câu 11 — Full replay timeout nên làm gì?

A. Tăng timeout vô hạn.
B. Đọc task/log/resource và xác định bottleneck.
C. Xóa output.
D. Gọi API frontend.

**Đáp án: B.**

**Giải thích đúng:** Timeout là signal vận hành, không tự giải quyết bằng che lỗi.

**Vì sao lựa chọn khác sai:** A/D thiếu chẩn đoán; C mất evidence.

### Câu 12 — Replay DAG có retry không?

A. Có default retry 1 với delay 2 phút.
B. Không bao giờ.
C. Retry vô hạn.
D. Chỉ frontend retry.

**Đáp án: A.**

**Giải thích đúng:** Replay có default_args riêng.

**Vì sao lựa chọn khác sai:** B/C/D sai cấu hình.

### Câu 13 — Replay có thể dùng để kiểm tra lỗi task graph không?

A. Có, cùng graph/stage dependencies được test offline.
B. Không.
C. Chỉ bằng screenshot.
D. Chỉ khi production fail.

**Đáp án: A.**

**Giải thích đúng:** `test_airflow_dag_graph.py` kiểm graph cả daily/replay.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 14 — Replay output có nên commit vào production head?

A. Có nếu nhanh.
B. Không; replay catalog/storage riêng.
C. Có nếu sample.
D. Có nếu warning.

**Đáp án: B.**

**Giải thích đúng:** Acceptance không được side effect production.

**Vì sao lựa chọn khác sai:** A/C/D phá isolation.

### Câu 15 — Câu kết luận đúng về replay?

A. Replay là bản sao production tuyệt đối.
B. Replay là kiểm chứng cô lập với scope/giới hạn phải nêu rõ.
C. Replay thay quality gate live.
D. Replay thay provider verification.

**Đáp án: B.**

**Giải thích đúng:** Đây là cách trình bày trung thực.

**Vì sao lựa chọn khác sai:** A/C/D phóng đại.

## Ghi nhớ trước khi thuyết trình

> “Replay là acceptance DAG chạy thủ công trong storage/catalog cô lập, có sample/full và retry riêng. Nó kiểm graph, stage contract, quality/publication/serving trong scope replay; không tự chứng minh provider live độc lập, production outage recovery hay các nhánh ML nếu DAG không gọi chúng.”
