# Mục 10 — Docker và triển khai

| File | Cụm kiến thức |
|---|---|
| `01_compose_services.md` | Service, profile, depends_on và container |
| `02_network_ports_endpoints.md` | Network, DNS service, host/container port và endpoint |
| `03_volumes_persistence_env.md` | Volume, bind mount, environment variables và secrets |
| `04_healthcheck_orchestration.md` | Healthcheck, Airflow, DockerOperator và local/cron mode |
| `05_local_run_debug_quiz.md` | Chạy local, kiểm tra trạng thái và phản biện triển khai |

Mỗi file kiến thức có đủ sáu mục: tóm tắt; mental model/luồng; bản đồ code/pattern; trade-off; điểm gãy/câu hỏi; 15 quiz.

## Stack runtime hiện tại

```text
Windows host:
  Vite/React :5173
  FastAPI    :8000

WSL2/Docker:
  MySQL      host :3307 → container :3306
  MinIO      :9000 API / :9001 console, host network
  Airflow    :8088
  batch      DockerOperator dùng backend image
```

## Cảnh báo phạm vi

- Profiles `infra`, `app`, `all`, `orchestration`, `cron` có semantics khác nhau.
- Airflow là scheduler hiện tại; cron profile là phương án thay thế, không chạy cùng Airflow.
- MySQL/MinIO persistence nằm trên WSL bind mounts hiện tại.
- Environment variable cấu hình endpoint/credential/runtime; không hardcode secret vào frontend.
- Healthcheck của MySQL/backend/frontend khác với quality status của dữ liệu.
