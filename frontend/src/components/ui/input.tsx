// Áp dụng kiểu nhập liệu chung và chuyển các thuộc tính xuống trường HTML.
import { InputHTMLAttributes, forwardRef } from "react";
import { cn } from "@/lib/utils";

// Chuyển ref và các thuộc tính nhận được tới phần tử input gốc.
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "h-9 w-full rounded border border-hairline bg-surface px-3 text-small text-ink outline-none transition-colors placeholder:text-muted focus:border-primary",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";
