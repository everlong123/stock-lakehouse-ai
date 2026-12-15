# Tài liệu Anchor — đọc gì trước

Cập nhật: 10/12/2026. Prototype khóa luận: giá → Bronze/Silver/Gold (Parquet + MinIO) → mô hình → backtest → web. Không Iceberg, không Kafka, không tin tức.

## Đọc theo mục đích

| Mục đích | File |
|---|---|
| Chưa biết chứng khoán / hệ thống làm gì | [HUONG_DAN_NGUOI_MOI.md](HUONG_DAN_NGUOI_MOI.md) |
| Sơ đồ ASCII / Mermaid | [SO_DO_MINH_HOA.md](SO_DO_MINH_HOA.md) |
| Cây thư mục, file nào làm gì | [BAN_DO_MA_NGUON.md](BAN_DO_MA_NGUON.md) |
| Luồng code và API | [architecture.md](architecture.md) |
| Tại sao chọn kiến trúc này (hội đồng) | [LY_DO_KIENTRUC.md](LY_DO_KIENTRUC.md) |
| Lakehouse 3 tầng | [lakehouse.md](lakehouse.md) |
| Nguồn dữ liệu | [data_sources.md](data_sources.md) |
| Agent (tool, giới hạn, không XGBoost) | [ai_agent.md](ai_agent.md) |
| Backtest trên web: từng tab, ô nào đổi kết quả | [backtest.md](backtest.md) |
| Walk-forward đa mã (kết quả thua hold) | [NGHIEN_CUU_DA_MA_WALK_FORWARD.md](NGHIEN_CUU_DA_MA_WALK_FORWARD.md) |
| Giải trình dài (bảo vệ) | [HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md](HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md) |
| Audit / sửa lỗi 19/11/2026 | [audits/](audits/) |

Chạy máy: [README.md](../README.md) ở gốc repo, không lặp lại ở đây.

## Không còn trong triển khai

Kafka, Iceberg, tin tức, WebSocket streaming, XGBoost. Gặp chữ đó trong bản cũ = lịch sử đã gỡ.

## Audit

Các file `audits/*2026-11-19*` là **ảnh chụp một ngày sửa lỗi**, không phải trạng thái runtime hôm nay. Quality gate trên máy live có thể `failed` (ví dụ mã ACH lệch tầng).
