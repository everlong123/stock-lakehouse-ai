# 04 — System Status và Session Trace

> **Mục tiêu:** hiểu trang `/system` hiển thị health/data quality/pipeline thế nào và Session Trace lần theo Bronze/Silver/Gold/version ra sao.

## 1. Tóm tắt 30 giây và bài toán thực tế

System Status không chỉ là checklist service. Nó hiển thị backend/MySQL/MinIO/data source/Agent/data quality, layer counts, Airflow pipeline status và cảnh báo local storage stale. Session Trace là explorer đọc một symbol/session/version, hiển thị Bronze raw records, Silver quality, Gold version/partition, checksum, forecast links, timing và incidents.

## 2. Mental model và luồng dữ liệu

```text
SystemStatusPage
  → fetchSystemStatus (15s)
  → services + data quality + airflow + layer stats
  → QualityGatePanel/PipelineStatus/SessionTrace

SessionTrace
  → symbol/date/version query
  → /api/v1/quality/session
  → catalog/history + Gold manifest
  → Silver manifest/quality
  → Bronze version/observations
  → row prices/indicators/checksum/forecast links
```

### Health vs data quality

Một backend online không có nghĩa dữ liệu đúng. `HEALTHY_STATUSES` cố tình không coi `local_storage_mode`, `warning`, `failed` là healthy; trang hiển thị stale-data warning khi đang đọc local snapshot.

### Trace A/B

Session Trace cho chọn Gold version A/current, version B để so prices/indicators/delta. Nó không sửa dữ liệu; chỉ giúp giải thích restatement/version difference.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| System page | [`frontend/src/pages/SystemStatus.tsx`](../../frontend/src/pages/SystemStatus.tsx) |
| Status API | [`frontend/src/api/agent.ts`](../../frontend/src/api/agent.ts) |
| Session Trace | [`frontend/src/components/quality/SessionTrace.tsx`](../../frontend/src/components/quality/SessionTrace.tsx) |
| Snapshot panel | [`frontend/src/components/quality/SnapshotPanel.tsx`](../../frontend/src/components/quality/SnapshotPanel.tsx) |
| Backend trace | [`backend/app/services/session_trace.py`](../../backend/app/services/session_trace.py) |
| Snapshot status | [`backend/app/services/snapshot_status.py`](../../backend/app/services/snapshot_status.py) |
| Quality API | [`backend/app/api/v1/endpoints/quality.py`](../../backend/app/api/v1/endpoints/quality.py) |

### Pattern cần hiểu

- System status query refetch mỗi 15s.
- `ServiceRow` map status→healthy/not healthy display.
- `SessionTrace` query key gồm symbol/session/version.
- Version compare tạo baseline B và delta A−B.
- `refetchOnMount: "always"`, `gcTime: 0` ưu tiên trace fresh.
- Trace hiển thị “unavailable/no unique bar” thay vì tạo row.

## 4. Tư duy thiết kế và trade-off

### Vì sao data quality nằm cạnh service status?

“API online” và “data right” là hai claim khác nhau; cùng checklist giúp người dùng không nhầm health process với quality data.

### Vì sao trace cho chọn version?

Current Gold có thể khác version forecast/history; so version A/B giúp điều tra restatement/rebuild. Đổi lại query nặng hơn và cần metadata đầy đủ.

### Khi nào status/trace chưa đủ?

Trace mất liên kết nếu legacy data thiếu manifest/bronze ref; status không đo full provider correctness/SLA. Cần audit JSON/runbook bên cạnh UI.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Backend green, quality failed | Process online, data quality failed; UI cố tình tách. |
| Local storage mode | Not healthy/stale warning vì snapshot có thể cũ. |
| Trace no bar | Version không có phiên hoặc lineage không đủ; không fill. |
| A/B delta | So hai version Gold, không tự kết luận provider nào đúng. |
| Status refresh | 15s là polling UI, không phải data realtime. |

**Câu hỏi gài:** “Trang System báo backend healthy, vậy giá chắc đúng?”

> Không. Health chỉ phản ánh process/service connectivity; data quality row/gate và Session Trace mới cho evidence về rows/version/lineage.

## 6. Quiz tự kiểm tra

### Câu 1 — System Status hiển thị gì ngoài service?

A. Data quality, pipeline, layer stats và trace.
B. Chỉ CSS.
C. Chỉ model.
D. Chỉ user.

**Đáp án: A.**

**Giải thích đúng:** Page tách service/data health.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — `local_storage_mode` healthy không?

A. Không mặc định, có stale warning.
B. Luôn healthy.
C. Chỉ khi React.
D. Chỉ khi Airflow.

**Đáp án: A.**

**Giải thích đúng:** Local snapshot có thể cũ.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Status refetch mỗi bao lâu?

A. 15 giây.
B. 15 phút.
C. Mỗi khi DB commit.
D. Không bao giờ.

**Đáp án: A.**

**Giải thích đúng:** `refetchInterval: 15000`.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Session Trace đọc gì?

A. Bronze/Silver/Gold/version/forecast/timing.
B. CSS.
C. Password.
D. Model train trực tiếp.

**Đáp án: A.**

**Giải thích đúng:** Lineage explorer.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Trace A/B delta là gì?

A. Giá/chỉ báo A trừ B.
B. API latency.
C. Fee.
D. Drawdown.

**Đáp án: A.**

**Giải thích đúng:** Version comparison.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Trace không có row nên làm gì?

A. Hiển thị missing/unavailable.
B. Fill close.
C. Chọn version ngẫu nhiên.
D. Bịa Bronze.

**Đáp án: A.**

**Giải thích đúng:** Không tạo evidence giả.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — System health khác quality thế nào?

A. Health process/connectivity; quality data checks.
B. Giống nhau.
C. Health là MAE.
D. Quality là CSS.

**Đáp án: A.**

**Giải thích đúng:** Hai claim riêng.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Trace query key gồm gì?

A. symbol/session/version.
B. chỉ symbol.
C. chỉ language.
D. API key.

**Đáp án: A.**

**Giải thích đúng:** Response phụ thuộc cả ba.

**Vì sao lựa chọn khác sai:** B/C/D thiếu/sai.

### Câu 9 — `gcTime:0`/refetchOnMount always dùng để gì?

A. Ưu tiên trace mới, không giữ stale query lâu.
B. Commit snapshot.
C. Train model.
D. Tắt API.

**Đáp án: A.**

**Giải thích đúng:** Trace audit cần freshness.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Trace hiển thị Bronze checksum vì sao?

A. Kiểm integrity/evidence raw.
B. Chọn chart color.
C. Tính Sharpe.
D. Auth.

**Đáp án: A.**

**Giải thích đúng:** Lineage/checksum context.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Status warning là healthy không?

A. Không mặc định.
B. Luôn có.
C. Chỉ nếu API 200.
D. Chỉ nếu MinIO.

**Đáp án: A.**

**Giải thích đúng:** Warning không phải passed.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Version compare chứng minh gì?

A. Các row/indicator khác nhau giữa Gold versions.
B. Version mới luôn đúng.
C. Model tốt.
D. Provider đúng.

**Đáp án: A.**

**Giải thích đúng:** Delta là observation, không causal verdict.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 13 — Status refresh là realtime market data?

A. Không, chỉ polling status UI.
B. Có luôn.
C. Chỉ crypto.
D. Chỉ Airflow.

**Đáp án: A.**

**Giải thích đúng:** Price pipeline vẫn batch/session.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Trace thiếu lineage legacy nên làm gì?

A. Nêu missing link/legacy evidence.
B. Bịa link.
C. Xóa row.
D. Đổi source.

**Đáp án: A.**

**Giải thích đúng:** Minh bạch giới hạn.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. System Status nói trạng thái process/data; Session Trace nói evidence theo row/version.
B. Status xanh = giá chắc đúng.
C. Trace tự sửa data.
D. Polling 15s = tick realtime.

**Đáp án: A.**

**Giải thích đúng:** Phân biệt observability layers.

**Vì sao lựa chọn khác sai:** B/C/D sai.
