// Hiển thị nội dung giải thích khi truy vấn thành công nhưng chưa có hàng nào để trình bày.
import type { ReactNode } from "react";
import { FileSearch } from "lucide-react";
import { cn } from "@/lib/utils";

// Kiểu EmptyStateProps mô tả dữ liệu có các trường như message, hint, icon. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
interface EmptyStateProps {
  message: string;
  hint?: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}

/**
 * Inline placeholder shown when a list / chart has no data yet.
 *
 * WHY IT IS DASHED AND NOT BORDERED: a solid border would make an empty
 * region look like a populated one. A dashed outline says "nothing here
 * yet" without needing a word to say it.
 */
// Hiển thị thông báo và hành động tùy chọn khi chưa có dữ liệu.
export function EmptyState({ message, hint, icon, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-2.5 rounded-lg border border-dashed border-hairline bg-surface-2/60 px-6 py-12 text-center",
        className,
      )}
    >
      <span className="text-muted">{icon ?? <FileSearch size={24} />}</span>
      <p className="text-body font-semibold text-ink">{message}</p>
      {hint ? <p className="max-w-sm text-small text-muted">{hint}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}
