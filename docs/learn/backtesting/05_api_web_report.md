# 05 — Backtesting API và báo cáo web

> **Mục tiêu:** hiểu endpoint backtest/walk-forward/multi-symbol, ba tab trên web, form nào chạy lại và form nào chỉ đọc report đã tạo trước.

## 1. Tóm tắt 30 giây và bài toán thực tế

API có ba nhóm chính:

- `POST /api/v1/backtests/run`: chạy một mã trên lịch sử;
- `POST /api/v1/backtests/walk-forward`: chạy cửa sổ lăn cho một mã;
- `GET /api/v1/backtests/multi-symbol-report`: đọc report đa mã đã tạo trước.

Trang web có ba tab không dùng chung toàn bộ form. Tab một chạy mô phỏng một mã; tab hai chạy walk-forward một mã; tab ba đọc báo cáo multi-symbol sẵn có để tránh giữ worker HTTP khoảng 75 giây.

## 2. Mental model và luồng dữ liệu

```mermaid
flowchart LR
    F1["Tab 1 form"] --> R["POST /backtests/run"]
    F2["Tab 2 form"] --> W["POST /backtests/walk-forward"]
    J["Scheduled walk-forward job"] --> FILE["JSON/MinIO backtests report"]
    F3["Tab 3"] --> G["GET /multi-symbol-report"]
    R --> E["BacktestEngine"]
    W --> V["WalkForwardValidator"]
    E --> O["metrics + benchmark + trades"]
    V --> P["windows + paired benchmark"]
    G --> P
```

### 2.1. Tab 1

- một symbol;
- toàn bộ Gold history nếu UI không gửi date range;
- vốn/fee/slippage/MA hoặc RSI riêng;
- phải bấm “Chạy mô phỏng” để chạy lại;
- response có equity curve, trades, drawdown, benchmark và verdict.

### 2.2. Tab 2

- một symbol và rolling windows;
- train/test/step là ngày lịch, engine kiểm số trading bars;
- form riêng, không thừa hưởng tab 1;
- response có từng window và aggregate paired comparison.

### 2.3. Tab 3

- không chạy lại từ form tab 1/2;
- đọc `multi_symbol_walkforward*.json`/MinIO backtests layer;
- sample tối đa theo exchange group (`--per-exchange`), không random;
- đổi strategy có thể đổi report file đã lưu; đổi vốn/fee/slippage cần chạy script lại.

### 2.4. API validation

`backtesting.py` endpoint dùng Pydantic request nhưng engine cũng validate strategy parameters vì Agent, walk-forward runner và nightly job có thể gọi ngoài HTTP schema. Strategy catalog chỉ validate parameters strategy đang chạy.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| API routes | [`backend/app/api/v1/endpoints/backtesting.py`](../../backend/app/api/v1/endpoints/backtesting.py) |
| Request schema/limits | [`backend/app/schemas/backtesting.py`](../../backend/app/schemas/backtesting.py) |
| Service | [`backend/app/services/backtest_service.py`](../../backend/app/services/backtest_service.py) |
| Engine | [`backend/app/backtesting/engine.py`](../../backend/app/backtesting/engine.py) |
| Walk-forward | [`backend/app/backtesting/walk_forward.py`](../../backend/app/backtesting/walk_forward.py) |
| Report service | [`backend/app/services/walk_forward_report_service.py`](../../backend/app/services/walk_forward_report_service.py) |
| Frontend forms | [`frontend/src/components/backtesting/`](../../frontend/src/components/backtesting/) |
| Page | [`frontend/src/pages/Backtesting.tsx`](../../frontend/src/pages/Backtesting.tsx) |
| UI guide | [`docs/backtest.md`](../backtest.md) |

### Pattern cần hiểu

- Endpoint chỉ wiring/request validation, service gọi engine.
- `GET multi-symbol-report` không tính nặng on-demand; đọc stored report.
- API envelope bọc result/error theo backend contract.
- Strategy catalog là source of truth cho parameter bounds/relationship.
- UI phải bấm run ở tab 1/2; tab 3 chỉ read report.

## 4. Tư duy thiết kế và trade-off

### Vì sao không chạy multi-symbol trong HTTP request?

Khoảng 100 mã × nhiều windows tốn CPU dài, giữ worker và có thể timeout browser. Tạo trước qua scheduled job rồi API đọc report ổn định hơn.

**Đánh đổi:** report tab 3 có thể stale và form không đổi được mọi tham số realtime; phải hiển thị generated-at/config/sample.

### Vì sao form tab tách biệt?

Single full-history và walk-forward trả lời hai câu hỏi khác; parameter geometry/cost semantics khác. Dùng chung state dễ làm UI tuyên bố form đã đổi một report nhưng thực tế không chạy lại.

### Vì sao backend trả verdict?

Server là nơi có strategy/benchmark/metrics chính xác; frontend render verdict không tự trừ số và tránh locale/rounding drift.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Tab 1 đổi vốn | Dollar/PnL/quantity đổi, tỷ suất/signal thường không. |
| Tab 1 đổi fee/slippage | Execution economics/return đổi, signal không. |
| Tab 2 đổi train/test/step | Window geometry và out-of-sample result đổi. |
| Tab 3 đổi form tab 1 | Không ảnh hưởng report đã lưu. |
| Multi-symbol API | Read stored report, không tính on-demand. |
| Report không tồn tại | API nói rõ chưa có, không bịa numbers. |
| Parameter invalid | Catalog/engine reject, không chạy strategy vô nghĩa. |
| UI HTTP 200 | Không tự chứng minh backtest đúng; xem config/data/report time. |

**Câu hỏi gài:** “Tại sao bấm đổi chiến lược tab 3 không chạy lại simulation?”

> Vì tab 3 là report đa mã đã tính trước để tránh request dài. Nút chiến lược chọn report file có sẵn; muốn đổi vốn/fee/sample phải chạy script tạo report mới, không giả vờ form web đã thay kết quả.

## 6. Quiz tự kiểm tra

### Câu 1 — Endpoint chạy một mã là gì?

A. `POST /api/v1/backtests/run`.
B. `GET /health`.
C. `POST /agent/chat`.
D. `GET /stocks/tape`.

**Đáp án: A.**

**Giải thích đúng:** Đây là endpoint BacktestEngine.

**Vì sao lựa chọn khác sai:** B/C/D khác feature.

### Câu 2 — Walk-forward một mã endpoint nào?

A. `POST /api/v1/backtests/walk-forward`.
B. `GET /multi-symbol-report`.
C. `GET /stocks/stats`.
D. `POST /pipeline/run`.

**Đáp án: A.**

**Giải thích đúng:** Trả windows/out-of-sample details.

**Vì sao lựa chọn khác sai:** B là report đa mã; C/D khác.

### Câu 3 — Tab 3 làm gì?

A. Đọc report multi-symbol đã lưu.
B. Chạy mọi mã mỗi click.
C. Train LSTM.
D. Đọc MySQL predictions.

**Đáp án: A.**

**Giải thích đúng:** Endpoint read report có sẵn.

**Vì sao lựa chọn khác sai:** B gây timeout; C/D sai path.

### Câu 4 — Nếu report multi-symbol chưa tồn tại?

A. API bịa report.
B. API trả available=false/reason.
C. Dùng tab 1 result.
D. Trả zero strategy.

**Đáp án: B.**

**Giải thích đúng:** Không invent numbers.

**Vì sao lựa chọn khác sai:** A/C/D gây hiểu nhầm.

### Câu 5 — Tab 1 đổi vốn làm gì?

A. Đổi dollar/PnL/quantity, không đổi signal nếu các tham số khác giữ.
B. Đổi ngày signal.
C. Đổi MA.
D. Đổi provider.

**Đáp án: A.**

**Giải thích đúng:** Vốn scale execution amount.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Tab 1 đổi fee làm gì?

A. Đổi return/cost, không đổi signal.
B. Đổi SMA.
C. Đổi symbol.
D. Đổi horizon.

**Đáp án: A.**

**Giải thích đúng:** Fee thuộc execution economics.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Tab 2 train/test/step là gì?

A. Geometry của rolling windows.
B. Transaction fee only.
C. UI colors.
D. Model registry path.

**Đáp án: A.**

**Giải thích đúng:** Chúng đổi cửa sổ ngoài mẫu.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Vì sao API không tính multi-symbol on demand?

A. Tốn CPU/dài, có thể timeout worker/browser.
B. Vì không có strategy.
C. Vì không có JSON.
D. Vì frontend cấm.

**Đáp án: A.**

**Giải thích đúng:** Report được tạo trước.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Strategy catalog dùng để gì?

A. Bounds/parameter rules chung cho schema/engine/UI.
B. Lưu close.
C. Tính API latency.
D. Quản lý MinIO.

**Đáp án: A.**

**Giải thích đúng:** Tránh các đường gọi validate lệch nhau.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Đổi strategy tab 3 có thể làm gì?

A. Chọn report strategy file đã lưu.
B. Chạy lại mọi window HTTP.
C. Đổi vốn tab 1.
D. Đổi Gold.

**Đáp án: A.**

**Giải thích đúng:** Tab 3 read stored reports.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Backend verdict nên tính ở đâu?

A. Server với metrics/benchmark chính xác.
B. CSS.
C. User tự nhẩm.
D. LLM.

**Đáp án: A.**

**Giải thích đúng:** Tránh frontend arithmetic/rounding drift.

**Vì sao lựa chọn khác sai:** B/C/D không đáng tin.

### Câu 12 — HTTP 200 backtest chứng minh gì?

A. Request/result được xử lý, không tự chứng minh future profit.
B. Strategy chắc chắn thắng.
C. Không có look-ahead.
D. Provider đúng.

**Đáp án: A.**

**Giải thích đúng:** Cần đọc methodology/disclaimer/result scope.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 13 — Invalid MA windows xử lý ở đâu?

A. Schema và engine/catalog.
B. Chỉ browser.
C. Chỉ MySQL.
D. Không xử lý.

**Đáp án: A.**

**Giải thích đúng:** Engine được gọi ngoài HTTP nên validate lại.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Tab 3 muốn đổi phí đa mã phải làm gì?

A. Chạy lại report script với fee mới.
B. Đổi input tab 1.
C. Refresh browser.
D. Đổi CSS.

**Đáp án: A.**

**Giải thích đúng:** Report đã tính trước và lưu config.

**Vì sao lựa chọn khác sai:** B/C/D không thay artifact.

### Câu 15 — Câu kết luận đúng về web Backtesting?

A. UI phân biệt run-on-demand và read-report; mọi số đều cần đọc config/scope/time.
B. Mọi tab đều chạy lại.
C. Multi-symbol luôn realtime.
D. HTTP 200 là lợi nhuận tương lai.

**Đáp án: A.**

**Giải thích đúng:** Đây là serving/report boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Tab 1 chạy một mã, tab 2 chạy walk-forward một mã, tab 3 đọc report đa mã đã tính trước. Engine/server giữ nguồn sự thật về metrics và verdict. Đổi vốn chủ yếu đổi dollar; đổi phí/trượt đổi return; đổi MA/RSI/mã đổi signal và ngày giao dịch. Không lấy HTTP 200 hay một report cũ làm bằng chứng lợi nhuận tương lai.”
