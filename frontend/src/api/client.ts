import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  // The backend enforces its own deadline (AGENT_REQUEST_TIMEOUT_SECONDS,
  // currently 75s) and returns a 504 with an actionable message when a
  // request exceeds it. This client-side ceiling is deliberately a little
  // higher so the server's clearer message wins the race - if the server
  // answers at 76s we want the user's screen to show the server's
  // explanation, not this generic abort.
  timeout: 90000,
});

export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  message: string | null;
}

export function isBackendOffline(error: unknown): boolean {
  return axios.isAxiosError(error) && !error.response;
}

export function isTimeout(error: unknown): boolean {
  return axios.isAxiosError(error) && error.code === "ECONNABORTED";
}

export function errorMessage(error: unknown, fallback: string): string {
  // A timeout is NOT an offline backend: the request reached the server but
  // the answer took too long. Reporting it as "cannot connect" sent users
  // hunting for a networking bug that did not exist.
  if (isTimeout(error)) {
    return "Yêu cầu mất quá lâu (>90s) nên đã bị hủy. Backend vẫn đang xử lý — thử lại hoặc rút gọn câu hỏi.";
  }
  if (isBackendOffline(error)) return "Cannot connect to backend API.";
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as
      | { message?: string; detail?: unknown }
      | undefined;
    // Prefer the server's own message: a 504 from the agent service carries
    // a specific, actionable explanation that is more useful than the
    // generic axios text.
    if (payload?.message) return payload.message;
    const detail = validationDetail(payload?.detail);
    if (detail) return detail;
    return error.message || fallback;
  }
  return fallback;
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
export function validationDetail(detail: unknown): string | null {
  if (!detail) return null;
  if (typeof detail === "string") return detail.trim() || null;
  if (!Array.isArray(detail)) return null;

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
