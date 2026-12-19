# Anki — học hệ thống Anchor

Cập nhật: 18/12/2026. Thẻ bám **code đang chạy**, không bám stack đã gỡ (Kafka, Iceberg, pipeline tin tức trong Lakehouse, XGBoost). AI Agent vẫn có công cụ RSS trực tiếp `market_news`, không lưu vào Lakehouse.

## Build

```
backend\.venv\Scripts\python.exe anki\build_all.py
```

File `.apkg` nằm ở `anki/build/`. Trong Anki: File → Import → chọn từng deck (hoặc cả thư mục). Rebuild **cập nhật** deck cũ (ID cố định), không nhân bản nếu import đè.

## 13 bộ

| # | File | Học gì | Kiểu câu |
|---|---|---|---|
| 01 | Lakehouse Medallion | Bronze/Silver/Gold, partition | là gì / vì sao / bug prefix |
| 02 | Chất lượng dữ liệu | plausibility, forming bar, gate | bẫy / lớp kiểm tra |
| 03 | Dự báo | LR ARIMA LSTM, scaler, 1 bước | so sánh / metric |
| 04 | Backtest | next-bar, phí, hold, WF | code / bẫy thua hold |
| 05 | Chỉ báo | SMA RSI MACD | công thức nhân quả |
| 06 | AI Agent | tool, không bịa, giới hạn | phạm vi |
| 07 | Lịch phiên | timezone sàn, không thứ Bảy | vì sao |
| 08 | Vận hành | MinIO, MySQL, Airflow LocalExecutor | phân vai |
| 09 | Nguồn + API | provider failover | đâu là thật |
| 10 | MySQL + sổ dự báo | bất biến sau chấm | bẫy upsert |
| 11 | Frontend | 7 trang, watchlist user | demo |
| 12 | Fundamental | P/E sổ lệnh (nếu có) | phụ |
| **13** | **Bảo vệ hội đồng** | Độ phủ, mẫu số, demo | **một hơi** |

Học **13 trước** nếu gần bảo vệ; 01–04 là xương sống.

## Cách học cho nhớ lâu

1. Đọc mặt trước, nói to 1 câu, lật. Sai → tag `le`.  
2. Thẻ `[Bẫy]` cố tình sai phổ biến — đừng học vẹt “đúng”.  
3. Thẻ `[Code]` nhớ **đường dẫn**, không thuộc cả file.  
4. Mỗi ngày 1 bộ nhỏ; hôm bảo vệ chỉ 13 + 03 + 04.

Nội dung thẻ sửa trong `anki/content/dNN_*.json` rồi chạy lại `build_all.py`.

## Ôn phần đối chiếu ngày 16/12/2026

Có 314 thẻ trong 13 bộ. Ôn bộ 03 và 11 với AZN, bộ 08 về Airflow, bộ 10 về hai phiên bản Gold và bộ 13 về độ phủ và tỷ lệ đúng hướng. [Đối chiếu ngày 16/12/2026](audits/settlement_2026-12-16/README.md)
