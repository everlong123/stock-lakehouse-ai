import { useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";

// Kiểu DetailsProps mô tả dữ liệu có các trường như title, children, keepMounted. TypeScript dùng mô
// tả này để kiểm tra cách truyền và đọc dữ liệu.
interface DetailsProps {
  title: ReactNode;
  children: ReactNode;
  // Forms stay mounted for validation. Charts and data queries only run on demand.
  keepMounted?: boolean;
  defaultOpen?: boolean;
}

// Nhận tiêu đề và nội dung lồng bên trong qua children. Khi mở mục, React đưa nội dung vào trang.
// keepMounted cho phép giữ nội dung cả khi đóng.
export function Details({ title, children, keepMounted = false, defaultOpen = false }: DetailsProps) {
  // useState trả về một cặp. open là giá trị của lần hiển thị hiện tại, setOpen yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [open, setOpen] = useState(defaultOpen);
  return (
    <details open={open}
      className="group/disclosure min-w-0 border-t border-hairline"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 py-3 text-small font-semibold text-ink hover:text-primary [&::-webkit-details-marker]:hidden">
        <span>{title}</span>
        <ChevronDown aria-hidden size={17} className="shrink-0 text-muted group-open/disclosure:rotate-180" />
      </summary>
      {(open || keepMounted) && <div className="min-w-0 space-y-4 pb-4">{children}</div>}
    </details>
  );
}
