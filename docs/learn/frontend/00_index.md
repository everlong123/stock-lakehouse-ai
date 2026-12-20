# Mục 9 — Frontend React

| File | Cụm kiến thức |
|---|---|
| `01_router_components.md` | React component, React Router và lazy page |
| `02_api_client_query_state.md` | Axios client, React Query, query key và state |
| `03_forecasting_page.md` | Forecasting page, published data và loading/error |
| `04_system_trace.md` | System Status, Quality Gate và Session Trace |
| `05_frontend_debug_quiz.md` | Luồng UI tổng hợp và phản biện |

Mỗi file kiến thức có đủ sáu mục: tóm tắt; mental model/luồng; bản đồ code/pattern; trade-off; điểm gãy/câu hỏi; 15 quiz.

## Luồng cốt lõi

```text
App.tsx route
  → lazy page component
  → useState/useMarket/useQuery
  → api module + Axios
  → ApiEnvelope response
  → loading / error / data state
  → chart/table/status component
```

## Phạm vi

Tập trung vào luồng giao diện và gọi API, không đi sâu CSS. Cần biết:

- React Router nối path với page.
- `React.lazy`/`Suspense` tải page khi cần.
- TanStack Query quản lý request/cache/retry/stale state.
- Query key phải chứa mọi input ảnh hưởng response.
- Loading/error/empty/partial data phải hiển thị khác nhau.
- Session Trace là màn hình đọc lineage, không tự sửa dữ liệu.
