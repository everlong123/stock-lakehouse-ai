import { useI18n } from "@/lib/i18n";
// Hiển thị các mục giải thích thuật ngữ hoặc chỉ số gần vùng dữ liệu liên quan.
import { useState } from "react";
import { ChevronDown, Lightbulb } from "lucide-react";
import { cn } from "@/lib/utils";

// Kiểu ExplainerItem mô tả dữ liệu có các trường như term, meaning. TypeScript dùng mô tả này để kiểm
// tra cách truyền và đọc dữ liệu.
export interface ExplainerItem {
  term: string;
  meaning: string;
}

// Kiểu ExplainerProps mô tả dữ liệu có các trường như title, intro, items. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
export interface ExplainerProps {
  title: string;
  intro: string;
  items: ExplainerItem[];
  /** A short "what to do" list shown under the terms. */
  steps?: string[];
  className?: string;
}

/**
 * A collapsible plain-language explainer.
 *
 * WHY THIS EXISTS
 * ---------------
 * The forecasting and backtesting pages are dense with concepts that are
 * easy to get wrong: "hold-out", "MAE", "walk-forward", "slippage". A
 * newcomer staring at a chart of a dashed line has no way to tell which
 * part is history and which part is a claim about the future.
 *
 * So the page explains itself instead of making the reader go and look
 * the terms up. It is collapsed by default so it does not crowd the
 * actual results, but it is one click away.
 */
// Hiển thị phần giải thích thuật ngữ có thể mở hoặc thu gọn.
export function Explainer({
  title,
  intro,
  items,
  steps,
  className,
}: ExplainerProps) {
  const { locale } = useI18n();
  // useState trả về một cặp. open là giá trị của lần hiển thị hiện tại, setOpen yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [open, setOpen] = useState(false);

  return (
    <div className={cn("rounded-lg border border-hairline bg-surface-2/70", className)}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full min-h-12 items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-surface-2"
        aria-expanded={open}
      >
        <span className="flex items-center gap-2.5 text-body font-semibold text-ink">
          <Lightbulb size={17} className="shrink-0 text-primary" />
          {title}
        </span>
        <ChevronDown
          size={17}
          className={cn("shrink-0 text-muted transition-transform duration-200", open && "rotate-180")}
        />
      </button>

      {open ? (
        <div className="animate-fade-in space-y-6 border-t border-hairline px-4 py-5 text-small">
          <p className="max-w-3xl text-muted">{intro}</p>

          <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
            {items.map((item) => (
              <div key={item.term} className="min-w-0">
                <dt className="font-semibold text-ink">{item.term}</dt>
                <dd className="mt-1 leading-relaxed text-muted">{item.meaning}</dd>
              </div>
            ))}
          </dl>

          {steps?.length ? (
            <div>
              <div className="label mb-2">{locale === "vi" ? "Cách dùng" : "Steps"}</div>
              <ol className="list-inside list-decimal space-y-1.5 text-muted">
                {steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
