# Mục 4 — Airflow và khả năng phục hồi

> Phần này giải thích Airflow điều phối các task thế nào, replay dùng để kiểm chứng ra sao và hệ thống phục hồi sau lỗi MySQL/MinIO như thế nào.
>
> **Câu trả lời cốt lõi:** nếu task Gold thất bại trong DAG hằng ngày, `gold` trả lỗi/non-zero; `quality_gate` và `commit_snapshot` phía sau không được chạy theo dependency `all_success`. Snapshot mới không được công bố, `lake_head` giữ snapshot cũ; cần retry/re-run sau khi sửa lỗi.

## Bộ file

| File | Cụm kiến thức | Kết quả cần đạt |
|---|---|---|
| `01_dag_dependencies.md` | DAG, task dependency, retry, trigger rule, DockerOperator | Đọc được graph và biết task sau có được phép chạy hay không. |
| `02_gold_failure_publication.md` | Gold failure, quality gate, commit và head | Trả lời chính xác snapshot có được công bố khi Gold thất bại. |
| `03_replay_acceptance.md` | DAG replay, sample/full replay, isolated storage | Phân biệt replay acceptance với production run và biết replay kiểm được gì. |
| `04_recovery_mysql_minio.md` | MySQL/MinIO outage, retry, recovery, idempotency | Giải thích snapshot cũ được bảo vệ ra sao và phục hồi cần kiểm gì. |
| `05_operations_runbook.md` | Vận hành, monitoring, rollback, retention và câu hỏi phản biện | Trình bày quy trình xử lý sự cố an toàn, không xóa dữ liệu vội. |

Mỗi file kiến thức có cùng format sáu mục:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ cùng bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm.
4. Tư duy thiết kế và trade-off.
5. Điểm gãy và câu hỏi phản biện.
6. Quiz 12–15 câu, có đáp án và phân tích lựa chọn sai.

## DAG hiện tại

```text
initialize
  ├─ ingest_vn ─────────┐
  ├─ ingest_us ─────────┤
  ├─ ingest_international ┤ → silver
  └─ ingest_crypto ─────┘
        ↓
reconcile → freeze → gold → quality_gate → commit_snapshot
                                                   ↓
             universe_forecast / global_forecast / settle / serving / walk_forward
```

- DAG `lakehouse_daily`: schedule `30 8,21 * * *`, `catchup=False`, `max_active_runs=1`.
- Default retry: 1 lần, delay 10 phút, exponential backoff, tối đa 30 phút.
- Mỗi task chạy command trong container qua `DockerOperator`.
- Consumer sau commit nhận `ANCHOR_PIN_RUN` để đọc đúng batch.
- Replay DAG chạy thủ công, dùng storage/catalog riêng và không phải production serving.

## Quy tắc chống bịa

- Airflow xanh/đỏ chỉ phản ánh task/job exit status; không tự chứng minh dữ liệu/model đúng.
- Gold task fail → không có commit snapshot mới trong DAG chain.
- `max_active_runs=1` chỉ giới hạn DAG run, không khóa mọi lệnh thủ công ngoài Airflow.
- Retry Airflow không tự đảm bảo mọi side effect idempotent.
- MySQL transaction không rollback object writes MinIO tự động.
- Replay dùng dữ liệu/đích cô lập để kiểm chứng, không phải bằng chứng provider live độc lập nếu nó đọc Silver đã lưu.
