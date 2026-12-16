// Bắt lỗi trong quá trình kết xuất React và hiển thị phần thay thế cho vùng gặp lỗi.
import { Component, ErrorInfo, ReactNode } from "react";
import { Button } from "@/components/ui/button";

// Kiểu ErrorBoundaryProps mô tả dữ liệu có các trường như children, fallback. TypeScript dùng mô tả
// này để kiểm tra cách truyền và đọc dữ liệu.
interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

// Kiểu ErrorBoundaryState mô tả dữ liệu có các trường như hasError, message. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

// Chặn lỗi phát sinh khi render cây con và hiển thị giao diện dự phòng.
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  // Trả về một đối tượng để nơi gọi truy cập các thuộc tính như hasError, message.
  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error.message };
  }

  // React gọi phương thức này khi thành phần con gặp lỗi để ghi nhận lỗi và thông tin vị trí.
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("UI error:", error, info);
  }

  // return chuyển giá trị của biểu thức this.props.children về chỗ gọi render.
  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;
      return (
        <div className="flex min-h-[40vh] items-center justify-center p-6">
          <div className="max-w-md rounded border border-hairline bg-surface p-6">
            <h3 className="font-display text-body font-semibold text-ink">Đã có lỗi xảy ra</h3>
            <p className="mt-1 text-small text-muted">{this.state.message}</p>
            <div className="mt-4">
              <Button onClick={() => window.location.reload()}>Tải lại trang</Button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}