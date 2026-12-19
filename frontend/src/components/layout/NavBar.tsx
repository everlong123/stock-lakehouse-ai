// Tạo liên kết giữa các trang và làm nổi bật đường dẫn đang mở.
import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import {
  Activity,
  ListFilter,
  Bot,
  ChartCandlestick,
  ChartNoAxesCombined,
  ChevronDown,
  FlaskConical,
  LayoutDashboard,
  Server,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useI18n, t } from "@/lib/i18n";

const LINKS = [
  { to: "/", labelKey: "nav.dashboard", icon: LayoutDashboard },
  { to: "/market", labelKey: "nav.market", icon: ChartCandlestick },
  { to: "/analysis", labelKey: "nav.analysis", icon: Activity },
  { to: "/forecast", labelKey: "nav.forecast", icon: ChartNoAxesCombined },
  { to: "/screener", labelKey: "nav.screener", icon: ListFilter },
  { to: "/backtesting", labelKey: "nav.backtesting", icon: FlaskConical },
  { to: "/agent", labelKey: "nav.agent_full", icon: Bot },
  { to: "/system", labelKey: "nav.system", icon: Server },
];

// Tạo thanh điều hướng và xác định mục đang khớp với đường dẫn.
export function NavBar() {
  const { locale } = useI18n();
  const { pathname } = useLocation();
  // useState trả về một cặp. open là giá trị của lần hiển thị hiện tại, setOpen yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [open, setOpen] = useState(false);
  const active = LINKS.find((link) => link.to === (pathname === "/verification" ? "/forecast" : pathname)) ?? LINKS[0];

  return (
    <div className="glass-bar sticky top-16 z-30 border-b border-hairline">
      <nav
        className="shell hidden min-[1120px]:block"
        aria-label={locale === "vi" ? "Điều hướng chính" : "Main navigation"}
      >
        <ul className="flex w-full items-center gap-6 xl:gap-9">
          {LINKS.map((link) => (
            <li key={link.to} className={link.to === "/system" ? "ml-auto" : undefined}>
              <NavLink to={link.to} end={link.to === "/"} className="navtab" data-active={active.to === link.to}>
                {() => (
                  <>
                    <link.icon
                      size={17}
                      className="shrink-0"
                      aria-hidden="true"
                    />
                    <span className="whitespace-nowrap">{t(link.labelKey, locale)}</span>
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="min-[1120px]:hidden" onKeyDown={event => {
        if (event.key === "Escape") {
          setOpen(false);
          event.currentTarget.querySelector("button")?.focus();
        }
      }}>
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          aria-controls="mobile-navigation"
          className="flex min-h-12 w-full items-center gap-2.5 px-4 text-left text-body font-semibold text-ink"
        >
          <active.icon size={18} className="shrink-0 text-primary" aria-hidden="true" />
          <span className="flex-1">{t(active.labelKey, locale)}</span>
          <span className="text-small text-muted">{locale === "vi" ? "Chuyển trang" : "Menu"}</span>
          <ChevronDown
            size={18}
            className={cn("shrink-0 text-muted transition-transform", open && "rotate-180")}
            aria-hidden="true"
          />
        </button>
        {open ? (
          <nav
            id="mobile-navigation"
            className="max-h-[calc(100dvh-7rem)] overflow-y-auto border-t border-hairline bg-surface p-3 shadow-md"
            aria-label={locale === "vi" ? "Điều hướng chính" : "Main navigation"}
          >
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {LINKS.map((link) => (
                <li key={link.to}>
                  <NavLink
                    to={link.to}
                    end={link.to === "/"}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex min-h-12 items-center gap-2.5 rounded-lg px-3 text-body font-medium transition-colors",
                        isActive || active.to === link.to
                          ? "bg-primary/10 font-semibold text-primary"
                          : "text-muted hover:bg-surface-2 hover:text-ink",
                      )
                    }
                  >
                    <link.icon size={17} className="shrink-0" aria-hidden="true" />
                    <span className="leading-snug">{t(link.labelKey, locale)}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
            <div className="mt-2 flex items-center justify-between border-t border-hairline px-3 pt-3 sm:hidden">
              <span className="text-small text-muted">{locale === "vi" ? "Giao diện" : "Theme"}</span>
              <ThemeToggle />
            </div>
          </nav>
        ) : null}
      </div>
    </div>
  );
}
