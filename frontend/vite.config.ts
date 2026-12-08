import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

// Tập trung cấu hình React, đường dẫn import, máy chủ phát triển và bản build Vite.
export default defineConfig(({ mode }) => {
  // Nạp biến môi trường theo chế độ Vite đang chạy, kể cả biến không mang tiền tố VITE_.
  const env = loadEnv(mode, process.cwd(), "");

  return {
    plugins: [react()],
    // Ánh xạ @ sang thư mục src để các component dùng đường dẫn import ổn định.
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "./src"),
      },
    },
    server: {
      port: 5173,
      host: "127.0.0.1",
      // Chuyển yêu cầu API từ Vite sang Uvicorn để trình duyệt gọi cùng origin khi phát triển.
      proxy: {
        "/api/v1": {
          target: "http://127.0.0.1:8000",
          changeOrigin: true,
          secure: false,
        },
      },
    },
    build: {
      // WHY THE VENDOR IS SPLIT
      // -----------------------
      // The build produced a single 871 kB bundle (253 kB gzipped) that
      // the browser had to download before the first page appeared.
      // The pages are now split with `React.lazy`, but the libraries
      // they share - the charting library, the markdown renderer, the
      // query client - stayed in the main chunk.
      //
      // Splitting them by library means the browser downloads and
      // caches each library ONCE, and a change to an application page
      // does not invalidate the library cache.
      rollupOptions: {
        output: {
          // Tách thư viện lớn để trình duyệt có thể dùng lại bộ nhớ đệm giữa các lần cập nhật giao diện.
          manualChunks: {
            react: ["react", "react-dom", "react-router-dom"],
            charts: ["recharts"],
            query: ["@tanstack/react-query"],
          },
        },
      },
      // The charting library alone is larger than this. The warning was
      // only noise before the split; now it names a real, separate
      // chunk that the browser caches on its own.
      chunkSizeWarningLimit: 700,
    },
  };
});
