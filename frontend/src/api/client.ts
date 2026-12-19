// Axios cung cấp công cụ gửi yêu cầu HTTP và nhận diện lỗi từ máy chủ.
import axios from "axios";
import { storedLocale, t } from "@/lib/i18n";

// Tạo một cấu hình dùng chung cho các yêu cầu đến API backend.
// Dùng một cấu hình Axios chung cho các nhóm API.
export const api = axios.create({
  // Ưu tiên địa chỉ từ biến môi trường; dùng đường dẫn tương đối khi chưa cấu hình.
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  // The backend enforces its own deadline (AGENT_REQUEST_TIMEOUT_SECONDS,
  // currently 75s) and returns a 504 with an actionable message when a
  // request exceeds it. This client-side ceiling is deliberately a little
  // higher so the server's clearer message wins the race - if the server
  // answers at 76s we want the user's screen to show the server's
  // explanation, not this generic abort.
  timeout: 90000,
});

// Mô tả cấu trúc phản hồi chung; T là kiểu dữ liệu cụ thể của từng API.
export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  message: string | null;
}

// Không có phản hồi Axios thường biểu thị lỗi kết nối; thời gian chờ được xét riêng.
export function isBackendOffline(error: unknown): boolean {
  return axios.isAxiosError(error) && !error.response;
}

// Mã ECONNABORTED cho biết yêu cầu Axios đã vượt thời gian chờ.
export function isTimeout(error: unknown): boolean {
  return axios.isAxiosError(error) && error.code === "ECONNABORTED";
}

// Chọn thông báo phù hợp theo loại lỗi, ưu tiên nội dung cụ thể từ backend.
// Chọn thông báo có thể hiển thị từ lỗi HTTP hoặc thông báo dự phòng.
export function outsideSnapshot(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === 422 &&
    /outside approved snapshot/i.test(error.response.data?.message ?? "");
}

export function errorMessage(error: unknown, fallback: string): string {
  // A timeout is NOT an offline backend: the request reached the server but
  // the answer took too long. Reporting it as "cannot connect" sent users
  // hunting for a networking bug that did not exist.
  if (isTimeout(error)) return t("common.timeout", storedLocale());
  if (isBackendOffline(error)) return t("common.offline", storedLocale());
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as
      | { message?: string; detail?: unknown }
      | undefined;
    const serverMessage = payload?.message;
    // A symbol can be valid in the search universe while absent from the
    // currently published lakehouse snapshot. The snapshot hash is useful
    // for system diagnostics, but it is noise for a reader trying to choose
    // a stock. Keep the backend contract intact and turn only this known
    // domain error into an actionable, reader-facing message.
    if (outsideSnapshot(error)) {
      return snapshotCoverageMessage(fallback);
    }
    // Prefer the server's own message: a 504 from the agent service carries
    // a specific, actionable explanation that is more useful than the
    // generic axios text.
    if (serverMessage) return serverMessage;
    const detail = validationDetail(payload?.detail);
    if (detail) return detail;
    return error.message || fallback;
  }
  return fallback;
}

function snapshotCoverageMessage(fallback: string): string {
  const english = /\b(cannot|could|unable|failed|error|load|request|backend|forecast|prices|data)\b/i.test(fallback);
  return english
    ? "This symbol is not included in the currently published data snapshot. Choose another symbol or check System status."
    : "Mã này chưa nằm trong phiên dữ liệu đang được phê duyệt. Hãy chọn mã khác hoặc kiểm tra trạng thái dữ liệu trong Hệ thống.";
}

/**
 * Turn FastAPI's 422 `detail` into one sentence a reader can act on.
 *
 * WHY THIS EXISTS
 * ---------------
 * FastAPI answers a request-validation failure with HTTP 422 and a
 * `detail` ARRAY of error objects:
 *
 *     [{"loc": ["body", "short_window"], "msg": "..."}, ...]
 *
 * The client's error handler only looked at `message`, so the array was
 * dropped and the reader saw the useless text "Request failed with status
 * code 422" - with no field named and nothing to change.
 *
 * Two shapes have to be handled:
 *
 * 1. A FIELD error - `loc` ends with the field name, `msg` says what is
 *    wrong with it. These are the useful ones.
 * 2. A MODEL error - the cross-field rule ("short must be shorter than
 *    long") raised by a model validator. Its `loc` is empty, because it
 *    is about the request as a whole. The message still explains the
 *    rule, so it is kept as-is.
 *
 * The result is the joined set of the messages, so a request that breaks
 * three rules names all three.
 */
// Chuyển chi tiết lỗi kiểm tra dữ liệu của FastAPI thành chuỗi dễ hiển thị.
// Gộp thông báo kiểm tra đầu vào thành chuỗi để hiển thị trong biểu mẫu.
export function validationDetail(detail: unknown): string | null {
  // Bỏ qua giá trị rỗng, giữ chuỗi hợp lệ và chỉ xử lý tiếp khi là mảng.
  if (!detail) return null;
  if (typeof detail === "string") return detail.trim() || null;
  if (!Array.isArray(detail)) return null;

  // Trích thông báo từ từng phần tử, loại bỏ tiền tố thừa và giá trị không hợp lệ.
  const messages = detail
    .map((item) => {
      if (typeof item === "string") return item;
      if (!item || typeof item !== "object") return null;
      const record = item as { msg?: unknown; loc?: unknown };
      const message = typeof record.msg === "string" ? record.msg : null;
      if (!message) return null;
      // Pydantic prefixes a model-validator message with "Value error, ".
      // The prefix adds nothing for the reader.
      return message.replace(/^Value error,\s*/, "");
    })
    .filter((value): value is string => Boolean(value));

  if (!messages.length) return null;
  // The same rule can be reported twice; the reader does not need it twice.
  return Array.from(new Set(messages)).join(" · ");
}
