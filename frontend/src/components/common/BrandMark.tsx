// Biểu tượng Anchor: chuỗi giá được ghim vào giá đóng cửa gần nhất.
import { cn } from "@/lib/utils";

/**
 * The Anchor mark.
 *
 * Meaning: the last closed bar is the datum. History (the polyline) ends
 * in a filled close; a stem pins that close to a baseline. Every forecast
 * window, indicator and backtest measures backward from that bar.
 *
 * Not a nautical anchor (that silhouette is used by unrelated products and
 * does not explain this system).
 *
 * Geometry at 24×24, three bands so 20px header / 32px favicon stay clear:
 *   y 7–13   price path into the close
 *   y 13–17  stem
 *   y 17.5   baseline (the session floor)
 */
// React dùng phần JSX trả về để dựng giao diện của BrandMark. Phần tử ngoài cùng ở nhánh này là <svg>.
export function BrandMark({
  className,
  strokeWidth = 1.9,
}: {
  className?: string;
  strokeWidth?: number;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cn("shrink-0", className)}
      aria-hidden="true"
      focusable="false"
    >
      {/* History leading into the last close. */}
      <path d="M3.5 14.5 L7.5 11 L11 12.5 L14.8 8.2" />
      {/* Pin from the close down to the datum. */}
      <path d="M16.2 9.6 L16.2 17.5" />
      {/* The session floor every window is measured from. */}
      <path d="M5 17.5 L20.5 17.5" />
      {/* The last actual close. */}
      <circle cx="16.2" cy="7.4" r="2.2" fill="currentColor" stroke="none" />
    </svg>
  );
}
