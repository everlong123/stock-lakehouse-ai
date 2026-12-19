import { ReadingGuide } from "@/components/common/ReadingGuide";
// Dựng khung chung và đặt nội dung của đường dẫn hiện hành vào vùng trang.
import { Outlet, useLocation } from "react-router-dom";
import { useMarket } from "@/hooks/useMarket";
import { Header } from "@/components/layout/Header";
import { NavBar } from "@/components/layout/NavBar";
import { MarketTape } from "@/components/layout/MarketTape";
import { useI18n, t } from "@/lib/i18n";

// The shared .shell keeps header, ticker, page and footer aligned. Only the overview shows the ticker.
// Ghép các vùng điều hướng, bảng giá và nội dung của tuyến hiện tại.
export function MainLayout() {
  const location = useLocation();
  const { symbol, isUnpublished } = useMarket();
  const blocked = ["/", "/market", "/analysis", "/forecast"].includes(location.pathname)
    && isUnpublished(symbol);
  const { locale } = useI18n();
  return (
    <div className="app-canvas flex min-h-screen flex-col">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-3">
        {locale === "vi" ? "Đến nội dung" : "Skip to content"}
      </a>
      <Header />
      <NavBar />
      {location.pathname === "/" && <MarketTape />}

      <main id="content"
        key={location.pathname}
        className="shell page-enter min-w-0 flex-1 py-4 sm:py-6"
      >
        {blocked ? (
          <p role="status" className="panel p-5">
            <strong>{symbol}</strong>{locale === "vi"
              ? " chưa có dữ liệu trong đợt công bố mới. Hãy chọn mã khác trong ô tìm kiếm."
              : " is unavailable in the new release. Select another symbol in search."}
          </p>
        ) : <Outlet />}
        <ReadingGuide />
      </main>
      <footer className="mt-4 border-t border-hairline bg-surface py-4">
        <div className="shell flex flex-wrap items-center justify-between gap-2">
          <span className="text-label text-muted">
            © {new Date().getFullYear()} {t("app.title", locale)}
          </span>
          <span className="text-label text-muted">
            {t("app.footer_disclaimer", locale)}
          </span>
        </div>
      </footer>
    </div>
  );
}
