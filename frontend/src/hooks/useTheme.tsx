import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

/**
 * The theme: light, dark, or "follow the operating system".
 *
 * WHY THIS IS A CONTEXT AND NOT A CLASS ON <html>
 * ----------------------------------------------
 * The palette is defined as CSS custom properties and re-defined under
 * `[data-theme="dark"]`. So the ONLY thing the app has to do to switch
 * themes is set one attribute on the root element. No component is
 * re-rendered with a different prop, no chart is told to repaint with
 * new colours, and no CSS is duplicated.
 *
 * WHY THE CHOICE IS STORED
 * ------------------------
 * A reader who picks the dark theme expects it to still be dark when
 * they come back tomorrow. So the explicit choice is written to
 * `localStorage` and read back on the next load. "system" is the default
 * because most people never open the switch, and they should get
 * whatever their OS is doing without asking.
 *
 * WHY THE INITIAL SCRIPT IS IN index.html AND NOT HERE
 * ----------------------------------------------------
 * The theme has to be applied BEFORE the first paint. If React decided
 * it, the page would flash light and then jump to dark - the classic
 * "flash of wrong theme" that every dark-mode site has to solve. A
 * tiny inline script in the document head reads the stored value and
 * sets the attribute synchronously, before the browser paints anything.
 * See `index.html`.
 *
 * WHY `system` IS WATCHED
 * -----------------------
 * The OS theme can change while the app is open (macOS auto light/dark,
 * Windows "light" setting). If the reader chose "system", the app
 * follows it live; if they chose an explicit theme, it does not.
 */
// Phân biệt lựa chọn lưu trữ với giao diện sáng hoặc tối thực tế.
export type ThemePreference = "light" | "dark" | "system";
// Dấu | liệt kê các giá trị hợp lệ của ResolvedTheme. Mỗi lần dùng chỉ chọn một giá trị trong danh
// sách.
export type ResolvedTheme = "light" | "dark";

// Kiểu ThemeContextValue mô tả dữ liệu có các trường như preference, theme, setPreference. TypeScript
// dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface ThemeContextValue {
  /** What the reader chose. */
  preference: ThemePreference;
  /** What is actually on screen right now. */
  theme: ResolvedTheme;
  setPreference: (next: ThemePreference) => void;
  /** Flip between light and dark, starting from whatever is on screen. */
  toggle: () => void;
}

// Context chia sẻ lựa chọn, giao diện hiện tại và thao tác cập nhật.
const ThemeContext = createContext<ThemeContextValue | null>(null);

const STORAGE_KEY = "stock-lakehouse-theme";

/** The OS preference, resolved to a theme name. */
// Đọc giao diện hệ điều hành; mặc định sáng khi không có window.
function systemTheme(): ResolvedTheme {
  if (typeof window === "undefined") return "light";
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

// Khôi phục lựa chọn hợp lệ từ localStorage, mặc định theo hệ thống.
function readStoredPreference(): ThemePreference {
  if (typeof window === "undefined") return "system";
  const stored = window.localStorage.getItem(STORAGE_KEY);
  return stored === "light" || stored === "dark" || stored === "system"
    ? stored
    : "system";
}

/**
 * Apply the theme to the document root.
 *
 * WHY THE ATTRIBUTE AND NOT A CLASS: `darkMode: ["class", '[data-theme="dark"]']`
 * in the Tailwind config lets BOTH spellings work, but the attribute is
 * used here because the CSS custom properties are keyed off it, and the
 * custom properties are what the charts read.
 */
// Áp dụng giao diện lên phần tử gốc và màu thanh giao diện trình duyệt.
// Áp dụng chủ đề đã xác định lên trang để các kiểu giao diện phản ánh cùng lựa chọn.
function applyTheme(theme: ResolvedTheme) {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.setAttribute("data-theme", theme);
  // Keep the browser chrome (the mobile address bar, the OS window
  // title bar) in the same palette as the page. Without this the mobile
  // Safari toolbar stays white above a dark page.
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    meta.setAttribute("content", theme === "dark" ? "#0B0E16" : "#F1F3F8");
  }
}

// Duy trì tùy chọn của người dùng và chủ đề thực tế khi hệ điều hành đổi chế độ.
export function ThemeProvider({ children }: { children: ReactNode }) {
  // Khởi tạo lựa chọn đã lưu và xác định giao diện thực tế tương ứng.
  const [preference, setPreferenceState] = useState<ThemePreference>(readStoredPreference);
  // useState trả về một cặp. theme là giá trị của lần hiển thị hiện tại, setTheme yêu cầu React cập
  // nhật giá trị và vẽ lại giao diện.
  const [theme, setTheme] = useState<ResolvedTheme>(() =>
    preference === "system" ? systemTheme() : preference,
  );

  // Lưu lựa chọn mới, xác định giao diện và áp dụng ngay lên tài liệu.
  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, next);
    }
    const resolved = next === "system" ? systemTheme() : next;
    setTheme(resolved);
    applyTheme(resolved);
  }, []);

  // Theo dõi thay đổi hệ điều hành khi chọn system và hủy đăng ký khi dọn dẹp.
  // Follow the OS while the preference is "system".
  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    if (preference !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    // Khi hệ điều hành đổi chế độ sáng hoặc tối, cập nhật giao diện theo lựa chọn mới.
    const onChange = () => {
      const resolved = systemTheme();
      setTheme(resolved);
      applyTheme(resolved);
    };
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [preference]);

  // Đồng bộ thuộc tính giao diện khi khởi tạo hoặc khi theme thay đổi.
  // Keep the root attribute in sync if the theme changed another way
  // (the OS event above, or the initial mount).
  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  // Chuyển sang giao diện đối lập với giao diện đang hiển thị.
  const toggle = useCallback(() => {
    setPreference(theme === "dark" ? "light" : "dark");
  }, [theme, setPreference]);

  // Chỉ tạo lại giá trị context khi dữ liệu hoặc thao tác liên quan thay đổi.
  const value = useMemo(
    () => ({ preference, theme, setPreference, toggle }),
    [preference, theme, setPreference, toggle],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

// return chuyển giá trị của biểu thức ctx về chỗ gọi useTheme.
export function useTheme(): ThemeContextValue {
  // Trả về giá trị dự phòng khi hook được dùng ngoài ThemeProvider.
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    return {
      preference: "system",
      theme: "light",
      setPreference: () => undefined,
      toggle: () => undefined,
    };
  }
  return ctx;
}
