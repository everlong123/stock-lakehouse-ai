/**
 * Anchor — slide bảo vệ KLTN (academic / Swiss editorial).
 * node powerpoint/build_deck.js
 */
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const ROOT = path.resolve(__dirname, "..");
const FIG = path.join(ROOT, "KHOA_LUAN", "figures");
const SHOT = path.join(ROOT, "frontend", "logs", "anchor-audit");
const OUT = path.join(__dirname, "Anchor_Bao_ve_KLTN_v2.pptx");
const APPLY = path.join(
  process.env.USERPROFILE || "",
  "AppData/Local/Claude-3p/local-agent-mode-sessions/skills-plugin",
  "00000000-0000-4000-8000-000000000001",
  "8f2095e3-da40-468d-ad7d-55e915e7aa52/skills/pptx/scripts/apply_theme.js",
);

const BG = "F8FAFC";
const INK = "172B4D";
const MUTED = "64748B";
const LINE = "E2E8F0";
const COBALT = "2457C5";
const WHITE = "FFFFFF";
const NAVY = "0F2744";

const fig = (n) => path.join(FIG, n);
const shot = (n) => path.join(SHOT, n);
const hasFig = (n) => fs.existsSync(fig(n));
const hasShot = (n) => fs.existsSync(shot(n));

function hair(s, x, y, w, h, fill) {
  s.addShape("rect", {
    x, y, w, h,
    fill: { color: fill || WHITE },
    line: { color: LINE, pt: 0.75 },
  });
}

function rule(s, x, y, w) {
  s.addShape("rect", {
    x, y, w, h: 0.015,
    fill: { color: COBALT },
    line: { color: COBALT, pt: 0 },
  });
}

function kicker(s, t) {
  s.addText(t, {
    x: 0.55, y: 0.28, w: 12.2, h: 0.28,
    fontSize: 11, color: COBALT, bold: true, charSpacing: 1.2, margin: 0, isTextBox: true,
  });
}

function headline(s, t, y) {
  s.addText(t, {
    x: 0.55, y: y || 0.52, w: 12.2, h: 0.62,
    fontSize: 26, bold: true, color: INK, margin: 0, isTextBox: true,
  });
}

function caption(s, t, x, y, w) {
  s.addText(t, {
    x, y, w, h: 0.28, fontSize: 11, color: MUTED, italic: true, margin: 0, isTextBox: true,
  });
}

async function main() {
  const pres = new pptxgen();
  pres.defineLayout({ name: "WIDE", width: 13.333, height: 7.5 });
  pres.layout = "WIDE";
  pres.title = "Anchor — Bảo vệ khóa luận tốt nghiệp";
  pres.author = "Sinh viên thực hiện";
  pres.subject = "Data Lakehouse phân tích và dự báo chứng khoán";

  pres.defineSlideMaster({
    title: "LIGHT",
    background: { color: BG },
    objects: [
      {
        text: {
          text: "Anchor  ·  Khóa luận tốt nghiệp  ·  HCMUTE",
          options: { x: 0.55, y: 7.16, w: 9.5, h: 0.22, fontSize: 10, color: MUTED, margin: 0, isTextBox: true },
        },
      },
    ],
    slideNumber: { x: 12.45, y: 7.14, color: MUTED, fontSize: 10 },
  });
  pres.defineSlideMaster({
    title: "NAVY",
    background: { color: NAVY },
  });

  const L = () => pres.addSlide({ masterName: "LIGHT" });
  const D = () => pres.addSlide({ masterName: "NAVY" });

  // ── 1 Cover
  {
    const s = D();
    s.addShape("rect", { x: 0, y: 0, w: 0.14, h: 7.5, fill: { color: COBALT }, line: { color: COBALT, pt: 0 } });
    s.addText("KHÓA LUẬN TỐT NGHIỆP  ·  KHOA CÔNG NGHỆ THÔNG TIN", {
      x: 0.7, y: 1.55, w: 11.8, h: 0.32, fontSize: 12, color: "8BA3C7", charSpacing: 1.4, margin: 0, isTextBox: true,
    });
    s.addText("Anchor", {
      x: 0.7, y: 2.05, w: 11.8, h: 0.7, fontSize: 44, bold: true, color: WHITE, margin: 0, isTextBox: true,
    });
    s.addText("Nền tảng Data Lakehouse phân tích và dự báo chứng khoán", {
      x: 0.7, y: 2.8, w: 11.5, h: 0.7, fontSize: 20, color: "D6DEE8", margin: 0, isTextBox: true,
    });
    s.addShape("rect", { x: 0.7, y: 3.7, w: 2.2, h: 0.04, fill: { color: COBALT }, line: { color: COBALT, pt: 0 } });
    s.addText("Trường Đại học Sư phạm Kỹ thuật TP.HCM  ·  2026\nSinh viên: ……………………    MSSV: ……………………    GVHD: TS. ……………………", {
      x: 0.7, y: 5.85, w: 11.5, h: 0.7, fontSize: 13, color: "8BA3C7", margin: 0, isTextBox: true,
    });
    s.addNotes(
      "Mở: đây là prototype học thuật, không phải sản phẩm giao dịch. Tên Anchor = mốc bar đóng cửa gần nhất. Một sinh viên. 12–14 phút. Chuyển: bài toán không phải “dự báo thắng thị trường”.",
    );
  }

  // ── 2 Problem
  {
    const s = L();
    kicker(s, "01  ·  ĐỊNH NGHĨA BÀI TOÁN");
    headline(s, "Ba lỗ kỹ thuật khi học máy trên chuỗi giá");
    const cols = [
      ["Dữ liệu không đồng nhất", "Nhiều nguồn (Yahoo, SSI, Finnhub), lệch múi giờ, trùng bar, gãy thang 1000, bar giữa phiên chưa đóng."],
      ["Rò thông tin tương lai", "Shuffle chuỗi, nhãn vượt cutoff, tín hiệu kỹ thuật khớp cùng nến đóng cửa — metric ảo."],
      ["Thiếu đối chứng", "MAE thấp không nghĩa gì nếu không so persistence (mai = hôm nay) và mua-và-giữ cùng phí."],
    ];
    cols.forEach((c, i) => {
      const x = 0.55 + i * 4.15;
      s.addShape("rect", { x, y: 1.45, w: 0.08, h: 4.7, fill: { color: COBALT }, line: { color: COBALT, pt: 0 } });
      s.addText(String(i + 1).padStart(2, "0"), {
        x: x + 0.3, y: 1.5, w: 3.5, h: 0.4, fontSize: 14, color: COBALT, bold: true, margin: 0, isTextBox: true,
      });
      s.addText(c[0], {
        x: x + 0.3, y: 2.05, w: 3.55, h: 1.15, fontSize: 20, bold: true, color: INK, margin: 0, isTextBox: true,
      });
      s.addText(c[1], {
        x: x + 0.3, y: 3.35, w: 3.55, h: 2.4, fontSize: 15, color: MUTED, margin: 0, isTextBox: true,
      });
    });
    s.addNotes(
      "Đóng góp không phải LSTM mới. Hội đồng hay hỏi “có gì mới”: trả lời là hệ thống kiểm chứng được. 40 giây. Chuyển: phạm vi làm gì / không làm gì.",
    );
  }

  // ── 3 Objectives
  {
    const s = L();
    kicker(s, "02  ·  MỤC TIÊU VÀ PHẠM VI");
    headline(s, "Mục tiêu: pipeline kiểm chứng được, không phải chiến lược thắng");
    const left = [
      ["Trong phạm vi", "Ingest EOD → Bronze/Silver/Gold (Parquet/MinIO)\nBa mô hình: LR, ARIMA, LSTM\nHold-out tách khỏi model phục vụ\nBacktest next-bar, phí, slippage, buy-and-hold\nWalk-forward luật cố định trên 102 mã\nWeb 7 trang + FastAPI"],
    ];
    hair(s, 0.55, 1.4, 6.0, 5.15);
    s.addText("Đã triển khai", {
      x: 0.8, y: 1.6, w: 5.5, h: 0.35, fontSize: 13, color: COBALT, bold: true, margin: 0, isTextBox: true,
    });
    s.addText(left[0][1], {
      x: 0.8, y: 2.1, w: 5.5, h: 4.1, fontSize: 16, color: INK, margin: 0, isTextBox: true,
    });
    hair(s, 6.8, 1.4, 5.95, 5.15);
    s.addText("Ngoài phạm vi (cố ý)", {
      x: 7.05, y: 1.6, w: 5.5, h: 0.35, fontSize: 13, color: COBALT, bold: true, margin: 0, isTextBox: true,
    });
    s.addText("Kafka, Iceberg, streaming, tin tức\nTransformer, RL, XGBoost\nPBO / CPCV (Lopez de Prado)\nTối ưu tham số trên train (WFO Pardo)\nLệnh thật, đăng nhập, tick realtime", {
      x: 7.05, y: 2.1, w: 5.5, h: 4.1, fontSize: 16, color: INK, margin: 0, isTextBox: true,
    });
    s.addNotes(
      "Kafka/Iceberg đã gỡ 10/11/2026; tin tức 12/11. Lý do: batch ngày đủ, máy không gánh phân tán. Câu hỏi: “sao không Spark?” — không có cụm, không cần. 50 giây.",
    );
  }

  // ── 4 Architecture vector
  {
    const s = L();
    kicker(s, "03  ·  THIẾT KẾ HỆ THỐNG");
    headline(s, "Một nhánh dữ liệu: giá → kho → mô hình → API → web");
    const layers = [
      { y: 1.45, label: "Nguồn", items: ["Yahoo / yfinance", "SSI iBoard", "Finnhub · AV"] },
      { y: 2.7, label: "Lakehouse", items: ["Bronze", "Silver", "Gold"] },
      { y: 3.95, label: "Tính toán", items: ["Train / predict", "Backtest + WF", "Sổ dự báo"] },
      { y: 5.2, label: "Phục vụ", items: ["FastAPI", "React 7 trang", "Agent 17 tool"] },
    ];
    layers.forEach((row) => {
      s.addText(row.label, {
        x: 0.55, y: row.y + 0.22, w: 1.7, h: 0.4, fontSize: 12, color: MUTED, bold: true, margin: 0, isTextBox: true,
      });
      row.items.forEach((it, i) => {
        const x = 2.4 + i * 3.5;
        s.addShape("rect", {
          x, y: row.y, w: 3.25, h: 0.85,
          fill: { color: WHITE },
          line: { color: LINE, pt: 1 },
        });
        s.addText(it, {
          x: x + 0.15, y: row.y + 0.22, w: 2.95, h: 0.42, fontSize: 14, color: INK, margin: 0, isTextBox: true,
        });
      });
    });
    s.addNotes(
      "Metadata MySQL; file lớn Parquet trên MinIO. Scheduler cron EOD, không Kafka. Chuyển sang vì sao 3 tầng.",
    );
  }

  // ── 5 Medallion
  {
    const s = L();
    kicker(s, "03  ·  DATA LAKEHOUSE");
    headline(s, "Bronze giữ nguyên · Silver rửa · Gold tính chỉ báo");
    if (hasFig("fig02_luong_du_lieu_3_tang.png")) {
      s.addImage({ path: fig("fig02_luong_du_lieu_3_tang.png"), x: 6.35, y: 1.35, w: 6.4, h: 5.4 });
    }
    [
      ["Bronze", "Append-only. Giữ raw + nguồn. Partition symbol/year/month."],
      ["Silver", "UTC, dedupe, plausibility, sửa thang. Bar forming tách snapshot."],
      ["Gold", "SMA, RSI, MACD… Nhãn shift sau cutoff. Đầu vào train/backtest."],
    ].forEach((r, i) => {
      s.addText(r[0], {
        x: 0.55, y: 1.5 + i * 1.55, w: 5.5, h: 0.35, fontSize: 16, bold: true, color: COBALT, margin: 0, isTextBox: true,
      });
      s.addText(r[1], {
        x: 0.55, y: 1.9 + i * 1.55, w: 5.5, h: 0.9, fontSize: 15, color: INK, margin: 0, isTextBox: true,
      });
    });
    s.addNotes(
      "Hỏi “sao không warehouse SQL?”: nến 10 năm nhiều mã — object store rẻ hơn MySQL. MySQL chỉ lần chạy, registry, sổ predictions. 50 giây.",
    );
  }

  // ── 6 Pipeline
  {
    const s = L();
    kicker(s, "03  ·  PIPELINE");
    headline(s, "Batch cuối ngày, failover nguồn, cổng bảy lớp");
    const steps = ["Thu thập", "Bronze", "Silver", "Gold", "Quality gate", "Train / EOD predict"];
    steps.forEach((st, i) => {
      const x = 0.55 + i * 2.1;
      s.addShape("rect", {
        x, y: 1.45, w: 1.95, h: 0.7,
        fill: { color: i === 4 ? COBALT : WHITE },
        line: { color: i === 4 ? COBALT : LINE, pt: 1 },
      });
      s.addText(st, {
        x, y: 1.58, w: 1.95, h: 0.45, fontSize: 12, align: "center", color: i === 4 ? WHITE : INK, margin: 0, isTextBox: true,
      });
    });
    s.addText("Nguồn: Yahoo (không key) · SSI (HOSE/HNX/UPCoM) · Finnhub/AV dự phòng · multi_source failover.\nInterval triển khai: 1d. Không tick. ~1000 mã Gold trên môi trường demo.\nCổng: plausibility, khớp tầng, đọc được, freshness, nguồn, forming, thống nhất provider.\nLive từng failed ACH (layer_agreement) — cổng đúng khi từ chối; demo không dùng ACH.", {
      x: 0.55, y: 2.45, w: 12.2, h: 2.4, fontSize: 16, color: INK, margin: 0, isTextBox: true,
    });
    if (hasFig("fig14_cong_chat_luong_du_lieu.png")) {
      s.addImage({ path: fig("fig14_cong_chat_luong_du_lieu.png"), x: 8.4, y: 4.55, w: 4.4, h: 2.2 });
    }
    s.addNotes(
      "Không pretent mọi mã sạch. Chuyển: stack và lý do chọn.",
    );
  }

  // ── 7 Stack
  {
    const s = L();
    kicker(s, "03  ·  CÔNG NGHỆ");
    headline(s, "Chọn theo ràng buộc máy và bài toán batch ngày");
    s.addTable(
      [
        [
          { text: "Tầng", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "Công nghệ", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "Lý do trong đồ án", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
        ],
        ["API", "Python 3.11, FastAPI, Pydantic v2", "Schema chặt, đủ REST cho web và agent"],
        ["Kho", "MinIO (Parquet) + MySQL 8", "Tách file lớn / metadata; không Iceberg"],
        ["ML", "sklearn, statsmodels, PyTorch", "Ba họ mô hình, cùng hợp đồng predict"],
        ["Backtest", "Engine tự viết", "Kiểm soát shift(1), phí, benchmark"],
        ["Web", "React 18, Vite, TypeScript", "Bảy trang đọc API thật"],
        ["Agent", "Gemini hoặc keyword router", "17 tool; không bịa số ngoài API"],
        ["Đã gỡ", "Kafka, Iceberg, tin tức", "Batch đủ; giảm bề mặt lỗi"],
      ],
      {
        x: 0.55, y: 1.35, w: 12.2, colW: [2.0, 4.3, 5.9],
        fontFace: "Calibri", fontSize: 13, color: INK, valign: "middle", align: "left",
        border: [
          { color: LINE, pt: 0.5 },
          { color: LINE, pt: 0.5 },
          { color: LINE, pt: 0.5 },
          { color: LINE, pt: 0.5 },
        ],
      },
    );
    s.addNotes(
      "Không gọi đây là stack tối ưu. Gọi là đủ prototype. 40 giây.",
    );
  }

  // ── 8 Implementation screenshots
  {
    const s = L();
    kicker(s, "04  ·  TRIỂN KHAI GIAO DIỆN");
    headline(s, "Bảy trang đọc cùng một kho Gold");
    const shots = [
      ["desktop-vi-dashboard.png", "Tổng quan"],
      ["desktop-vi-forecast.png", "Dự báo"],
      ["desktop-vi-backtesting.png", "Chiến lược"],
      ["desktop-vi-market.png", "Thị trường"],
    ];
    shots.forEach((p, i) => {
      const x = 0.55 + (i % 2) * 6.35;
      const y = 1.28 + Math.floor(i / 2) * 2.85;
      hair(s, x, y, 6.15, 2.7);
      if (hasShot(p[0])) {
        s.addImage({ path: shot(p[0]), x: x + 0.12, y: y + 0.12, w: 5.9, h: 2.15 });
      }
      caption(s, p[1] + "  ·  ảnh chụp UI thật", x + 0.12, y + 2.32, 5.9);
    });
    s.addNotes(
      "Watchlist do người dùng chọn, không list cứng. Demo 4 màn: dashboard, nến, forecast h=5, MA vs hold. Không mở agent/horizon 30. 45 giây.",
    );
  }

  // ── 9 Forecast
  {
    const s = L();
    kicker(s, "04  ·  DỰ BÁO");
    headline(s, "Ba mô hình, một hợp đồng; bằng chứng là hold-out 1 bước");
    s.addTable(
      [
        [
          { text: "Mô hình", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "Đầu vào", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "N phiên", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
        ],
        ["Linear Regression", "Chỉ báo Gold, 1 bước", "Lặp: nhồi close dự báo, tính lại SMA"],
        ["ARIMA", "Chuỗi close đơn biến", "forecast(N) của statsmodels"],
        ["LSTM", "Cửa sổ ~60, target close_t+1/close", "Cùng kiểu lặp 1 bước"],
      ],
      {
        x: 0.55, y: 1.28, w: 12.2, colW: [3.2, 4.4, 4.6],
        fontFace: "Calibri", fontSize: 14, color: INK, valign: "middle",
        border: [{ color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }],
      },
    );
    hair(s, 0.55, 3.55, 6.0, 2.95);
    s.addText("Chấm điểm", {
      x: 0.8, y: 3.75, w: 5.5, h: 0.32, fontSize: 13, color: COBALT, bold: true, margin: 0, isTextBox: true,
    });
    s.addText("Fit trên train. Chấm test độc lập + persistence. Đây là bằng chứng.", {
      x: 0.8, y: 4.2, w: 5.5, h: 1.9, fontSize: 16, color: INK, margin: 0, isTextBox: true,
    });
    s.addShape("rect", {
      x: 6.8, y: 3.55, w: 5.95, h: 2.95, fill: { color: NAVY }, line: { color: NAVY, pt: 0 },
    });
    s.addText("Phục vụ / đường 30 phiên", {
      x: 7.05, y: 3.75, w: 5.5, h: 0.32, fontSize: 13, color: "8BA3C7", bold: true, margin: 0, isTextBox: true,
    });
    s.addText("Có thể refit full lịch sử. Đường tương lai là kỳ vọng lặp, không phải nến thật. Demo horizon = 5.", {
      x: 7.05, y: 4.2, w: 5.5, h: 1.9, fontSize: 16, color: WHITE, margin: 0, isTextBox: true,
    });
    s.addNotes(
      "Directional ~49% AAPL ≈ random — nói thẳng. LSTM không “thắng” nếu số không thắng. Sổ: ghi trước phiên, chấm sau, không sửa abs_error. 60 giây.",
    );
  }

  // ── 10 Backtest
  {
    const s = L();
    kicker(s, "04  ·  BACKTEST");
    headline(s, "Tín hiệu đóng cửa t, khớp nến t+1");
    if (hasFig("fig04_timeline_backtest.png")) {
      s.addImage({ path: fig("fig04_timeline_backtest.png"), x: 7.0, y: 1.35, w: 5.75, h: 5.3 });
    }
    const pts = [
      ["execution_signal = signals.shift(1)", "engine.py — không khớp cùng nến đóng"],
      ["Phí 0,1% hai phía", "Tham số mô phỏng, cùng hold"],
      ["Slippage 0,05%", "Không phải phí sàn thật"],
      ["Long-only, all-in", "MA 20/50 và RSI — luật cố định"],
      ["Vốn theo tiền niêm yết", "AAPL = USD, FPT = VND, không FX"],
    ];
    pts.forEach((p, i) => {
      s.addText(p[0], {
        x: 0.55, y: 1.4 + i * 0.95, w: 6.2, h: 0.35, fontSize: 15, bold: true, color: INK, margin: 0, isTextBox: true,
      });
      s.addText(p[1], {
        x: 0.55, y: 1.75 + i * 0.95, w: 6.2, h: 0.4, fontSize: 13, color: MUTED, margin: 0, isTextBox: true,
      });
    });
    s.addNotes(
      "Pardo: next-bar + phí. Không tối ưu MA trên train. Hỏi look-ahead: chỉ shift(1) và cắt nhãn. 50 giây.",
    );
  }

  // ── 11 Walk-forward
  {
    const s = L();
    kicker(s, "04  ·  WALK-FORWARD");
    headline(s, "Luật cố định, lăn thời gian — không phải WFO tối ưu tham số");
    if (hasFig("fig05_walk_forward.png")) {
      s.addImage({ path: fig("fig05_walk_forward.png"), x: 0.5, y: 1.3, w: 12.3, h: 4.55 });
    }
    caption(s, "Train = warmup chỉ báo. Excess return từng cửa sổ so với mua-và-giữ. Không PBO/CPCV.", 0.55, 6.0, 12.2);
    s.addNotes(
      "Hội đồng hay nhầm WFO Pardo. Nói: không search MA trên cửa sổ train. 40 giây. Chuyển số đa mã.",
    );
  }

  // ── 12 Results
  {
    const s = L();
    kicker(s, "05  ·  THỰC NGHIỆM");
    headline(s, "102 mã · 14 nhóm · 3.722 cửa sổ  ·  đo 20/11/2026");
    s.addTable(
      [
        [
          { text: "Chỉ số", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "MA 20/50", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "RSI", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
          { text: "Mua-và-giữ", options: { fill: { color: NAVY }, color: WHITE, bold: true } },
        ],
        ["Trung vị lợi nhuận OOS", "0,25%", "0,38%", "2,28%"],
        ["Trung vị Sharpe", "−0,032", "0,133", "0,428"],
        ["Max drawdown (trung vị)", "−4,71%", "−2,12%", "−12,14%"],
        ["Tỷ lệ mã có lãi", "60,8%", "67,6%", "88,2%"],
        ["Tỷ lệ mã thắng hold", "9,8%", "14,7%", "—"],
        ["Trung vị excess / cửa sổ", "−2,45%", "−0,56%", "—"],
      ],
      {
        x: 0.55, y: 1.28, w: 12.2, colW: [4.1, 2.7, 2.7, 2.7],
        fontFace: "Calibri", fontSize: 14, color: INK, align: "center", valign: "middle",
        border: [{ color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }, { color: LINE, pt: 0.5 }],
      },
    );
    s.addText("Kết luận đo được: timing giảm drawdown, không vượt mua-và-giữ trên mẫu này. 0 mã lỗi chạy. Không chọn lọc mã để làm đẹp bảng.", {
      x: 0.55, y: 5.85, w: 12.2, h: 0.7, fontSize: 15, color: INK, margin: 0, isTextBox: true,
    });
    s.addNotes(
      "Đây là slide quan trọng nhất. Đọc chậm. Thua hold không phải fail đồ án — fail là không đo. 70 giây.",
    );
  }

  // ── 13 Agent
  {
    const s = L();
    kicker(s, "04  ·  AI AGENT (PHỤ)");
    headline(s, "Số lấy từ API; không phải trụ bảo vệ");
    if (hasShot("desktop-vi-agent.png")) {
      hair(s, 6.55, 1.3, 6.2, 5.2);
      s.addImage({ path: shot("desktop-vi-agent.png"), x: 6.7, y: 1.45, w: 5.9, h: 4.7 });
    }
    [
      "17 tool, 4 nhóm (giá, chỉ báo, forecast, backtest/hệ thống)",
      "Gemini hoặc router từ khóa nếu không có khóa",
      "Chat ≤ 4000 ký tự; horizon 1–30",
      "Không đăng nhập, không XGBoost",
      "Không diễn agent trong 5 phút demo",
    ].forEach((t, i) => {
      s.addText(t, {
        x: 0.55, y: 1.45 + i * 0.85, w: 5.8, h: 0.7, fontSize: 15, color: INK, margin: 0, isTextBox: true,
      });
    });
    s.addNotes(
      "Hỏi “ChatGPT nội bộ?”: không. Tool-calling có giới hạn Pydantic. 30 giây.",
    );
  }

  // ── 14 Look-ahead reminder
  {
    const s = L();
    kicker(s, "05  ·  CHỐNG RÒ RỈ");
    headline(s, "Ba lớp: cắt thời gian, cắt nhãn, khớp nến sau");
    if (hasFig("fig06_ba_lop_chong_ro_ri.png")) {
      s.addImage({ path: fig("fig06_ba_lop_chong_ro_ri.png"), x: 0.7, y: 1.3, w: 11.9, h: 5.3 });
    }
    s.addNotes(
      "Scaler fit train. Sổ bất biến sau khi chấm. 35 giây.",
    );
  }

  // ── 15 Limitations
  {
    const s = L();
    kicker(s, "06  ·  HẠN CHẾ");
    headline(s, "Prototype local; chiến lược naive không in tiền");
    const lim = [
      ["Dữ liệu", "Chỉ EOD. Quality gate có thể đỏ từng mã. Phụ thuộc API miễn phí."],
      ["Mô hình", "Không SOTA. 30 bước = kỳ vọng. Directional gần random trên mẫu AAPL đã xem."],
      ["Backtest", "Không PBO, không chi phí vay, không short. Phí là tham số."],
      ["Vận hành", "Một máy, Docker Compose. Không HA, không lệnh thật."],
    ];
    lim.forEach((r, i) => {
      const y = 1.4 + i * 1.25;
      s.addShape("rect", { x: 0.55, y, w: 0.08, h: 1.05, fill: { color: COBALT }, line: { color: COBALT, pt: 0 } });
      s.addText(r[0], {
        x: 0.9, y, w: 2.4, h: 1.05, fontSize: 16, bold: true, color: INK, valign: "middle", margin: 0, isTextBox: true,
      });
      s.addText(r[1], {
        x: 3.4, y, w: 9.3, h: 1.05, fontSize: 16, color: MUTED, valign: "middle", margin: 0, isTextBox: true,
      });
    });
    s.addNotes(
      "Hướng tiếp: CPCV nếu có thời gian; không hứa. 40 giây.",
    );
  }

  // ── 16 Close
  {
    const s = D();
    s.addShape("rect", { x: 0, y: 0, w: 0.14, h: 7.5, fill: { color: COBALT }, line: { color: COBALT, pt: 0 } });
    s.addText("Kết luận", {
      x: 0.7, y: 1.7, w: 12, h: 0.4, fontSize: 14, color: "8BA3C7", charSpacing: 1.5, margin: 0, isTextBox: true,
    });
    s.addText("Đã xây pipeline ingest–lakehouse–dự báo–backtest\nđo được trên hold-out và trên 102 mã.", {
      x: 0.7, y: 2.25, w: 12, h: 1.5, fontSize: 26, bold: true, color: WHITE, margin: 0, isTextBox: true,
    });
    s.addText("Bằng chứng không phải đường 30 phiên.\nChiến lược kỹ thuật naive không vượt mua-và-giữ trên mẫu đã chạy.", {
      x: 0.7, y: 4.0, w: 11.5, h: 1.0, fontSize: 16, color: "D6DEE8", margin: 0, isTextBox: true,
    });
    s.addText("Trân trọng cảm ơn hội đồng.", {
      x: 0.7, y: 6.35, w: 11, h: 0.35, fontSize: 14, color: "8BA3C7", margin: 0, isTextBox: true,
    });
    s.addNotes("Dừng. Không đọc slogan. Sẵn sàng câu hỏi: look-ahead, thua hold, Kafka, LSTM, quality gate.");
  }

  await pres.writeFile({ fileName: OUT });
  if (fs.existsSync(APPLY)) {
    try {
      const { applyTheme } = require(APPLY);
      await applyTheme(OUT, {
        name: "Anchor Academic",
        headFontFace: "Calibri",
        bodyFontFace: "Calibri",
        colors: {
          dk1: INK, lt1: BG, dk2: NAVY, lt2: WHITE,
          accent1: COBALT, accent2: "06B6D4", accent3: MUTED,
          accent4: "334155", accent5: "94A3B8", accent6: "0EA5E9",
          hlink: COBALT, folHlink: "1D4ED8",
        },
      });
    } catch (e) {
      console.warn("applyTheme skipped", e.message);
    }
  }
  console.log("wrote", OUT);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
