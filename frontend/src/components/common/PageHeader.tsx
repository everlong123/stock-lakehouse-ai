// Gom tiêu đề và các thao tác của trang thành bố cục dùng chung.
import { ReactNode } from "react";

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
 * WHY THE SECTION CAPTION: the navigation is grouped into three clusters
 * (data / models / tools) and this caption tells the reader which one
 * they are inside. It is the same 12px uppercase mono label the nav bar
 * uses for its cluster captions, so the page header and the nav bar read
 * as one system rather than as two decorations that happen to look alike.
 *
 * WHY THE SUBTITLE IS MUTED AND SHORT: it is context, not content. If it
 * needs two sentences it belongs in the body, not under the title.
 *
 * A title, one line of context, and a hairline separate the header from
 * the content without enclosing it in another card.
 */
// Tập hợp tiêu đề, mô tả và các hành động ở đầu trang.
export function PageHeader({
  section,
  title,
  subtitle,
  aside,
  actions,
}: PageHeaderProps) {
  return (
    <div className="section-head">
      <div className="min-w-0">
        {section ? (
          <div className="mb-2 font-mono text-label uppercase text-muted">{section}</div>
        ) : null}
        {/*
          WHY THE PAGE TITLE IS THE DISPLAY SIZE: it is the largest text
          on the page and it names the page. The previous size (24px) was
          the same step the section titles use, so a page title and a
          section title were indistinguishable — the reader lost the
          top of the hierarchy. The display step restores it.
        */}
        <h1 className="font-display text-display font-bold text-ink">{title}</h1>
        {subtitle ? (
          <p className="section-sub mt-2 max-w-3xl">{subtitle}</p>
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
