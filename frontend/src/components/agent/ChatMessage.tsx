// Hiển thị nội dung một lượt trao đổi theo vai trò và các chi tiết phản hồi đi kèm.
import { Bot, User } from "lucide-react";
import { ChatTurn } from "@/types/agent";
import { cn } from "@/lib/utils";
import { Markdown } from "@/components/agent/Markdown";

// Giữ mã trích dẫn trong dữ liệu để kiểm tra nguồn, kể cả khi mở lại chat cũ.
// Một nguồn duy nhất không cần đánh số. Nhiều nguồn dùng nhãn dễ đọc.
function readableSources(content: string) {
  const ids = new Set(content.match(/\[E\d+\]/g));
  if (ids.size > 1) return content.replace(/\[E(\d+)\]/g, "[Nguồn $1]");
  return content.replace(/ *\[E\d+\]/g, "").replace(/ +([.,!?])/g, "$1").trim();
}

/**
 * A chat bubble.
 *
 * WHY THE USER BUBBLE IS A SOLID BRAND BLOCK: Yahoo's own conversational
 * surfaces (and most finance dashboards) use one solid "sender" block and
 * one flat bordered "receiver" block, so the direction of the exchange is
 * readable at a glance. There is no drop shadow ? the border and the fill
 * do the separating.
 */
// React dùng phần JSX trả về để dựng giao diện của ChatMessage. Phần tử ngoài cùng ở nhánh này là
// <div>.
export function ChatMessage({ turn }: { turn: ChatTurn }) {
  // Phân biệt tin nhắn người dùng để chọn cách trình bày.
  const isUser = turn.role === "user";

  return (
    <div className={cn("flex items-end gap-2", isUser ? "justify-end" : "justify-start")}>
      {!isUser ? (
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded bg-primary text-on-primary">
          <Bot size={13} />
        </div>
      ) : null}
      <div
        className={cn(
          "max-w-2xl rounded px-4 py-3 text-small leading-relaxed",
          isUser
            ? "bg-primary text-on-primary"
            : "border border-hairline bg-surface text-ink",
        )}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap break-words">{turn.content}</div>
        ) : (
          <>
            {turn.tools?.length && turn.answer_source ? (
              <p className="mb-2 text-label text-muted">
                {turn.answer_source === "llm" ? "Gemini tổng hợp" : turn.planner === "gemini" ? "Gemini lập kế hoạch · Anchor tổng hợp" : "Anchor xử lý cục bộ"}
                {turn.timings ? ` · ${(turn.timings.total_ms / 1000).toFixed(2)} s` : null}
              </p>
            ) : null}
            <Markdown source={readableSources(turn.content)} />
          </>
        )}
      </div>
      {isUser ? (
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-hairline bg-surface-2 text-muted">
          <User size={13} />
        </div>
      ) : null}
    </div>
  );
}
