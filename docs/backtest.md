# Backtest trên web — từng mục, thông số nào đổi kết quả

Trang **Chiến lược** (`/backtesting`) có **một lựa chọn chiến lược dùng chung** rồi **ba tab**. Ba tab **không dùng chung form vốn/phí**. Tab 3 **không chạy lại** khi bạn bấm form tab 1.

Engine: tín hiệu ở **đóng cửa phiên t**, khớp **mở cửa phiên t+1** (thiếu open thì dùng close). Chỉ **mua, một vị thế, all-in** (hết tiền mặt mỗi lần mua, cổ phiếu lẻ). Phí và trượt là **tỉ lệ** trên giá trị khớp, **cả mua lẫn bán**. Mua-và-giữ dùng **cùng phiên, cùng phí, cùng trượt**.

---

## Phần dùng chung (trên cả 3 tab)

| Ô trên UI | Đổi kết quả? | Ghi chú |
|---|---|---|
| **Mã trên header** (AAPL, FPT, …) | Tab 1 và 2: **có**. Tab 3: **không** | Tab 3 là báo cáo ~102 mã đã chạy sẵn |
| **Giao cắt đường trung bình** vs **RSI** | Tab 1–2: **có** (bấm Chạy). Tab 3: **có** (đổi file báo cáo đã lưu) | SMA: tín hiệu khi MA ngắn cắt MA dài. RSI: mua khi RSI xuống dưới ngưỡng dưới, bán khi vượt ngưỡng trên |

Đổi chiến lược **không tự chạy lại**. Tab 1–2 phải bấm **Chạy mô phỏng**. Tab 3 tải báo cáo theo `strategy` trên API.

---

## Tab 1 — Một mã cổ phiếu · toàn bộ lịch sử

Một lần mô phỏng trên **cả chuỗi Gold** của mã đang chọn. Không cắt ngày trên form.

### Form

| Ô | Đổi số lệnh / ngày vào–ra? | Đổi % lãi, Sharpe, kết luận vs mua-giữ? | Đổi đô, khối lượng, phí $? |
|---|---|---|---|
| **Vốn ban đầu** | Không | **Không** | Có (nhân đúng tỉ lệ) |
| **Phí giao dịch** (tỉ lệ) | Không | **Có** | Có |
| **Độ trượt giá** (tỉ lệ) | Không | **Có** (cả **giá vào/ra** trên bảng) | Có |
| **MA ngắn / MA dài** (khi SMA) | **Có** | Có | Có |
| **Kỳ RSI, ngưỡng dưới/trên** (khi RSI) | **Có** | Có | Có |

**Vốn:** all-in + phí theo tỉ lệ → 1 USD hay 10.000.000 USD cùng ngày cắt, cùng %, cùng 29 lệnh (nếu SMA 20/50 + AAPL). Kết luận “thua mua-giữ N điểm %” không đổi. Chỉ đổi **Giá trị cuối**, **Lãi/Lỗ $**, **Khối lượng**.

**Phí:** trừ mỗi lần mua **và** bán. 29 lệnh ≈ 58 lần khớp. 0,1% nhẹ; **5%** cộng dồn gần phá tài khoản, trong khi mua-giữ chỉ trả phí **một lần mua** → kết luận đổi mạnh dù vẫn 29 lệnh.

**Trượt:** `giá khớp = giá mở × (1 ± trượt)`. 0,05% gần giá mở; 5% làm giá vào/ra trên bảng khác hẳn (vd. 28,91 → 30,34).

**MA / RSI:** đổi **lịch tín hiệu**. Cùng AAPL + SMA 20/50 trên ~10 năm Gold → khoảng **29** lệnh. Đổi cửa sổ (10/30, 30/80) hoặc sang RSI mới đổi số 29.

### Chiến lược RSI — từng ô nghĩa là gì

RSI (Relative Strength Index) là số **0–100** đo gần đây giá **tăng mạnh hay giảm mạnh** so với chính nó, không so với mã khác.

**Kỳ RSI · phiên** (`rsi_period`) — nhìn **bao nhiêu phiên đóng cửa** để tính RSI. Mặc định ngành là **14**. Hệ thống làm mượt tăng/giảm theo Wilder (`alpha = 1 / kỳ`).

| Kỳ | Hành vi |
|---|---|
| **2** (rất ngắn) | RSI nhảy từng phiên. Dễ xuyên ngưỡng liên tục → **nhiều lệnh**, nhiễu. |
| **14** (mặc định form) | Đủ mượt cho bar ngày. |
| **21–28** | Chậm hơn, ít tín hiệu hơn. |

Kỳ **không** phải “mua sau N phiên”. Chỉ là độ dài cửa sổ tính chỉ báo. Đổi kỳ → đường RSI khác → ngày cắt ngưỡng khác → số lệnh khác.

**Ngưỡng dưới** (mặc định 30) — RSI **xuống dưới** mức này → tín hiệu **mua** (coi là quá bán).

**Ngưỡng trên** (mặc định 70) — RSI **vượt** mức này → tín hiệu **bán** (coi là quá mua). Chỉ giữ tín hiệu lúc **vừa cắt** ngưỡng, không mua lại mỗi phiên RSI còn dưới 30.

Engine vẫn khớp **phiên sau**. Kỳ 2 + ngưỡng 30/70 trên mã biến động mạnh sẽ khác hẳn SMA 20/50 (không còn kẹt 29 lệnh).

Form **không** có khoảng ngày. API có `start_date` / `end_date` nhưng UI tab 1 không gửi.

### Số trên kết quả — cái nào “kết luận”

Đổi theo **phí/trượt/MA/RSI/mã**, không theo vốn: tổng % sinh lời, Sharpe, sụt giảm %, thắng/thua mua-giữ, số lệnh, tỷ lệ thắng, profit factor, % từng lệnh.

Đổi theo **vốn** (cùng phí/trượt/MA): vốn cuối $, PnL $, khối lượng, phí $.

---

## Tab 2 — Một mã qua nhiều giai đoạn · ngoài mẫu

Cùng mã, cùng chiến lược, **cửa sổ trượt**: học trên đoạn train (chỉ để SMA/RSI “nóng máy” trên quá khứ), **chấm trên đoạn test** chưa dùng chọn tham số. Mỗi cửa sổ so **cặp** với mua-giữ trên **đúng những phiên test đó**.

Form tab 1 **không** áp vào tab này. Tab 2 có vốn / phí / trượt / MA|RSI **riêng**, cộng:

| Ô | Đổi kết quả? | Việc gì |
|---|---|---|
| **Số ngày học (train)** | Có | Cửa sổ quá khứ trước mỗi đoạn test (mặc định 365). **Ngày lịch**, không phải số phiên: 60 ngày ≈ 40 phiên vì cuối tuần. SMA 50 cần ~50 phiên warmup từ đoạn này. |
| **Số ngày kiểm (test)** | Có | Độ dài đoạn chấm ngoài mẫu (mặc định 60) |
| **Bước trượt (step)** | Có | Dịch cửa sổ bao nhiêu ngày (mặc định 60). Bước nhỏ → nhiều cửa sổ |

**Biểu đồ trống, bảng toàn `—`, 0 lệnh:** thường vì đoạn học quá ngắn tính theo **phiên**. Trước đây máy đòi 60 phiên giao dịch trong khi ô 60 là ngày lịch → mọi cửa sổ bị loại, toast vẫn “61 cửa sổ”. Nên để train **≥ 90–180 ngày lịch** (an toàn với SMA 50). Engine đã chỉnh: ngưỡng số phiên theo ngày lịch, không còn kẹt 60 phiên cứng.

Vốn trên tab này **cũng** không đổi trung vị % / tỷ lệ cửa sổ thắng mua-giữ. Phí, trượt, SMA/RSI, train/test/step **có**.

---

## Tab 3 — Nhiều mã cùng lúc

**Không** chạy từ form tab 1 hay 2. Đọc file đã tính (`multi_symbol_walkforward*.json` / MinIO layer `backtests`).

**Logic mẫu (không ghép tay):** (1) mọi mã Bronze = vũ trụ; (2) nhóm theo hậu tố Yahoo / danh sách VN; (3) mỗi nhóm sắp theo tên, lấy **đều** tối đa 8 ô (`bước = số mã nhóm / 8`) — không random; (4) vì cả vũ trụ × ~37 cửa sổ quá chậm cho web. Demo hội đồng: chỉ khung **Mẫu này lấy thế nào** trên tab. Đổi cỡ mẫu = `--per-exchange`, chạy lại script.

| Thay trên UI | Đổi số trên tab 3? |
|---|---|
| Vốn / phí / trượt / MA trên tab 1–2 | **Không** |
| Mã trên header | **Không** (báo cáo ~102 mã / 14 nhóm) |
| Nút chiến lược SMA vs RSI | **Có** — đổi file báo cáo (SMA hoặc RSI đã chạy sẵn) |

Cấu hình lúc sinh báo cáo (script `run_multi_symbol_walkforward.py`): mẫu theo nhóm, train 365 / test 90 / step 90, phí 0,1%, trượt 0,5% (đúng bản đã lưu — xem `NGHIEN_CUU_DA_MA_WALK_FORWARD.md`). Muốn đổi phí/vốn **đa mã** phải **chạy lại script**, không bấm form web.

---

## Tóm nhanh “tôi vừa sửa ô nào”

1. Chỉ **vốn** → đô và cổ phiếu đổi; % và số lệnh **không**.
2. **Phí hoặc trượt** → % và kết luận vs mua-giữ đổi; số lệnh **không** (nếu MA/RSI/mã giữ nguyên).
3. **MA hoặc RSI hoặc mã** → số lệnh và ngày vào/ra đổi.
4. Tab **nhiều giai đoạn**: thêm train / test / bước.
5. Tab **nhiều mã**: form web **không** đụng; chỉ nút SMA/RSI chọn báo cáo có sẵn.

## Code liên quan

- Engine: `backend/app/backtesting/engine.py`
- All-in + phí: `backend/app/backtesting/portfolio.py`
- SMA / RSI: `backend/app/backtesting/strategies/`
- API: `POST /api/v1/backtests/run`, `POST /api/v1/backtests/walk-forward`, `GET /api/v1/backtests/multi-symbol-report`
- Form tab 1: `frontend/src/components/backtesting/SingleSymbolBacktest.tsx`
