// Hiển thị nội dung một lượt trao đổi theo vai trò và các chi tiết phản hồi đi kèm.
import { useI18n } from "@/lib/i18n";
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
  const vi = useI18n().locale === "vi";
  const isUser = turn.role === "user";

  return (
    <div className={cn("flex items-start gap-3", isUser ? "justify-end" : "justify-start")}>
      {!isUser ? (
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded bg-primary text-on-primary">
          <Bot size={13} />
        </div>
      ) : null}
      <div
        className={cn(
          "min-w-0 max-w-2xl rounded-lg px-3 py-2 text-body leading-relaxed",
          isUser
            ? "bg-primary/10 text-ink"
            : "bg-surface text-ink",
        )}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap break-words">{turn.content}</div>
        ) : (
          <>
            {turn.tools?.length && turn.answer_source ? (
              <p className="mb-2 text-label text-muted">
                {turn.answer_source === "llm" ? (vi ? "Gemini tổng hợp" : "Gemini summary")
              : turn.planner === "gemini" ? (vi ? "Gemini lập kế hoạch · Anchor tổng hợp" : "Gemini plan · Anchor summary")
              : (vi ? "Anchor xử lý cục bộ" : "Processed locally by Anchor")}
                {turn.timings ? ` · ${(turn.timings.total_ms / 1000).toFixed(2)} s` : null}
              </p>
            ) : null}
            <Markdown source={readableSources(turn.content)} />
            {!!turn.tools?.length && <details className="mt-3 border-t border-hairline pt-2 text-xs">
              <summary className="cursor-pointer text-primary">{vi?"Nguồn và công cụ":"Sources and tools"} ({turn.tools.length})</summary>
              {turn.tools.map((tool,i)=>{
                const data = tool.tool_result && typeof tool.tool_result==="object" ? tool.tool_result as Record<string,unknown> : {};
                const keys = ["symbol","source_layer","source","latest_session","last_timestamp","received_at",
                  "input_data_end","target_timestamp","start_date","end_date","data_version","snapshot_id",
                  "last_close","close","volume","rsi","macd","model_name","latest_predicted","total_return"];
                return <div key={i} className="mt-2 break-all rounded bg-surface-2 p-2">
                  <strong>{i+1} · {tool.tool_name}</strong>
                  {tool.error ? <p>{vi?"Công cụ không trả được dữ liệu.":"Tool unavailable."}</p> :
                    keys.map(key=>["number","string"].includes(typeof data[key]) &&
                      <p key={key}><span className="text-muted">{key==="data_version"?"Gold":key}</span> · {String(data[key])}</p>)}
                  {Boolean(data.symbol && !data.data_version) && <p>{vi?"Chưa ghi nhận phiên bản Gold.":"No recorded Gold version."}</p>}
                </div>;
              })}
            </details>}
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
