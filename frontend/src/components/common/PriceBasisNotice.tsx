import { useLocation } from "react-router-dom";
import { useI18n } from "@/lib/i18n";
import { distinctInputs, matchesPrice, type PriceBasis, type ForecastBasis } from "@/lib/priceBasis";
import type { Observation } from "@/lib/stockScreen";
import { currencyForSymbol, formatPrice } from "@/utils/format";

type Props = {
  symbol: string;
  quote?: PriceBasis;
  forecasts?: ForecastBasis[];
  unavailable?: boolean;
};

export function PriceBasisNotice({ symbol, quote, forecasts, unavailable }: Props) {
  const vi = useI18n().locale === "vi";
  const selected: Observation | undefined = useLocation().state?.screen;
  const screen = selected?.symbol === symbol ? selected : undefined;
  const currency = currencyForSymbol(symbol);
  const inputs = distinctInputs(forecasts ?? []);
  const stale = quote?.data_status === "stale";
  const differs = quote && (inputs.some(input => !matchesPrice(quote, input)) ||
    (screen && !matchesPrice(quote, {latest_session: screen.session.slice(0, 10), close: screen.close, data_version: screen.gold_version})));
  if (!unavailable && (!quote || (!screen && !stale && !differs))) return null;

  function line(label: string, day?: string | null, close?: number | null, version?: string | null) {
    return <p>{label} · {day ?? "—"} · {formatPrice(close, currency)}
      {version && <span className="ml-2 break-all text-xs text-muted" title={version}>Gold {version}</span>}</p>;
  }
  return <aside role="status" className="space-y-1 rounded-lg border border-hairline bg-surface-2 p-3 text-small">
    {unavailable && <p>{vi ? "Chưa tải được giá để kiểm tra phiên tham chiếu." : "Quote unavailable for checking the reference session."}</p>}
    {stale && <p className="font-semibold text-warning">{vi
      ? `Giá chậm ${quote?.missing_sessions ?? "—"} phiên đã đóng cửa.`
      : `Price is ${quote?.missing_sessions ?? "—"} completed sessions behind.`}</p>}
    {differs && <p className="font-semibold text-warning">{vi
      ? "Các mốc giá chưa khớp. Hãy đọc từng kết quả theo giá tham chiếu đi kèm."
      : "Price references differ or are incomplete. Read each result against its own reference."}</p>}
    {screen && line(vi ? "Bộ lọc" : "Screener", screen.session.slice(0, 10), screen.close, screen.gold_version)}
    {quote && line(vi ? "Giá đang hiển thị" : "Serving quote", quote.latest_session, quote.close, quote.data_version)}
    {inputs.map((input, i) => <div key={i}>{line(vi ? "Gốc dự báo" : "Forecast input", input.latest_session, input.close, input.data_version)}</div>)}
  </aside>;
}
