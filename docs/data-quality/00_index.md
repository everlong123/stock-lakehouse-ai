# Mục 3 — Data Quality và Lineage

> Phần này giải thích vì sao dữ liệu lỗi không bị ép đi tiếp, cách hệ thống giữ bằng chứng để điều tra và lý do năm mã `NSC`, `PVE`, `PXS`, `SGT`, `PARA` bị giữ lại trong lần kiểm tra 18/12/2026.

## Bộ file

| File | Cụm kiến thức | Kết quả cần đạt |
|---|---|---|
| `01_ohlcv_quality_gate.md` | OHLCV hợp lệ, volume, giá bất thường, Quality Gate | Phân biệt invalid row, warning, fail và hiểu vì sao không fill dữ liệu lỗi. |
| `02_missing_sessions_repair.md` | Phiên thiếu, session calendar, session repair | Giải thích `no_trade`, `unresolved`, source evidence và dry-run/apply. |
| `03_checksum_version_snapshot.md` | Checksum, version, snapshot và publication | Tái hiện được dữ liệu nào đã được dùng và phân biệt version với head. |
| `04_lineage_session_trace.md` | Lineage, column lineage và session trace | Lần từ Gold row về Silver/Bronze/landing, prediction và catalog. |
| `05_diagnostic_symbols.md` | Báo cáo chẩn đoán và năm mã bị giữ | Trình bày đúng lý do giữ từng mã mà không suy diễn thành dữ liệu sai. |

Mỗi file kiến thức có cùng format:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ cùng bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm.
4. Tư duy thiết kế và trade-off.
5. Điểm gãy và câu hỏi phản biện.
6. Quiz 12–15 câu, có đáp án và phân tích lựa chọn sai.

## Trạng thái hiện tại có cần phản biện không?

**Có.** Báo cáo full-history ngày 18/12/2026 ghi nhận:

- 966 mã được kiểm tra;
- PASS/FAIL/WARNING: `692 / 272 / 2`;
- 17 lỗi đọc tầng;
- 16 mã có row OHLCV không hợp lệ;
- 105 khác biệt coverage giữa các tầng;
- 15.841 candidate sessions trên 164 mã.

Các số liệu này là snapshot của một lần kiểm tra, không phải tỷ lệ lỗi vĩnh viễn. Đối chiếu provider toàn universe cũng chưa hoàn tất vì hạ tầng MinIO/provider không ổn định tại thời điểm báo cáo.

## Sơ đồ tổng quát

```mermaid
flowchart LR
    B["Bronze raw + landing"] --> S["Silver OHLCV/session checks"]
    S --> Q["Quality Gate"]
    S --> R["Session Repair / source evidence"]
    S --> G["Gold + checksum/version"]
    G --> T["Session Trace / lineage"]
    G --> C["Catalog snapshot"]
    Q --> D["Diagnostic report"]
    R --> D
    T --> D
```

## Quy tắc trình bày

- `FAIL` của một mã không đồng nghĩa mọi giá của mã đều sai.
- `no_trade` chỉ hợp lệ khi provider đã quan sát envelope và chứng minh không có bar; thiếu response không được gọi là no-trade.
- `unresolved` nghĩa chưa đủ bằng chứng, không phải giá bằng phiên trước.
- `PARA` có vấn đề scale/split và plausibility; không được nói đơn giản là “penny stock sai”.
- Năm mã bị giữ lại cần được trình bày theo evidence của từng mã, không ngoại suy cho toàn universe.
