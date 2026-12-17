import { api, ApiEnvelope } from "@/api/client";
import { AgentChatResponse, ChatSession, Feedback, StoredTurn, Vote, VoteReason } from "@/types/agent";

// Lấy mã nhận diện của trình duyệt hoặc tạo mã mới. Gửi mã này trong tiêu đề HTTP để API tìm lịch sử của đúng người dùng.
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
export async function sendChat(sessionId: string, message: string, symbol?: string,
  onEvidence?: (text: string) => void): Promise<AgentChatResponse> {
  const response = await fetch(api.getUri({ url: "/agent/chat/stream" }), {
    method: "POST",
    headers: { ...chatAccess().headers, "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message, symbol }),
    signal: AbortSignal.timeout(90000),
  });
  if (!response.ok || !response.body) throw new Error("Không thể mở luồng phản hồi của Anchor.");
  // Phản hồi đến thành nhiều phần. TextDecoderStream ghép các byte thành chữ, kể cả khi một ký tự tiếng
  // Việt nằm ở ranh giới giữa hai phần.
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const lines = (pending + value).split("\n");
      // Mỗi sự kiện JSON kết thúc bằng một dấu xuống dòng. Giữ mẩu cuối lại để nối với phần dữ liệu tiếp
      // theo.
      pending = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw new Error(event.error);
        // ?.(…) chỉ gọi hàm nhận bằng chứng nếu nơi gọi đã truyền hàm đó. Sự kiện data phía sau chứa câu
        // trả lời hoàn chỉnh.
        if (event.evidence) onEvidence?.(event.evidence);
        if (event.data) return event.data;
      }
    }
    throw new Error("Phản hồi của Anchor bị gián đoạn.");
  } finally {
    reader.releaseLock();
  }
}

// Dùng cùng định danh với lịch sử. Chỉ gửi trạng thái và lý do, không gửi lại câu hỏi.
export async function rateAnswer(id: number, feedback: Vote, reason: VoteReason = null) {
  const { data } = await api.put<ApiEnvelope<Feedback>>(
    `/agent/messages/${id}/feedback`, { feedback, reason }, chatAccess(),
  );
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
