// Giữ biểu tượng Anchor trong một thành phần để tái sử dụng ở các vị trí hiển thị thương hiệu.
import { cn } from "@/lib/utils";

/**
 * The Anchor mark.
 *
 * WHY THIS IS DRAWN BY HAND AND NOT TAKEN FROM LUCIDE
 * -----------------------------------------------------
 * The obvious choice was Lucide's `Anchor` icon. That icon is a nautical
 * anchor: a ring on top, a shank, and two triangular flukes at the bottom.
 * It is the single most recognisable "Anchor" silhouette on the web, and
 * it is already used by half a dozen products that have nothing to do
 * with this one — podcast hosting, a Solana LST protocol, retail banks,
 * a fintech lender. Shipping that exact drawing would make this project
 * look like a knock-off of whichever of them a reader had seen most
 * recently, which is the opposite of what the name is supposed to do.
 *
 * So the mark is drawn from scratch, and it says something the nautical
 * anchor does not: what an "anchor" is in THIS system.
 *
 * WHAT THE MARK MEANS
 * -------------------
 * A rising price line that runs into a filled dot, and that dot is held
 * down by a real anchor — shank and curved arms.
 *
 * The dot is the last close in the series. The line is the history that
 * led to it. The anchor underneath is the promise the whole system makes:
 * every forecast, every indicator window and every backtest is measured
 * backwards from that one bar, and that bar is verifiable. See
 * `backend/app/forecasting/light_forecast.py`, where the anchor price is
 * the last ACTUAL close in the Gold series.
 *
 * That is the same idea the name carries, and it is drawn as a finance
 * object rather than a maritime one, so it cannot be mistaken for the
 * nautical anchor used by other brands.
 *
 * WHY THE GEOMETRY IS WHAT IT IS
 * ------------------------------
 * The mark renders at 20px in the header and 32px in the favicon, which
 * is where the first version fell apart: the price line and the anchor
 * arms were close enough to cross, and at 32px the two read as a single
 * scribble. The fix was to push the price line up and left, shorten the
 * shank, and drop the arms to the bottom of the frame, so the three
 * elements occupy three separate horizontal bands:
 *
 *   y 8-13   the price line, ending in the dot
 *   y 13-17  the dot and the top of the shank
 *   y 17-27  the shank and the arms
 *
 * The line terminates INSIDE the dot rather than stopping at its edge,
 * so the two read as one continuous object — a line that ends in a
 * point — instead of two shapes that happen to touch.
 *
 * The colour comes from `currentColor`, so the same drawing works as
 * white-on-navy in the header and as ink-on-canvas anywhere else.
 */
// Hiển thị biểu tượng thương hiệu bằng các thành phần SVG.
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
      {/* The price line: history leading into the anchor point. */}
      <path d="M3 15 L8 11 L11.5 12.8 L14.2 8.8" />
      {/* The anchor point: the last actual close. */}
      <circle cx="16" cy="7.2" r="2.3" fill="currentColor" stroke="none" />
      {/* The shank: from the anchor point down to the arms. */}
      <path d="M16 9.5 L16 17.2" />
      {/* The arms: the curve that makes it an anchor and not a pin. */}
      <path d="M10.8 20 Q16 14.8 21.2 20" />
    </svg>
  );
}
