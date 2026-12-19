// Gom phần nhận diện và các điều khiển dùng chung ở đầu ứng dụng.
import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { runPipeline } from "@/api/agent";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";
import { SymbolSearch } from "@/components/common/SymbolSearch";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { BrandMark } from "@/components/common/BrandMark";
import { cn } from "@/lib/utils";

/**
 * The top bar: identity, the symbol search, the refresh action, the theme
 * switch and the language switch.
 *
 * WHY THE SYMBOL PICKER BECAME A SEARCH BOX
 * -----------------------------------------
 * The lakehouse holds over a thousand tickers. A `<select>` listing all
 * of them is a flat, unsearchable list — and opening a native select with
 * a thousand options costs a visible stall on Windows. Yahoo Finance
 * solves this with a combobox, so this does too: type two letters and
 * the universe filters in front of you.
 *
 * WHY THE BAR IS 64px AND NOT 56px
 * --------------------------------
 * The type ramp grew on 20/11/2026 — the search field's own text went
 * from 14px to 15px and the wordmark from 14px to 17px. A 56px bar
 * cannot carry a 17px wordmark and a 40px field without the two feeling
 * cramped against the bar's edges. 64px is the smallest height where
 * both sit with a full 12px of air above and below.
 *
 * WHY THE WORDMARK IS AT BODY SIZE
 * --------------------------------
 * The brand name is the one piece of text that has to be readable at a
 * glance from across a desk. At 14px it was a caption in disguise. It is
 * now set in the display family at the body size, which is the smallest
 * step on the ramp that still reads as a wordmark rather than as a label.
 *
 * WHY THE BAR IS TRANSLUCENT
 * --------------------------
 * The header sits on top of scrolling content. A solid bar would cut
 * the page in two with a hard edge; a translucent one with a blur lets
 * the content behind it show through faintly, so the bar reads as
 * floating above the page rather than as a wall. The blur is cheap
 * because the bar is a small, fixed area.
 */
// Tập hợp tìm kiếm mã, làm mới dữ liệu và các thiết lập giao diện.
export function Header() {
  const { symbol, setSymbol } = useMarket();
  const { locale, setLocale } = useI18n();
  // useState trả về một cặp. busy là giá trị của lần hiển thị hiện tại, setBusy yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [busy, setBusy] = useState(false);
  const queryClient = useQueryClient();


  // Chạy pipeline và cập nhật lại dữ liệu được lưu trong bộ nhớ đệm.
  const refresh = async () => {
    setBusy(true);
    try {
      await runPipeline(symbol, "1d");
      await queryClient.invalidateQueries();
      toast.success(
        locale === "vi" ? `Đã nạp dữ liệu cho ${symbol}` : `Data refreshed for ${symbol}`,
      );
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : locale === "vi"
            ? "Không thể nạp dữ liệu."
            : "Data refresh failed.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <header className="glass-bar sticky top-0 z-40 border-b border-hairline">
      <div className="shell flex h-16 items-center gap-2 sm:gap-5 xl:gap-8">
        <a
          href="/"
          className="group flex min-w-0 shrink-0 items-center gap-2.5 text-ink"
          aria-label={t("app.title", locale)}
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-on-primary">
            <BrandMark className="h-7 w-7" />
          </span>
          <span className="hidden whitespace-nowrap font-display text-[22px] font-bold tracking-tight sm:block">
            Anchor
          </span>
        </a>

        {/*
          The symbol search. It takes the room the market tape used to
          hold on the left, because a symbol is a CONTROL and the tape
          was decoration. The tape moved to its own strip below the
          navigation, where it has the full width to scroll.
        */}
        <SymbolSearch
          value={symbol}
          onSelect={setSymbol}
          placeholder={locale === "vi" ? "Tìm mã" : "Search"}
          className="min-w-0 max-w-xl flex-1"
        />

        <div className="ml-auto flex shrink-0 items-center gap-1 sm:gap-3">
          {/*
            The refresh button spins while the pipeline runs. It is the
            only animated control in the bar, and the animation IS the
            feedback: the reader does not have to wait for a toast to
            learn that the work is under way.
          */}
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={busy}
            title={locale === "vi" ? "Nạp lại dữ liệu mã đang chọn" : "Refresh selected stock data"}
            aria-label={locale === "vi" ? "Nạp lại dữ liệu mã đang chọn" : "Refresh selected stock data"}
            className={cn(
              "flex h-10 w-10 items-center justify-center rounded-lg text-muted transition-colors",
              "hover:bg-surface-2 hover:text-ink disabled:opacity-50",
            )}
          >
            <RefreshCw size={18} className={busy ? "animate-spin" : ""} />
          </button>

          <ThemeToggle className="hidden sm:inline-flex" />

          <div
            className="inline-flex items-center rounded-md border border-hairline bg-surface-2 p-0.5"
            role="group"
            aria-label={locale === "vi" ? "Ngôn ngữ" : "Language"}
          >
            {(["vi", "en"] as const).map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => setLocale(code)}
                aria-pressed={locale === code}
                className={cn(
                  "h-8 min-w-8 rounded px-1.5 text-label font-semibold uppercase transition-colors",
                  locale === code
                    ? "bg-surface text-primary shadow-sm"
                    : "text-muted hover:bg-surface-3 hover:text-ink",
                )}
              >
                {code}
              </button>
            ))}
          </div>
        </div>
      </div>
    </header>
  );
}
