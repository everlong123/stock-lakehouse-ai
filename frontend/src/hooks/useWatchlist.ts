import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "anchor.watchlist";

// Đọc các mã đã lưu, chuẩn hóa chữ hoa và dùng Set để loại mã trùng.
function readStored(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return [
      ...new Set(
        parsed
          .map((item) => String(item).trim().toUpperCase())
          .filter((item) => item.length > 0 && item.length <= 16),
      ),
    ];
  } catch {
    return [];
  }
}

// Đổi danh sách mã thành chuỗi JSON để có thể ghi vào localStorage.
function writeStored(symbols: string[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(symbols));
}

/** User-picked tickers, stored in this browser. Not a product-wide fixed list. */
// Giữ danh sách theo dõi của trình duyệt và cung cấp hai thao tác thêm, bỏ mã cho các thành phần giao
// diện.
export function useWatchlist() {
  // useState trả về một cặp. symbols là giá trị của lần hiển thị hiện tại, setSymbols yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [symbols, setSymbols] = useState<string[]>(() =>
    typeof window === "undefined" ? [] : readStored(),
  );

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    // Khi tab khác sửa danh sách theo dõi, đọc lại thay đổi để tab này hiển thị các mã mới nhất.
    const onStorage = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY) setSymbols(readStored());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  // useCallback giữ tham chiếu đến hàm add cho tới khi một giá trị trong danh sách phụ thuộc đổi.
  const add = useCallback((symbol: string) => {
    const next = symbol.trim().toUpperCase();
    if (!next) return;
    setSymbols((current) => {
      if (current.includes(next)) return current;
      const updated = [...current, next];
      writeStored(updated);
      return updated;
    });
  }, []);

  const remove = useCallback((symbol: string) => {
    const target = symbol.trim().toUpperCase();
    setSymbols((current) => {
      const updated = current.filter((item) => item !== target);
      writeStored(updated);
      return updated;
    });
  }, []);

  return { symbols, add, remove };
}
