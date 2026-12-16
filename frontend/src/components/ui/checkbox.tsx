// Đóng gói ô chọn dùng lại cho các trường bật hoặc tắt một tùy chọn.
import { InputHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

// Kiểu CheckboxProps mô tả dữ liệu có các trường như label. TypeScript dùng mô tả này để kiểm tra cách
// truyền và đọc dữ liệu.
interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: string;
}

// Ghép ô đánh dấu với nhãn và chuyển các thuộc tính còn lại vào input.
export function Checkbox({ label, className, ...props }: CheckboxProps) {
  return (
    <label className="flex min-h-11 cursor-pointer items-center gap-2 text-small text-ink">
      <input
        type="checkbox"
        className={cn("h-4 w-4 accent-primary", className)}
        {...props}
      />
      {label}
    </label>
  );
}
