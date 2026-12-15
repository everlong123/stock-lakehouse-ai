// Hiển thị nội dung một lượt trao đổi theo vai trò và các chi tiết phản hồi đi kèm.
import { Bot, User } from "lucide-react";
import { ChatTurn } from "@/types/agent";
import { cn } from "@/lib/utils";
import { Markdown } from "@/components/agent/Markdown";

/**
 * A chat bubble.
 *
 * WHY THE USER BUBBLE IS A SOLID BRAND BLOCK: Yahoo's own conversational
 * surfaces (and most finance dashboards) use one solid "sender" block and
 * one flat bordered "receiver" block, so the direction of the exchange is
 * readable at a glance. There is no drop shadow ? the border and the fill
 * do the separating.
 */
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
            {turn.answer_source === "local" || turn.tools?.length ? (
              <p className="mb-2 text-label text-muted">Số lấy từ kho dữ liệu</p>
            ) : null}
            <Markdown source={turn.content} />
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
