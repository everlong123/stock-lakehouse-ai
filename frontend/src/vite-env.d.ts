// Khai báo kiểu các biến môi trường Vite mà mã giao diện có thể truy cập.
/// <reference types="vite/client" />

// Khai báo kiểu cho biến môi trường Vite được truy cập từ mã giao diện.
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
}

// Gắn kiểu biến môi trường vào import.meta để TypeScript nhận diện import.meta.env.
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
