import { api, ApiEnvelope } from "@/api/client";
import { AgentChatResponse, ChatSession, StoredTurn } from "@/types/agent";

function chatAccess() {
  const storageKey = "anchorChatOwner";
  let token = localStorage.getItem(storageKey);
  if (!token) {
    token = crypto.randomUUID();
    localStorage.setItem(storageKey, token);
  }
  return { headers: { "X-Anchor-Chat": token } };
}

// Gửi nội dung và mã phiên; mã cổ phiếu có thể không được cung cấp.
// Gửi tin nhắn cùng mã phiên để backend nối lượt trả lời vào đúng cuộc trò chuyện.
export async function sendChat(sessionId: string, message: string, symbol?: string) {
  const { data } = await api.post<ApiEnvelope<AgentChatResponse>>("/agent/chat", {
    session_id: sessionId,
    message,
    symbol,
  }, chatAccess());
  return data.data;
}

// Lấy các lượt hội thoại đã lưu theo mã phiên.
// Tải các lượt đã lưu để mở lại phiên được chọn.
export async function fetchChatHistory(sessionId: string) {
  const { data } = await api.get<ApiEnvelope<StoredTurn[]>>(`/agent/history/${sessionId}`, chatAccess());
  return data.data;
}

/**
 * Every past chat session, newest activity first.
 *
 * WHY: the chat page needs a "past chats" list so a conversation survives
 * closing the tab. The backend already stores every turn in MySQL.
 */
// Lấy danh sách phiên để hiển thị lịch sử hội thoại.
export async function fetchChatSessions(): Promise<ChatSession[]> {
  const { data } = await api.get<ApiEnvelope<ChatSession[]>>("/agent/sessions", chatAccess());
  return data.data;
}

/** Delete a whole chat session. Returns the number of turns removed. */
// Xóa phiên và trả về số lượt hội thoại đã xóa.
export async function deleteChatSession(sessionId: string): Promise<number> {
  const { data } = await api.delete<ApiEnvelope<{ deleted: number }>>(
    `/agent/sessions/${sessionId}`, chatAccess(),
  );
  return data.data.deleted;
}

/** Delete a single turn from a chat session. */
// Xóa một lượt hội thoại theo mã định danh.
export async function deleteChatMessage(messageId: number): Promise<number> {
  const { data } = await api.delete<ApiEnvelope<{ deleted: number }>>(
    `/agent/messages/${messageId}`, chatAccess(),
  );
  return data.data.deleted;
}

// Lấy dữ liệu dashboard; chỉ gửi ngày bắt đầu khi được cung cấp.
// Tải gói dữ liệu tổng hợp thay vì yêu cầu từng chỉ số từ trình duyệt.
export async function fetchDashboard(symbol: string, start?: string) {
  const { data } = await api.get<ApiEnvelope<Record<string, unknown>>>(
    `/dashboard/${symbol}`,
    { params: start ? { start } : {} },
  );
  return data.data;
}

// Lấy trạng thái hiện tại của hệ thống.
export async function fetchSystemStatus() {
  const { data } = await api.get<ApiEnvelope<Record<string, unknown>>>("/system/status");
  return data.data;
}

// Chạy pipeline cho một mã với thời gian chờ dài; trạng thái lỗi được chuyển thành ngoại lệ.
// Chuyển mã và khung nến sang API pipeline để xử lý trên máy chủ.
export async function runPipeline(symbol: string, interval: string) {
  const { data } = await api.post<{ status: string; errors: string[] }>(
    "/pipeline/run",
    { symbols: [symbol], interval, lookback_days: 120 },
    { timeout: 240000 },
  );
  if (data.status !== "success") {
    throw new Error(data.errors?.[0] || `Pipeline ${data.status}`);
  }
  return data;
}
