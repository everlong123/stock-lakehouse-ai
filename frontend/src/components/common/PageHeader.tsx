// Gom tiêu đề và các thao tác của trang thành bố cục dùng chung.
import { ReactNode } from "react";

// Kiểu PageHeaderProps mô tả dữ liệu có các trường như section, title, subtitle. TypeScript dùng mô tả
// này để kiểm tra cách truyền và đọc dữ liệu.
interface PageHeaderProps {
  /** The section this page belongs to, e.g. "Dữ liệu", "Mô hình". */
  section?: string;
  title: string;
  subtitle?: string;
  /** A badge or chip that names the page's subject, e.g. the symbol. */
  aside?: ReactNode;
  actions?: ReactNode;
}

/**
 * The page header.
 *
 * WHY THE SUBTITLE IS MUTED AND SHORT: it is context, not content. If it
 * needs two sentences it belongs in the body, not under the title.
 *
 * A title, one line of context, and a hairline separate the header from
 * the content without enclosing it in another card.
 */
// Tập hợp tiêu đề, mô tả và các hành động ở đầu trang.
export function PageHeader({
  title,
  subtitle,
  aside,
  actions,
}: PageHeaderProps) {
  return (
    <div className="section-head">
      <div className="min-w-0">
        <h1 className="font-display text-display font-semibold text-ink">{title}</h1>
        {subtitle ? (
          <p className="section-sub mt-1 max-w-xl">{subtitle}</p>
        ) : null}
      </div>
      {aside || actions ? (
        <div className="flex flex-wrap items-center gap-3">
          {aside}
          {actions}
        </div>
      ) : null}
    </div>
  );
}
