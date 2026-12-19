# Quy trình kiểm tra toàn bộ OHLCV

Tài liệu này là quy trình kiểm tra trước khi công bố dữ liệu hoặc trình bày
Anchor. Mục tiêu là phát hiện sai giá, sai volume, thiếu phiên, lệch giữa các
tầng và lỗi kết nối mà không xoá bằng chứng gốc.

## 1. Chạy kiểm tra toàn bộ lịch sử đã lưu

Chạy từ thư mục `backend`:

```powershell
.\.venv\Scripts\python.exe scripts/audit_ohlcv.py `
  --full --workers 8 --output data/audit_full.json
```

Lệnh này đọc toàn bộ phạm vi đang có trong Bronze, Silver và Gold của toàn bộ
universe. Nó kiểm tra các điều kiện sau:

- OHLCV hữu hạn và hợp lệ, gồm `high >= open/close`, `low <= open/close` và
  `volume >= 0`.
- Mỗi tầng có tối đa một daily bar sau khi canonicalize.
- Bronze khớp Silver, Silver khớp Gold ở cùng session.
- Các ngày có dữ liệu của cùng thị trường được dùng để tìm candidate gap.
- Mã có trong cấu hình nhưng không có bản ghi hoặc không đọc được.

Báo cáo JSON được lưu tại
[`backend/data/audit_full.json`](../backend/data/audit_full.json). Không dùng
chỉ số số dòng để kết luận mọi mã phải có cùng số phiên. Mã mới niêm yết, mã
giao dịch thưa và thị trường có lịch nghỉ riêng sẽ có phạm vi hợp lệ khác nhau.

## 2. Đối chiếu với nguồn độc lập

Sau khi MinIO và mạng provider hoạt động ổn định, chạy đối chiếu nguồn cho các
gap đã phát hiện:

```powershell
.\.venv\Scripts\python.exe scripts/audit_ohlcv.py `
  --full --source gaps --workers 2 `
  --output data/audit_full_gap_sources.json
```

Đối chiếu toàn bộ symbol có thể chạy theo lát để tránh rate limit:

```powershell
.\.venv\Scripts\python.exe scripts/audit_ohlcv.py `
  --full --source all --workers 2 `
  --output data/audit_full_sources.json
```

`source` là một phép kiểm tra bổ sung. Nếu provider trả lỗi hoặc MinIO mất kết
nối, báo cáo phải ghi `status = error` hoặc `source_unverified`. Không được đổi
thành `no_trade` khi chưa có bằng chứng từ provider.

## 3. Cách đọc trạng thái

| Trạng thái | Cách xử lý |
| --- | --- |
| `PASS` | Các tầng đọc được và không có lỗi kiểm tra trong phạm vi audit. |
| `WARNING` | Có bằng chứng cần theo dõi nhưng chưa đủ để chặn công bố. |
| `FAIL` | Cách ly mã khỏi snapshot công bố cho đến khi có kết luận. |
| `no_trade` | Provider đã quan sát khoảng thời gian nhưng không trả bar cho ngày đó. Đây là trạng thái hợp lệ của mã thanh khoản thấp. |
| `unresolved` | Chưa chứng minh được là ngày nghỉ hoặc không giao dịch. Đây là gap cần xử lý. |
| `invalid_ohlcv` | Có row lỗi. Giữ row trong Bronze làm bằng chứng, loại khỏi Silver/Gold và ghi vào quarantine. |
| `source_unverified` | Không thể kiểm tra provider. Đây là giới hạn hạ tầng, không phải bằng chứng dữ liệu đúng. |

`no_trade` không tạo nến, giá đóng cửa hoặc volume bằng cách lặp lại phiên
trước. Việc lấp như vậy làm sai chuỗi OHLCV và có thể làm sai RSI, MACD,
backtest và forecast.

## 4. Kết quả lần kiểm tra ngày 18/12/2026

Báo cáo full-history hiện có:

| Chỉ số | Kết quả |
| --- | ---: |
| Mã được kiểm tra | 966 |
| Bronze | 2.384.817 bars |
| Silver | 2.387.426 bars |
| Gold | 1.709.265 bars |
| PASS / FAIL / WARNING | 692 / 272 / 2 |
| Lỗi đọc tầng | 17 |
| Mã có row OHLCV không hợp lệ | 16 |
| Khác biệt coverage giữa các tầng | 105 |
| Candidate sessions | 15.841 trên 164 mã |
| Layer rỗng | 0 |

Các `FAIL` trong snapshot hiện tại bao gồm cả mã chưa được publish hoặc chưa
đọc được do MinIO. Vì vậy con số này không có nghĩa 272 mã đều có giá sai.
Phải xem `errors`, `internal_disagreements`, `candidate_dates` và `sources` của
từng mã.

### Các mã VN được điều tra

- `PVE`, `PXS` là mã giao dịch thưa. Yahoo không phục vụ ticker `.VN`, trong
  khi SSI có bar hợp lệ ở các phiên có giao dịch. Những ngày còn lại chỉ được
  coi là `no_trade` khi provider đã chứng minh phạm vi quan sát.
- `NSC` khớp Yahoo ở các phiên giao nhau. SSI có khác biệt lịch sử và volume
  ngày 18/12/2026 khác Yahoo, nên chưa tự động ghi đè nguồn nào.
- `SGT` khớp Yahoo ở các phiên giao nhau. Yahoo có lịch sử sâu hơn thời điểm
  lakehouse bắt đầu lưu. Phần trước mốc đó là `earlier_history`, không phải gap
  nội bộ.

### Lỗi cần theo dõi riêng

- `WBC.AX` có khác biệt thật tại ngày 15/12/2026 ở `open`, `high` và `volume`.
  Silver và Gold đang nhất quán với nhau nhưng Bronze giữ receipt khác. Chưa
  rebuild cho đến khi xác định quy tắc chọn receipt chuẩn.
- 104 mã còn lại trong nhóm 105 coverage differences có thêm session
  18/12/2026 ở Silver so với Bronze tại thời điểm freeze. Đây là vấn đề cutoff
  hoặc ingestion timing cần chạy lại sau khi pipeline ổn định.
- `0023.HK` chưa đọc được vì MinIO reset connection. Đây là lỗi hạ tầng và phải
  kiểm tra lại, không được đánh dấu là dữ liệu hoàn chỉnh.

## 5. Quy tắc sửa dữ liệu

1. Không xoá mã, row hoặc code lỗi khỏi Bronze để giảm số lỗi trong báo cáo.
2. Không tạo bar cho ngày không giao dịch.
3. Row invalid được quarantine và vẫn giữ raw evidence.
4. `unresolved` chặn publish mã đó.
5. Chỉ re-ingest khi có nguồn chuẩn hoặc bằng chứng provider rõ ràng.
6. Sau mọi lần sửa phải chạy lại audit, kiểm tra API và ghi lại file JSON mới.

Kết luận chỉ được ghi là **đã kiểm tra toàn bộ lịch sử** khi có cả báo cáo
`--full` và trạng thái hạ tầng của lần chạy. Lần full-history hiện tại đã hoàn
tất các kiểm tra nội bộ cho 966 mã. Đối chiếu provider toàn universe chưa
hoàn tất vì MinIO đang không ổn định.
