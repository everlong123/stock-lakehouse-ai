// Hiển thị thông báo lỗi truy vấn và điều khiển thử lại khi màn hình cung cấp thao tác đó.
import { AlertCircle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { t, useI18n } from "@/lib/i18n";

// Kiểu ErrorStateProps mô tả dữ liệu có các trường như message, onRetry, className. TypeScript dùng mô
// tả này để kiểm tra cách truyền và đọc dữ liệu.
interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
  className?: string;
}

/**
 * Inline error placeholder.
 *
 * WHY IT IS A HAIRLINE BAND AND NOT A FILLED BOX: a solid red block in
 * the middle of a page is louder than the error deserves and breaks the
 * reading flow. A thin band with a red icon says the same thing without
 * shouting.
 */
// Hiển thị thông báo lỗi và nút thử lại khi có hàm xử lý.
export function ErrorState({ message, onRetry, className }: ErrorStateProps) {
  const { locale } = useI18n();
  return (
    <div
      role="alert"
      className={cn(
        "flex items-start gap-3 rounded border border-negative/30 bg-negative/5 px-4 py-3 text-small text-negative",
        className,
      )}
    >
      <AlertCircle size={15} className="mt-1 shrink-0" />
      <div className="min-w-0 flex-1 break-words">{message}</div>
      {onRetry ? (
        <Button variant="text" size="sm" onClick={onRetry}>
          <RotateCcw size={13} />
          {t("common.retry", locale)}
        </Button>
      ) : null}
    </div>
  );
}
