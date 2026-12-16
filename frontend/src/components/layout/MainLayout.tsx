import { Details } from "@/components/common/Details";
import { ReadingGuide } from "@/components/common/ReadingGuide";
// Dựng khung chung và đặt nội dung của đường dẫn hiện hành vào vùng trang.
import { Outlet, useLocation } from "react-router-dom";
import { Header } from "@/components/layout/Header";
import { NavBar } from "@/components/layout/NavBar";
import { MarketTape } from "@/components/layout/MarketTape";
import { useI18n, t } from "@/lib/i18n";

/**
 * The app shell: top bar, section nav, the market tape, one wide content
 * column.
 *
 * WHY THE CONTENT COLUMN IS 1600px AND CENTRED: the pages are chart-heavy
 * and a narrow column would squash them, but an unbounded column would
 * stretch a table's rows until they are unreadable from a laptop.
 *
 * WHY THE TAPE IS A SEPARATE BAND AND NOT PART OF THE HEADER: the header
 * is a row of CONTROLS (search, refresh, language) and the tape is a
 * stream of NUMBERS. Mixing the two made both worse — the controls were
 * squeezed and the numbers were clipped. A band of its own lets the tape
 * scroll across the full width while the header stays a row of things you
 * press.
 *
 * WHY THE PAGE FADES IN: a route change on a light canvas is otherwise a
 * hard cut, which reads as a flash. 260ms is long enough to soften the
 * cut and short enough that the page still feels immediate.
 *
 * WHY THE CANVAS HAS A FAINT WASH: `app-canvas` lays one very soft
 * radial gradient of the accent over the page background. It is not
 * visible as a gradient — it reads as a page that is lit from the top
 * rather than as a flat sheet of colour — and it is what stops a screen
 * full of tables and charts from looking like a spreadsheet.
 */
// Ghép các vùng điều hướng, bảng giá và nội dung của tuyến hiện tại.
export function MainLayout() {
  const location = useLocation();
  const { locale } = useI18n();
  return (
    <div className="app-canvas flex min-h-screen flex-col">
      <Header />
      <NavBar />

      <main
        key={location.pathname}
        className="page-enter mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-8 sm:py-8"
      >
        <Outlet />
        <ReadingGuide />
        {location.pathname === "/" && (
          <Details title={locale === "vi" ? "Bảng giá nhanh các mã khác" : "Market ticker"}>
            <MarketTape />
          </Details>
        )}
      </main>
      <footer className="mt-6 border-t border-hairline px-6 py-4">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2">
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
