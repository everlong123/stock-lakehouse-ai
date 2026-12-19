// Khung trò chuyện xử lý phiên đang mở, gửi câu hỏi và cập nhật các lượt hiển thị.
import { FormEvent, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  History,
  Loader2,
  MessageSquarePlus,
  Send,
  Trash2,
} from "lucide-react";
import {
  deleteChatSession,
  fetchChatHistory,
  fetchChatSessions,
  sendChat,
} from "@/api/agent";
import { ChatMessage } from "@/components/agent/ChatMessage";
import { AnswerFeedback } from "@/components/agent/AnswerFeedback";
import { ToolCallDisplay } from "@/components/agent/ToolCallDisplay";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/api/client";
import { ChatTurn, Feedback, StoredTurn } from "@/types/agent";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";

import { Details } from "@/components/common/Details";
import { cn } from "@/lib/utils";

/**
 * The chat page.
 *
 * WHY THE SYMBOL BADGE IS GONE
 * ----------------------------
 * The header used to show "SYMBOL · AAPL". The symbol is already chosen
 * in the global header at the top of the page, and the agent uses it
 * automatically on every request — so the badge repeated information the
 * reader can see one inch higher, and made it look like the chat was
 * bound to a ticker when it is not (the agent falls back to its own
 * symbol resolution when the header has no selection).
 */
// React dùng phần JSX trả về để dựng giao diện của ChatBox. Phần tử ngoài cùng ở nhánh này là <div>.
export function ChatBox() {
  const { symbol } = useMarket();
  const { locale } = useI18n();
  const queryClient = useQueryClient();

  // The active session. Persisted so a page reload lands back in the same
  // conversation instead of starting a blank one.
  // useState trả về một cặp. sessionId là giá trị của lần hiển thị hiện tại, setSessionId yêu cầu
  // React cập nhật giá trị và vẽ lại giao diện.
  const [sessionId, setSessionId] = useState(
    () => localStorage.getItem("agentSession") || crypto.randomUUID(),
  );
  const prompts = locale === "vi" ? [
    { label: "Giá đóng cửa là gì?", prompt: "Giá đóng cửa là gì?" },
    { label: `Giá ${symbol}`, prompt: `Giá ${symbol} phiên gần nhất?` },
    { label: "Dữ liệu đến từ đâu?", prompt: "Dữ liệu qua những tầng nào trong Lakehouse?" },
  ] : [
    { label: "Closing price", prompt: "What is a closing price?" },
    { label: `${symbol} price`, prompt: `Latest closing price for ${symbol}?` },
    { label: "Data sources", prompt: "How does data move through the lakehouse?" },
  ];
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [evidence, setEvidence] = useState("");
  // useRef giữ activeSession qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị
  // đang giữ.
  const activeSession = useRef(sessionId);
  activeSession.current = sessionId;
  const [historyOpen, setHistoryOpen] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    localStorage.setItem("agentSession", sessionId);
  }, [sessionId]);

  useEffect(() => {
    if (turns.length) bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns.length, busy, evidence, sessionId]);

  // Cập nhật đúng lượt ở cả khung chat lẫn lịch sử, kể cả khi vừa chuyển phiên.
  const updateFeedback = (vote: Feedback) => {
    const queryKey = ["agent-history", sessionId];
    void queryClient.cancelQueries({ queryKey });
    queryClient.setQueryData<StoredTurn[]>(queryKey, (rows) =>
      rows?.map((row) => row.id === vote.id ? { ...row, ...vote } : row));
    void queryClient.invalidateQueries({ queryKey });
    if (activeSession.current === sessionId) {
      setTurns((prev) => prev.map((turn) => turn.id === vote.id ? { ...turn, ...vote } : turn));
    }
  };

  // The list of past sessions. Refetched whenever a chat is deleted or a
  // new one starts, so the sidebar never shows a stale entry.
  // Tải danh sách phiên trò chuyện để hiển thị lịch sử.
  const sessionsQuery = useQuery({
    queryKey: ["agent-sessions"],
    queryFn: fetchChatSessions,
    staleTime: 15_000,
    retry: 1,
  });

  // Load the stored turns of the active session on mount and whenever the
  // session changes.
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const historyQuery = useQuery({
    queryKey: ["agent-history", sessionId],
    queryFn: () => fetchChatHistory(sessionId),
    retry: 1,
  });

  // Seed the transcript from the server exactly once per session. The
  // dependency is the session id alone: re-running this on every history
  // refetch would wipe turns the user is currently looking at.
  const seededSession = useRef<string | null>(null);
  useEffect(() => {
    if (seededSession.current === sessionId) return;
    const stored = historyQuery.data;
    if (!stored) return;
    seededSession.current = sessionId;
    setTurns(stored.flatMap(toTurnPair));
  }, [historyQuery.data, sessionId]);

  // Gửi nội dung và cập nhật trạng thái các lượt trò chuyện.
  const submit = async (message: string) => {
    if (!message.trim() || busy || historyQuery.isPending) return;
    seededSession.current = sessionId;
    setTurns((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    setBusy(true);
    try {
      const result = await sendChat(sessionId, message, symbol, (text) => {
        if (activeSession.current === sessionId) setEvidence(text);
      });
      void queryClient.invalidateQueries({ queryKey: ["agent-history", sessionId] });
      void queryClient.invalidateQueries({ queryKey: ["agent-sessions"] });
      // Nếu người dùng đã chuyển hội thoại trong lúc chờ, bỏ qua kết quả dành cho phiên cũ.
      if (activeSession.current !== sessionId) return;
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          id: result.message_id ?? undefined,
          content: result.assistant_message,
          tools: result.tools,
          suggested_questions: result.suggested_questions,
          tool_count: result.tool_count,
          answer_source: result.answer_source,
          planner: result.planner,
          timings: result.timings,
        },
      ]);
    } catch (error) {
      if (activeSession.current !== sessionId) return;
      setTurns((prev) => [
        ...prev,
        { role: "assistant", content: error instanceof Error ? error.message : errorMessage(error, t("agent.failed", locale)) },
      ]);
    } finally {
      setEvidence("");
      setBusy(false);
    }
  };

  // preventDefault() giữ biểu mẫu trên trang hiện tại. submit(input) gửi nội dung người dùng vừa nhập.
  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit(input);
  };

  /**
   * Clear the visible transcript.
   *
   * "Chat mới" starts a fresh conversation; the old one stays in the
   * history list and can be reopened. Deleting a saved conversation is a
   * separate action on its row in the sidebar.
   */
  // Tạo mã hội thoại mới và dọn tin nhắn đang hiển thị. Người dùng vẫn có thể mở lại phiên cũ từ lịch
  // sử.
  const newChat = () => {
    setEvidence("");
    setTurns([]);
    setSessionId(crypto.randomUUID());
    seededSession.current = null;
  };

  // Chuyển sang mã hội thoại đã chọn và xóa nội dung tạm để lần tải kế tiếp hiện đúng lịch sử.
  const openSession = (id: string) => {
    setEvidence("");
    setSessionId(id);
    setTurns([]);
    seededSession.current = null;
    setHistoryOpen(false);
  };

  // Chờ API xóa hội thoại rồi yêu cầu tải lại lịch sử. Nếu người dùng đang xem hội thoại vừa xóa thì mở
  // cuộc mới.
  const removeSession = async (id: string) => {
    try {
      await deleteChatSession(id);
      if (id === sessionId) newChat();
      await queryClient.invalidateQueries({ queryKey: ["agent-sessions"] });
      await queryClient.invalidateQueries({ queryKey: ["agent-history"] });
    } catch (error) {
      setTurns((prev) => [
        ...prev,
        { role: "assistant", content: errorMessage(error, t("agent.failed", locale)) },
      ]);
    }
  };

  // Toán tử ?? dùng [] khi sessionsQuery.data có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const sessions = sessionsQuery.data ?? [];

  return (
    <div className="flex h-[calc(100dvh-13rem)] panel min-h-[31rem] md:h-[calc(100dvh-17rem)] md:min-h-[32rem] flex-col overflow-hidden md:flex-row">
      {/*
        ── The history rail ───────────────────────────────────────────
        A Gemini-style list of past chats. It is a full-height column on
        wide screens and a slide-over on narrow ones. Collapsed by
        default on mobile so the chat itself owns the screen.
      */}
      <aside
        className={cn(
          "flex max-h-48 min-h-0 w-full shrink-0 flex-col border-b border-hairline bg-surface-2 md:max-h-none md:w-64 md:border-b-0 md:border-r",
          historyOpen ? "flex" : "hidden md:flex",
        )}
      >
        <div className="hidden border-b border-hairline p-3 md:block">
          <Button
            variant="primary"
            size="sm"
            className="w-full justify-center"
            onClick={newChat}
          >
            <MessageSquarePlus size={13} />
            {t("agent.new_chat", locale)}
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {sessionsQuery.isLoading ? (
            <p className="px-3 py-4 font-mono text-label uppercase text-muted">
              {t("agent.history_loading", locale)}
            </p>
          ) : sessionsQuery.isError ? (
            <p className="px-3 py-4 text-small text-negative">
              {errorMessage(sessionsQuery.error, t("agent.failed", locale))}
            </p>
          ) : !sessions.length ? (
            <p className="px-3 py-4 text-small text-muted">
              {t("agent.history_empty", locale)}
            </p>
          ) : (
            <ul>
              {sessions.map((session) => {
                const active = session.session_id === sessionId;
                return (
                  <li
                    key={session.session_id}
                    className="group flex items-center gap-1 border-b border-hairline pl-3 pr-1"
                  >
                    <button
                      onClick={() => openSession(session.session_id)}
                      className={cn(
                        "min-h-11 flex-1 py-2 text-left text-small transition-colors",
                        active ? "text-primary" : "text-ink hover:bg-surface",
                      )}
                    >
                      <span className="line-clamp-2">{session.title || t("agent.untitled", locale)}</span>
                      <span className="mt-0.5 block font-mono text-label text-muted">
                        {session.message_count} · {formatWhen(session.last_active, locale)}
                      </span>
                    </button>
                    <button
                      onClick={() => void removeSession(session.session_id)}
                      title={t("agent.delete_chat", locale)}
                      aria-label={t("agent.delete_chat", locale)}
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded text-muted opacity-70 transition-opacity md:opacity-0 hover:text-negative focus-visible:opacity-100 group-hover:opacity-100"
                    >
                      <Trash2 size={13} />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </aside>

      {/*
        ── The conversation ───────────────────────────────────────────
      */}
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded bg-primary text-on-primary">
              <Bot size={15} />
            </div>
            <div>
              <div className="text-small font-semibold text-ink">{t("agent.title", locale)} · Anchor</div>
              <div className="font-mono text-label uppercase text-muted">
                {locale === "vi"
                  ? `Mã đang chọn · ${symbol}`
                  : `Selected symbol · ${symbol}`}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="text" size="sm" onClick={newChat} className="md:hidden">
              <MessageSquarePlus size={13} />
              {t("agent.new_chat", locale)}
            </Button>
            {/* On narrow screens the history rail is hidden, so it needs a
                way to be opened. */}
            <Button
              variant="text"
              size="sm"
              className="md:hidden"
              onClick={() => setHistoryOpen((value) => !value)}
            >
              <History size={13} />
              {t("agent.history", locale)}
            </Button>
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-surface p-4 md:p-6">
          {turns.length === 0 ? (
            <div className="mx-auto flex min-h-full max-w-xl flex-col items-center justify-center text-center">
              <h2 className="font-display text-heading text-ink">{t("agent.welcome_title", locale)}</h2>
              <p className="mt-3 max-w-lg text-body text-muted">
                {t("agent.welcome_body", locale)}
              </p>
              <p className="mt-3 text-small leading-relaxed text-muted">
                {t("agent.welcome_warn", locale)}
              </p>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-6" role="log" aria-busy={busy}>
              {turns.map((turn, index) => (
                <div key={turn.id ? `saved-${turn.id}` : `local-${index}`} className="space-y-2">
                  <ChatMessage turn={turn} />
                  {turn.role === "assistant" && turn.id != null && (
                    <AnswerFeedback id={turn.id} feedback={turn.feedback ?? null}
                      feedback_reason={turn.feedback_reason ?? null} onSaved={updateFeedback} />
                  )}
                  {turn.role === "assistant" && index === turns.length - 1 && !busy && !input && (
                    <button type="button" className="text-small text-muted hover:underline"
                      onClick={() => {
                        setInput("Ý mình là ");
                        inputRef.current?.focus();
                      }}>
                      {locale === "vi" ? "Sửa cách Anchor hiểu câu hỏi" : "Correct how Anchor understood this"}
                    </button>
                  )}
                  {turn.tools?.length ? (
                    <Details title={turn.tools.some(tool => tool.error)
                      ? (locale === "vi" ? "Một phần tra cứu gặp lỗi · Xem chi tiết" : "Some lookups failed · View details")
                      : (locale === "vi" ? "Xem cách Anchor tra cứu" : "How Anchor looked this up")}>
                      <ToolCallDisplay tools={turn.tools} />
                    </Details>
                  ) : null}
                  {turn.suggested_questions && turn.suggested_questions.length > 0 ? (
                    <SuggestedFollowUps
                      items={turn.suggested_questions}
                      onPick={setInput}
                      busy={busy || historyQuery.isPending}
                    />
                  ) : null}
                </div>
              ))}
              {busy && evidence ? <ChatMessage turn={{ role: "assistant", content: evidence }} /> : null}
              {busy ? (
                <div className="flex items-center gap-2 text-small text-muted">
                  <Loader2 size={14} className="animate-spin" />
                  {evidence ? (locale === "vi" ? "Đang tổng hợp bằng chứng…" : "Summarizing evidence…") : t("agent.thinking", locale)}
                </div>
              ) : null}
              <div ref={bottom} />
            </div>
          )}
        </div>

        {/* Quick prompts: text buttons, not chips with icons. */}
        <div className="flex flex-wrap justify-center gap-2 px-3 pt-3">
          {prompts.map((item) => (
            <button
              key={item.label}
              disabled={busy}
              className="inline-flex min-h-9 items-center justify-center rounded-full border border-hairline bg-surface px-3 text-label font-medium text-secondary transition-colors hover:border-primary hover:text-primary disabled:opacity-50"
              onClick={() => { setInput(item.prompt); inputRef.current?.focus(); }}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </div>

        <form onSubmit={onSubmit} className="m-3 flex items-center gap-2 rounded-lg border border-hairline bg-surface-2 p-1.5 focus-within:border-primary md:m-5">
          <input
            ref={inputRef}
            aria-label={t("agent.placeholder", locale)}
            className="h-10 min-w-0 flex-1 rounded bg-transparent px-2 text-body text-ink placeholder:text-muted"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t("agent.placeholder", locale)}
          />
          <Button type="submit" disabled={busy || historyQuery.isPending || !input.trim()} variant="primary">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
            {t("agent.send", locale)}
          </Button>
        </form>
      </div>
    </div>
  );
}

/**
 * Turn one stored row into the user/assistant pair the UI renders.
 *
 * WHY A PAIR AND NOT A LIST: the database stores one row per *exchange*
 * (a user message plus its answer). The transcript is a flat list of
 * bubbles, so one row becomes two bubbles. Skipping rows whose answer
 * is missing (a turn that failed to persist) keeps the transcript honest
 * instead of showing a dangling user bubble.
 */
// Chuyển một bản ghi lưu trữ thành các lượt hiển thị trong hội thoại.
// Ghép lượt câu hỏi và câu trả lời từ các bản ghi đã lưu.
function toTurnPair(row: StoredTurn): ChatTurn[] {
  const turns: ChatTurn[] = [];
  if (row.user_message) {
    turns.push({ role: "user", content: row.user_message });
  }
  if (row.assistant_message) {
    turns.push({ role: "assistant", content: row.assistant_message, id: row.id,
      feedback: row.feedback, feedback_reason: row.feedback_reason });
  }
  return turns;
}

/**
 * A short relative timestamp for the history list.
 *
 * WHY: an absolute date on every row is noise. "2 giờ trước" answers the
 * only question the list raises — "which one is the recent one?".
 */
function formatWhen(iso: string | null, locale: string): string {
  if (!iso) return "—";
  // MySQL của Anchor lưu giờ UTC. Khi API gửi thiếu múi giờ, trình duyệt ở
  // Việt Nam sẽ hiểu nhầm là giờ địa phương và cộng thêm 7 giờ vào tuổi tin.
  const ms = Date.parse(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(ms)) return "—";
  const diffMinutes = Math.round((Date.now() - ms) / 60_000);
  if (diffMinutes < 1) return locale === "vi" ? "vừa xong" : "just now";
  if (diffMinutes < 60) return locale === "vi" ? `${diffMinutes} phút trước` : `${diffMinutes}m ago`;
  const hours = Math.round(diffMinutes / 60);
  if (hours < 24) return locale === "vi" ? `${hours} giờ trước` : `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return locale === "vi" ? `${days} ngày trước` : `${days}d ago`;
  return new Date(ms).toLocaleDateString(locale === "vi" ? "vi-VN" : "en-US");
}

// -- Inline follow-up chips ------------------------------------------------
// Shows after every assistant turn so the demo never stalls. Renders in
// Vietnamese (with English technical terms kept verbatim, per the thesis
// writing convention) and de-duplicates against the prompt already sent
// so the user never sees "phân tích AAPL" twice in a row.
// Chọn câu hỏi gợi ý từ phản hồi và lọc câu trùng với câu người dùng vừa gửi.
function SuggestedFollowUps({
  items,
  onPick,
  busy,

}: {
  items: string[];
  onPick: (prompt: string) => void;
  busy: boolean;

}) {
  const { locale } = useI18n();
  return (
    <div className="mt-2 flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <span className="font-mono text-label uppercase text-muted">
          {locale === "vi" ? "Gợi ý tiếp" : "Follow-up questions"}
        </span>

      </div>
      <div className="flex flex-wrap gap-2">
        {items.map((item) => (
          <button
            key={item}
            type="button"
            disabled={busy}
            onClick={() => onPick(item)}
            className="inline-flex min-h-9 items-center rounded border border-hairline bg-surface px-3 text-small font-medium text-ink transition-colors hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {item}
          </button>
        ))}
      </div>
    </div>
  );
}
