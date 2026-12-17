import { useState } from "react";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { rateAnswer } from "@/api/agent";
import { useI18n } from "@/lib/i18n";
import { Feedback, Vote, VoteReason } from "@/types/agent";

const reasons = [
  ["symbol", "Sai mã", "Wrong symbol"],
  ["date", "Sai ngày", "Wrong date"],
  ["numbers", "Sai số liệu", "Wrong numbers"],
  ["intent", "Hiểu sai ý", "Misunderstood"],
  ["other", "Khác", "Other"],
] as const;

// Chỉ đổi trạng thái sau khi máy chủ xác nhận. Bấm lại lựa chọn đang sáng để bỏ.
export function AnswerFeedback({ id, feedback, feedback_reason, onSaved }:
  Feedback & { onSaved: (vote: Feedback) => void }) {
  const vi = useI18n().locale === "vi";
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  const save = async (vote: Vote, reason: VoteReason = null) => {
    setSaving(true);
    setFailed(false);
    try {
      onSaved(await rateAnswer(id, vote, reason));
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-1 text-small text-muted" aria-busy={saving}>
      {(["up", "down"] as const).map((vote) => {
        const Icon = vote === "up" ? ThumbsUp : ThumbsDown;
        const label = vote === "up" ? (vi ? "Hữu ích" : "Helpful") : (vi ? "Chưa hữu ích" : "Not helpful");
        return (
          <button key={vote} type="button" disabled={saving}
            aria-label={label} title={label} aria-pressed={feedback === vote}
            onClick={() => void save(feedback === vote ? null : vote)}
            className="grid h-9 w-9 place-items-center rounded hover:bg-surface-2 aria-pressed:bg-surface-2 aria-pressed:text-primary">
            <Icon size={16} strokeWidth={feedback === vote ? 2.8 : 1.7} />
          </button>
        );
      })}
      {feedback === "down" && (
        <select disabled={saving} value={feedback_reason ?? ""}
          aria-label={vi ? "Lý do đánh giá" : "Reason for rating"}
          className="h-8 rounded border border-hairline bg-surface px-2"
          onChange={(event) => void save("down", (event.target.value || null) as VoteReason)}>
          <option value="">{vi ? "Lý do (tùy chọn)" : "Reason (optional)"}</option>
          {reasons.map(([key, vn, en]) => <option key={key} value={key}>{vi ? vn : en}</option>)}
        </select>
      )}
      <span role="status" className={failed ? "text-negative" : "sr-only"}>
        {failed ? (vi ? "Chưa lưu được. Bạn thử lại nhé." : "Could not save. Try again.")
          : feedback && (vi ? "Đã lưu đánh giá" : "Rating saved")}
      </span>
    </div>
  );
}
