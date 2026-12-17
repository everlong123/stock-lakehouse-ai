# Tài liệu Anchor — đọc gì trước

**Phản biện 21–26/12** · [Học code qua một phiên AAPL và luyện demo](ON_PHAN_BIEN.md) · [Kết quả kiểm tra ngày 18/12](audits/NGHIEM_THU_2026-12-18.md)

> **Cập nhật 17/12/2026** · [Luồng Airflow hiện tại, snapshot, kiểm thử và khôi phục](UPGRADE_PIPELINE_2026.md).

Cập nhật: 16/12/2026. Prototype khóa luận: giá → Bronze/Silver/Gold (Parquet + MinIO) → mô hình → backtest → web. Không Iceberg, không Kafka, không tin tức.

## Đọc kết quả dự báo ngày 16/12/2026

Lúc 07:41 giờ Việt Nam, 927 trong 966 mã có dự báo đủ điều kiện hiển thị cho phiên 16/12. Khi đối chiếu các phiên đã kết thúc lúc 07:20, 704 trong 1.410 lượt có biến động đúng hướng (49,93%). Mỗi lượt ứng với một mã, một mô hình và một phiên. [Số liệu và cách kiểm tra](audits/settlement_2026-12-16/README.md)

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
