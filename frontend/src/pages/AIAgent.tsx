import { ChatBox } from "@/components/agent/ChatBox";
import { PageHeader } from "@/components/common/PageHeader";
import { useI18n, t } from "@/lib/i18n";

// Kết hợp tiêu đề theo ngôn ngữ đang dùng với khung trò chuyện của Agent.
export function AIAgentPage() {
  // Lấy ngôn ngữ hiện tại để hiển thị tiêu đề phù hợp.
  const { locale } = useI18n();
  return (
    <div className="mx-auto max-w-[1240px] space-y-4">
      <div className="hidden md:block">
        <PageHeader
          section={t("nav.tools", locale)}
          title={t("agent.title", locale)}
          subtitle={t("agent.subtitle", locale)}
        />
      </div>
      {/* Khung hội thoại quản lý phần trao đổi với tác nhân AI. */}
      <ChatBox />
    </div>
  );
}
