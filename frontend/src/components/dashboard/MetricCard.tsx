// Trình bày một phép đo nổi bật với nhãn và ngữ cảnh cần để đọc.
import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { isUsableNumber } from "@/utils/format";

// Kiểu MetricCardProps mô tả dữ liệu có các trường như label, value, delta. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
interface MetricCardProps {
  label: string;
  value: string;
  delta?: number | null;
  hint?: string;
}

/**
 * A single statistic.
 *
 * WHY THERE IS NO BOX AROUND IT
 * -----------------------------
 * This used to be a rounded card with a gradient top-border and a hover
 * shadow. Five of them in a row meant five boxes for five numbers — the
 * row stopped being read as data and started being read as widgets.
 *
 * A quote page's statistic row works the other way round: the numbers sit
 * on the page, separated by hairlines, and the row is divided from the
 * chart by a rule. There is no container because there is nothing to
 * contain — the value and its label are already visually a pair.
 *
 * WHY THE VALUE IS RIGHT-ALIGNED
 * ------------------------------
 * A metric row is a comparison: the reader puts the four numbers side by
 * side and asks which is largest. Right-aligning the digits lines their
 * decimal points up on one edge, which is what makes that comparison
 * possible at a glance. Left-aligned numbers float at an arbitrary
 * distance from each other and the eye has to measure the widths.
 *
 * WHY THE DIVIDER IS DRAWN BETWEEN COLUMNS AND NOT BEFORE EACH ITEM
 * -----------------------------------------------------------------
 * The previous version put `border-l` on the card and cancelled it with
 * `first:border-l-0`. That only works for a ONE-row list. Every caller
 * that lays the metrics out in a grid (two columns on a phone, four on a
 * desktop) got a stray rule hanging on the left of the first item of
 * the second row — a divider with nothing to divide.
 *
 * So the rule is now drawn BETWEEN the columns of the grid, where it
 * divides something, and it is drawn between the ROWS as well. The
 * component owns the rule; the grid owns the placement.
 *
 * WHY THE LABEL SITS ABOVE THE NUMBER AND NOT BESIDE IT
 * -----------------------------------------------------
 * The labels are long sentences ("Tỷ lệ trên toàn bộ dự báo đã có giá
 * thực tế") and the values are short. Side by side, the label would
 * squeeze the number into a narrow ragged column. Stacked, the number
 * gets the full width of the cell and reads as the headline, which is
 * what it is.
 */
// Hiển thị một chỉ số, chiều biến động và hiệu ứng khi giá trị đổi.
export function MetricCard({ label, value, delta, hint }: MetricCardProps) {
  // useState trả về một cặp. flashing là giá trị của lần hiển thị hiện tại, setFlashing yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [flashing, setFlashing] = useState(false);
  // useRef giữ prevValue qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị đang
  // giữ.
  const prevValue = useRef<string>(value);

  // A delta that is not a usable number (null, undefined, NaN, Infinity)
  // means "there is no delta", not "the delta is zero".
  const hasDelta = isUsableNumber(delta);

  const trend =
    !hasDelta
      ? "neutral"
      : (delta as number) > 0
        ? "up"
        : (delta as number) < 0
          ? "down"
          : "neutral";

  // Flash when the value changes — this is the one animation that earns
  // its place: it tells you a tick just landed.
  // Kích hoạt hiệu ứng khi giá trị hiển thị thay đổi.
  useEffect(() => {
    if (prevValue.current !== value) {
      setFlashing(true);
      const t = setTimeout(() => setFlashing(false), 600);
      prevValue.current = value;
      return () => clearTimeout(t);
    }
  }, [value]);

  return (
    <div className="group min-w-0 px-5 py-4">
      <div className="label">{label}</div>
      <div
        className={cn(
          "mt-1.5 text-right font-mono text-heading font-semibold tabular-nums text-ink transition-opacity",
          flashing ? "opacity-50" : "opacity-100",
        )}
      >
        {value}
      </div>
      {/* WHY THE ROW IS CONDITIONAL
          ---------------------------
          This row used to render unconditionally: a trend arrow plus the
          delta, with "—" standing in when there was no delta. Two problems
          came out of that. A metric with no delta (Sharpe, trade count,
          initial capital) showed a lone "—" that reads as "missing data"
          even though the value right above it is perfectly good. And where
          the caller passed the SAME number as both `value` and `delta` -
          the trend arrow and the value repeated each other, e.g.
          "320.05%" printed twice on the Total Return card.

          So the row only appears when there is something to put in it,
          and the delta is dropped when it would just repeat the value. */}
      {hasDelta || hint ? (
        <div className="mt-1.5 flex flex-wrap items-center justify-end gap-2 text-right">
          {hasDelta ? (
            <span
              className={cn(
                "inline-flex items-center gap-1 font-mono text-label font-semibold tabular-nums",
                trend === "up" && "text-up",
                trend === "down" && "text-negative",
                trend === "neutral" && "text-muted",
              )}
            >
              {trend === "up" && <ArrowUp size={12} />}
              {trend === "down" && <ArrowDown size={12} />}
              {trend === "neutral" && <Minus size={12} />}
              {/* A NaN or Infinity delta used to render the literal text
                  "NaN%" here: the old check only null-tested, and `NaN >= 0` is
                  false, so it skipped the "+" and printed the raw value. */}
              {`${(delta as number) >= 0 ? "+" : ""}${((delta as number) * 100).toFixed(2)}%`}
            </span>
          ) : null}
          {hint ? (
            <span className="text-label leading-snug text-muted">{hint}</span>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
