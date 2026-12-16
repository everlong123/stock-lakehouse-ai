import { useI18n } from "@/lib/i18n";
import { priceMovement } from "@/utils/priceMovement";
import { formatPercent } from "@/utils/format";

// Hiển thị thay đổi giá trong khoảng thời gian người dùng đang xem.
export function PriceMovement({ points }: { points: Parameters<typeof priceMovement>[0] }) {
  const vi = useI18n().locale === "vi";
  const move = priceMovement(points);
  if (!move) return null;
  const { from, to, change } = move;
  const direction = change > 0 ? (vi ? "tăng" : "rose") : (vi ? "giảm" : "fell");
  const amount = Math.abs(change) < 0.00005 ? "< 0.01%" : formatPercent(Math.abs(change));
  return (
    <p className="text-body text-ink">
      {vi ? "Giá đóng cửa " : "Closing price "}
      <strong>{change === 0 ? (vi ? "không đổi" : "was unchanged") : direction + " " + amount}</strong>
      {vi ? ` từ ${from} đến ${to}.` : ` from ${from} to ${to}.`}
    </p>
  );
}
