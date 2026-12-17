// Mô tả tin nhắn, phiên lưu và dữ liệu lời gọi công cụ được trao đổi với AI Agent.
// Thông tin đầu vào, kết quả và lỗi tùy chọn của một lần gọi công cụ.
export interface ToolCallTrace {
  tool_name: string;
  tool_arguments: Record<string, unknown>;
  tool_result: unknown;
  error?: string | null;
}

// null nghĩa là chưa đánh giá hoặc đã bỏ phiếu.
export type Vote = "up" | "down" | null;
export type VoteReason = "symbol" | "date" | "numbers" | "intent" | "other" | null;
export interface Feedback {
  id: number;
  feedback: Vote;
  feedback_reason: VoteReason;
}

// Phản hồi hội thoại gồm nội dung, công cụ và câu hỏi gợi ý.
export interface AgentChatResponse {
  message_id: number | null;
  planner?: "gemini" | "local";
  timings?: { first_content_ms: number; total_ms: number };
  session_id: string;
  assistant_message: string;
  tools: ToolCallTrace[];
  suggested_questions?: string[];
  tool_count?: number;
  answer_source?: "local" | "llm";
}

// Một lượt hiển thị trong hội thoại, thuộc người dùng hoặc trợ lý.
export interface ChatTurn extends Partial<Feedback> {
  planner?: AgentChatResponse["planner"];
  timings?: AgentChatResponse["timings"];
  role: "user" | "assistant";
  content: string;
  tools?: ToolCallTrace[];
  suggested_questions?: string[];
  tool_count?: number;
  answer_source?: "local" | "llm";
}

/** One stored turn of a session, as the backend returns it. */
// Một lượt hội thoại được backend lưu và trả về.
export interface StoredTurn extends Feedback {
  session_id: string;
  user_message: string;
  assistant_message: string | null;
  tool_name: string | null;
  tool_arguments: string | null;
  tool_result: string | null;
  created_at: string | null;
}

/** One entry of the "past chats" list. */
// Thông tin tóm tắt của một phiên trong danh sách lịch sử.
export interface ChatSession {
  session_id: string;
  /** The first user message, truncated. A real label, not "Chat 1". */
  title: string;
  started_at: string | null;
  last_active: string | null;
  message_count: number;
}
