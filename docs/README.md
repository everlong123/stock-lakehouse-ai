# Tài liệu Anchor — đọc gì trước

**Phản biện 21–26/12** · [Học code qua một phiên AAPL và luyện demo](ON_PHAN_BIEN.md) · [Kết quả kiểm tra ngày 18/12](audits/NGHIEM_THU_2026-12-18.md)

> **Cập nhật 17/12/2026** · [Luồng Airflow hiện tại, snapshot, kiểm thử và khôi phục](UPGRADE_PIPELINE_2026.md).

Cập nhật: 18/12/2026. Prototype khóa luận: giá → Bronze/Silver/Gold (Parquet + MinIO) → mô hình → backtest → web. Không Iceberg, không Kafka và không có pipeline tin tức trong Lakehouse. AI Agent vẫn có công cụ `market_news` đọc RSS VnExpress trực tiếp, không lưu tin vào Bronze/Silver.

## Đọc kết quả dự báo ngày 16/12/2026

Lúc 07:41 giờ Việt Nam, 927 trong 966 mã có dự báo đủ điều kiện hiển thị cho phiên 16/12. Khi đối chiếu các phiên đã kết thúc lúc 07:20, 704 trong 1.410 lượt có biến động đúng hướng (49,93%). Mỗi lượt ứng với một mã, một mô hình và một phiên. [Số liệu và cách kiểm tra](audits/settlement_2026-12-16/README.md)

## Đọc theo mục đích

| Mục đích | File |
|---|---|
| Chưa biết chứng khoán / hệ thống làm gì | [HUONG_DAN_NGUOI_MOI.md](HUONG_DAN_NGUOI_MOI.md) |
| Học mục 1 từ số 0, có code, nghiệp vụ và quiz | [HOC_MUC_1_01_KIEN_TRUC_CHO_NGUOI_MOI.md](HOC_MUC_1_01_KIEN_TRUC_CHO_NGUOI_MOI.md) |
| Giáo trình mục 1 theo format 3 lớp, sơ đồ và call graph | [HOC_MUC_1_GIAI_THICH_TUNG_DONG.md](HOC_MUC_1_GIAI_THICH_TUNG_DONG.md) |
| Học luồng Bronze–Silver–Gold và pipeline | [HOC_MUC_1_02_LUONG_NGHIEP_VU_LAKEHOUSE.md](HOC_MUC_1_02_LUONG_NGHIEP_VU_LAKEHOUSE.md) |
| Học Python, FastAPI và backend | [HOC_MUC_1_03_BACKEND_PYTHON_FASTAPI.md](HOC_MUC_1_03_BACKEND_PYTHON_FASTAPI.md) |
| Học React, Docker và Airflow | [HOC_MUC_1_04_FRONTEND_DOCKER_AIRFLOW.md](HOC_MUC_1_04_FRONTEND_DOCKER_AIRFLOW.md) |
| Ôn tập mục 1 với đáp án giải thích | [HOC_MUC_1_05_QUIZ_TONG_HOP.md](HOC_MUC_1_05_QUIZ_TONG_HOP.md) |
| Học Python từ số 0 để đọc code | [HOC_CHUYEN_SAU_00_PYTHON_TU_SO_0.md](HOC_CHUYEN_SAU_00_PYTHON_TU_SO_0.md) |
| Đọc chi tiết GoldLayer, version và schema | [HOC_CHUYEN_SAU_01_LAKEHOUSE_DOC_CODE.md](HOC_CHUYEN_SAU_01_LAKEHOUSE_DOC_CODE.md) |
| Đọc API, React Query và Airflow bằng luồng thật | [HOC_CHUYEN_SAU_02_API_FRONTEND_AIRFLOW_CODE.md](HOC_CHUYEN_SAU_02_API_FRONTEND_AIRFLOW_CODE.md) |
| Học ML, backtest và AI Agent | [HOC_CHUYEN_SAU_03_ML_BACKTEST_AGENT.md](HOC_CHUYEN_SAU_03_ML_BACKTEST_AGENT.md) |
| Học SQL, MinIO, Docker và cấu hình | [HOC_CHUYEN_SAU_04_DATABASE_MINIO_DOCKER_SYNTAX.md](HOC_CHUYEN_SAU_04_DATABASE_MINIO_DOCKER_SYNTAX.md) |
| Sơ đồ ASCII / Mermaid | [SO_DO_MINH_HOA.md](SO_DO_MINH_HOA.md) |
| Cây thư mục, file nào làm gì | [BAN_DO_MA_NGUON.md](BAN_DO_MA_NGUON.md) |
| Luồng code và API | [architecture.md](architecture.md) |
| Tại sao chọn kiến trúc này (hội đồng) | [LY_DO_KIENTRUC.md](LY_DO_KIENTRUC.md) |
| Lakehouse 3 tầng | [lakehouse.md](lakehouse.md) |
| Nguồn dữ liệu | [data_sources.md](data_sources.md) |
| Kiểm tra toàn bộ lịch sử OHLCV | [ohlcv_audit_runbook.md](ohlcv_audit_runbook.md) |
| Agent (tool, giới hạn, không XGBoost) | [ai_agent.md](ai_agent.md) |
| Backtest trên web: từng tab, ô nào đổi kết quả | [backtest.md](backtest.md) |
| Walk-forward đa mã (kết quả thua hold) | [NGHIEN_CUU_DA_MA_WALK_FORWARD.md](NGHIEN_CUU_DA_MA_WALK_FORWARD.md) |
| Giải trình dài (bảo vệ) | [HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md](HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md) |
| Audit / sửa lỗi 19/11/2026 | [audits/](audits/) |

Chạy máy: [README.md](../README.md) ở gốc repo, không lặp lại ở đây.

## Không còn trong triển khai

Kafka, Iceberg, pipeline tin tức trong Lakehouse, WebSocket streaming, XGBoost. Gặp chữ đó trong bản cũ = lịch sử đã gỡ. Công cụ RSS trực tiếp của AI Agent được mô tả riêng trong [ai_agent.md](ai_agent.md).

## Audit

Các file `audits/*2026-11-19*` là **ảnh chụp một ngày sửa lỗi**, không phải trạng thái runtime hôm nay. Quality gate trên máy live có thể `failed` (ví dụ mã ACH lệch tầng).
