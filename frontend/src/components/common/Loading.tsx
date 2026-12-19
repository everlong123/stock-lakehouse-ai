// Tái sử dụng kiểu hiển thị trạng thái chờ trong lúc tải dữ liệu.
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { t, useI18n } from "@/lib/i18n";

// Kiểu LoadingProps mô tả dữ liệu có các trường như label, variant, className. TypeScript dùng mô tả
// này để kiểm tra cách truyền và đọc dữ liệu.
interface LoadingProps {
  label?: string;
  variant?: "spinner" | "skeleton";
  className?: string;
}

/**
 * Loading indicator with two variants:
 * - "spinner" (default): inline spinner + label, used in compact cards.
 * - "skeleton": shimmer bars, used for chart / table placeholders so the
 *   layout does not jump when real data lands.
 */
// Chọn giao diện chờ dạng vòng xoay hoặc khung dữ liệu giả.
export function Loading({
  label,
  variant = "spinner",
  className,
}: LoadingProps) {
  const { locale } = useI18n();
  const message = label ?? t("common.loading", locale);
  if (variant === "skeleton") {
    return (
      <div className={cn("flex w-full flex-col gap-2", className)} role="status" aria-busy="true">
        <span className="sr-only">{message}</span>
        <div className="skeleton h-3 w-1/3 rounded" />
        <div className="skeleton h-3 w-2/3 rounded" />
        <div className="skeleton h-3 w-1/2 rounded" />
      </div>
    );
  }
  return (
    <div
      className={cn("flex h-40 items-center justify-center gap-2 text-small text-muted", className)}
      role="status"
      aria-busy="true"
    >
      <Loader2 size={14} className="animate-spin" />
      <span>{message}</span>
    </div>
  );
}
