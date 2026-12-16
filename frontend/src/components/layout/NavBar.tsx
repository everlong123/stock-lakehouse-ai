// Tạo liên kết giữa các trang và làm nổi bật đường dẫn đang mở.
import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  Activity,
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

/**
 * The section navigation.
 *
 * WHY THE NAV ROW IS A DOCK AND NOT A BARE LIST OF LINKS
 * ------------------------------------------------------
 * The bar used to be a flat row of 14px grey words with an underline on
 * the active one. It read as a terminal: nothing to look at, no shape to
 * aim at, and the active page was only distinguishable by a 2px rule
 * that was easy to miss. On a data app that is exactly the wrong
 * impression — the navigation is the one piece of chrome the reader
 * interacts with on every page.
 *
 * So the row now sits in a DOCK: a rounded, slightly raised container
 * that groups the destinations into one object. The active destination
 * is a filled accent pill inside it, so "where am I" is answered by
 * shape and colour, not by a hairline.
 *
 * WHY THE ACTIVE STATE IS A TINT AND NOT A SOLID ACCENT FILL
 * ----------------------------------------------------------
 * The header already spends a solid accent on the language switch and
 * the search field is a bordered control, so the bar carries exactly
 * one heavy accent block. A second solid accent on the same screen
 * would dilute the first one. The tint plus a bold weight plus the
 * accent icon says the same thing with less noise.
 *
 * WHY THE ICON IS CARRIED BY EVERY ITEM
 * -------------------------------------
 * Seven words in a row is a list to read; a word plus a glyph is a set
 * of things to recognise. The glyph is the fast path and the word is
 * the precise one, so both are kept.
 *
 * WHY THE GROUPS ARE STILL SEPARATED BY A HAIRLINE
 * -------------------------------------------------
 * The destinations really do fall into three families — what the data
 * is, what the models think, and what the system is doing — and the
 * reader does navigate by family. A hairline between the families
 * expresses that without adding a caption level above the bar.
 *
 * WHY THE MOBILE VERSION IS AN ACCORDION: on a narrow screen seven
 * destinations cannot sit on one line without the type dropping below
 * the readable floor, so they fold under the current page's name.
 */
const LINKS = [
  { to: "/", labelKey: "nav.dashboard", icon: LayoutDashboard },
  { to: "/market", labelKey: "nav.market", icon: ChartCandlestick },
  { to: "/analysis", labelKey: "nav.analysis", icon: Activity },
  { to: "/forecast", labelKey: "nav.forecast", icon: ChartNoAxesCombined },
  { to: "/screener", labelKey: "nav.screener", icon: Activity },
  { to: "/backtesting", labelKey: "nav.backtesting", icon: FlaskConical },
  { to: "/agent", labelKey: "nav.agent_full", icon: Bot },
  { to: "/system", labelKey: "nav.system", icon: Server },
];

/** Where the family breaks fall, as an index into LINKS. */
const FAMILY_BREAKS = new Set([3]);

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
        className="mx-auto hidden max-w-[1440px] px-4 sm:px-6 min-[1120px]:block"
        aria-label={locale === "vi" ? "Điều hướng chính" : "Main navigation"}
      >
        <ul className="flex w-full items-center gap-2 py-2">
          {LINKS.map((link, index) => (
            <li
              key={link.to}
              className={cn(
                "flex items-center",
                // A hairline between the three families keeps them apart
                // without drawing a box around any of them.
                FAMILY_BREAKS.has(index) && "ml-1 border-l border-hairline pl-3",
              )}
            >
              <NavLink to={link.to} end={link.to === "/"} className="navtab">
                {({ isActive }) => (
                  <>
                    <link.icon
                      size={17}
                      className={cn(
                        "shrink-0 transition-colors",
                        isActive ? "text-primary" : "text-muted group-hover:text-ink",
                      )}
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

      {/*
        ── Mobile: one accordion, the same seven destinations ──────────
      */}
      <div className="min-[1120px]:hidden">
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
            className="border-t border-hairline p-3"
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
                        isActive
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
          </nav>
        ) : null}
      </div>
    </div>
  );
}
