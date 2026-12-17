"""Small public corpora. Hybrid BM25 + local latent semantic embeddings, no network for guides."""
import math
import re
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache
from typing import Literal

import sqlite_vec
from pydantic import BaseModel, Field
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from app.agent import semantic
from app.agent.finance_guide import CLOSING_PRICE, fold_text
from app.agent.tools.fundamental_tools import get_income_statement
from app.agent.tools.global_tools import market_news
from app.agent.tools.system_tools import PUBLIC_GUIDES


# Mẫu dữ liệu gửi cho công cụ tìm kiếm. Field giới hạn độ dài câu hỏi và số tài liệu được lấy.
class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=320)
    kind: Literal["guide", "news", "report"]
    symbol: str | None = None
    limit: int = Field(default=3, ge=1, le=5)


ALIASES = {"AAPL": "Apple", "MSFT": "Microsoft", "TSLA": "Tesla", "NVDA": "Nvidia",
           "GOOGL": "Alphabet", "VCB": "Vietcombank", "AMZN": "Amazon"}
STOP = set("la cua co va trong cho hay toi nay mot gi sao ve thi the nao ma do nhung giai thich tin tuc".split())


# Chuẩn hóa câu hỏi và tách thành danh sách từ dùng để tìm kiếm. Những từ phổ biến ít giúp phân biệt tài
# liệu được bỏ qua.
def terms(value):
    text = fold_text(value)
    text = re.sub(rf"\b(?:{CLOSING_PRICE})\b", "closingprice", text)
    text = re.sub(r"\b(tra cuu|tai lieu|kien thuc)\b", " ", text)
    return [t for t in re.findall(r"[a-z0-9]+", text) if t not in STOP and len(t) > 1]


# Lưu hai cách tra cứu cho cùng bộ tài liệu trong SQLite để kết hợp kết quả theo từ và theo vector.
class HybridIndex:
    # Biến văn bản thành các dãy số bằng TF-IDF, giảm số chiều khi đủ dữ liệu, rồi ghi từ và vector vào
    # hai bảng có cùng mã dòng.
    def __init__(self, docs):
        self.docs = docs
        self.embeddings = semantic.encode([d["text"] for d in docs])
        self.lock = threading.Lock()
        # Trong biểu thức tạo texts, d lần lượt nhận từng phần tử của docs.
        texts = [" ".join(terms(d["text"])) for d in docs]
        self.encoder = TfidfVectorizer(ngram_range=(1, 2))
        matrix = self.encoder.fit_transform(texts)
        self.svd = None
        if len(docs) >= 4 and matrix.shape[1] >= 4:
            self.svd = TruncatedSVD(n_components=min(32, len(docs) // 2, matrix.shape[1]-1), random_state=42)
            vectors = self.svd.fit_transform(matrix)
        else:
            vectors = matrix.toarray()
        db = self.db = sqlite3.connect(":memory:", check_same_thread=False)
        db.enable_load_extension(True)
        try:
            sqlite_vec.load(db)
        finally:
            db.enable_load_extension(False)
        db.execute("CREATE VIRTUAL TABLE words USING fts5(body)")
        db.execute(f"CREATE VIRTUAL TABLE vectors USING vec0(v float[{vectors.shape[1]}])")
        db.executemany("INSERT INTO words(rowid,body) VALUES (?,?)", enumerate(texts, 1))
        db.executemany("INSERT INTO vectors(rowid,v) VALUES (?,?)",
                       ((i, vec.tobytes()) for i, vec in enumerate(normalize(vectors).astype('float32'), 1)))
        db.commit()

    # Tra từ khóa trong bảng words và tìm vector gần câu hỏi trong bảng vectors. Tài liệu đứng cao trong
    # cả hai danh sách nhận điểm cộng từ cả hai.
    def search(self, query, limit, *, original=None, mode="hybrid"):
        tokens = list(dict.fromkeys(terms(query)))[:32]
        if not tokens:
            return []
        sparse = self.encoder.transform([" ".join(tokens)])
        vector_query = (semantic.encode([original or query], query=True)
                        if mode == "hybrid" and self.embeddings is not None else None)
        if not sparse.nnz and vector_query is None:
            return []
        # Python xét self.svd rồi chỉ tính nhánh được chọn để gán cho dense.
        dense = self.svd.transform(sparse) if self.svd else sparse.toarray()
        vector = normalize(dense).astype("float32").tobytes()
        with self.lock:
            lexical = self.db.execute("SELECT rowid FROM words WHERE words MATCH ? ORDER BY rank LIMIT 12",
                                      (" OR ".join(f'"{t}"' for t in tokens),)).fetchall()
            latent = self.db.execute("SELECT rowid,distance FROM vectors WHERE v MATCH ? AND k=12 ORDER BY distance",
                                       (vector,)).fetchall()
        if mode == "bm25":
            return [self.docs[i-1] for i, in lexical[:limit]]
        scores = {}
        rankings = [[i for i, in lexical], [i for i, dist in latent if dist < 1.25]]
        similarities = None
        if vector_query is not None:
            # Các chỉ mục chỉ có tối đa 60 dòng. Tích vô hướng hai vector chuẩn hóa là cosine.
            similarities = self.embeddings @ vector_query[0]
            rankings.append([int(i)+1 for i in similarities.argsort()[::-1][:8] if similarities[i] >= 0.82])
        for ranking in rankings:
            # enumerate ghép mỗi mã tài liệu với vị trí đếm từ 0. Hạng đầu cộng 1/10 điểm, hạng kế
            # cộng 1/11. Tài liệu có mặt ở cả hai danh sách được cộng hai lần.
            for rank, key in enumerate(ranking):
                scores[key] = scores.get(key, 0) + 1 / (10 + rank)
        anchors = set(tokens) & {"rsi", "macd", "ema", "sma", "drawdown", "sharpe", "backtest", "mae", "rmse",
                                 "bollinger", "closingprice"}
        for i in scores:
            words = terms(self.docs[i-1]["text"])
            scores[i] += 0.2 * len(anchors.intersection(words))
            # A definition that opens with the term outranks a passing mention.
            scores[i] += 0.2 * len(anchors.intersection(words[:2]))
        ranked = sorted(scores, key=scores.get, reverse=True)
        if anchors:
            # Trong biểu thức tạo ranked, i lần lượt nhận từng phần tử của ranked. Phần if giữ lại các
            # phần tử thỏa điều kiện.
            ranked = [i for i in ranked if anchors.intersection(terms(self.docs[i-1]["text"]))]
            definitions = [i for i in ranked if anchors.intersection(terms(self.docs[i-1]["text"])[:2])]
            if definitions and len(anchors) == 1 and self.docs[definitions[0]-1]["source"].startswith("Anchor ·"):
                ranked = definitions
        if original is not None:
            # Với tài liệu hướng dẫn, tránh chọn đoạn chỉ khớp từ đệm hoặc vector yếu.
            ranked = [i for i in ranked if set(tokens).intersection(terms(self.docs[i-1]["text"]))
                      or (similarities is not None and similarities[i-1] >= 0.85)]
        return [self.docs[i-1] for i in ranked[:limit]]


# Chuẩn bị tài liệu theo loại hướng dẫn, tin hoặc báo cáo. Khóa cache có cả khoảng thời gian để tin mới có
# thể được nạp lại.
@lru_cache(maxsize=16)
def _index(kind, symbol, bucket):
    if kind == "guide":
        # Trong biểu thức tạo docs, (key, text) lần lượt nhận từng phần tử của PUBLIC_GUIDES.items(). Phần
        # if giữ lại các phần tử thỏa điều kiện.
        docs = [{"source": f"Anchor · {key}", "text": text} for key, text in PUBLIC_GUIDES.items()
                if key not in {"storage", "access"}]
    elif kind == "news":
        docs = []
        now = datetime.now(UTC)
        for row in market_news(limit=60)["rows"]:
            try:
                stamp = parsedate_to_datetime(row["published"])
                if not now - timedelta(days=7) <= stamp <= now:
                    continue
            except (ValueError, TypeError, KeyError):
                continue
            docs.append({"source": "VnExpress Kinh doanh", "text": row["title"][:350],
                         "url": row["url"], "published": stamp.isoformat()})
    else:
        docs = []
        for row in get_income_statement(symbol)["data"][:4]:
            period = row.get("date") or row.get("year") or row.get("period") or row.get("timestamp")
            if not period or row.get("symbol", symbol) != symbol:
                continue
            fields = ", ".join(f"{k}={v}" for k, v in row.items()
                               if isinstance(v, int | float) and math.isfinite(v))
            if not fields:
                continue
            docs.append({"source": f"Yahoo Finance · Kết quả kinh doanh {symbol} · {period}",
                         "text": f"{symbol} doanh thu lợi nhuận {fields[:650]}", "period": str(period)})
    return HybridIndex(docs) if docs else None


# Chọn bộ tài liệu theo câu hỏi và mã. Lát cắt hits[:limit] giới hạn số kết quả đưa về cho trợ lý.
def search_documents(query, kind, symbol=None, limit=3, *, mode="hybrid"):
    if kind == "report" and not symbol:
        return {"error": "Cần mã cổ phiếu để tra báo cáo."}
    ttl = {"guide": 0, "news": 300, "report": 3600}[kind]
    original = query if kind == "guide" else None
    if kind == "guide":
        # Loại lời dẫn trước khi tìm. Ví dụ "nghĩ" và "nghỉ" đều thành "nghi" khi bỏ dấu.
        query = re.sub(r"\b(?:ban|minh|anh|em|nghi|nhan xet|nhan dinh|danh gia|quan diem|"
                       r"cho biet|giup|hieu|noi|muon|hoi|what|think|about|you)\b", " ", fold_text(query))
    index = _index(kind, symbol if kind == "report" else None, int(time.time() / ttl) if ttl else 0)
    if kind == "news" and symbol:
        query = f"{symbol} {ALIASES.get(symbol,'')} {query}"
    if kind == "report":
        query = f"{symbol} {query}"
    if index and kind == "news" and not symbol and re.fullmatch(
        r"(?:tin tuc|ban tin|news)(?: thi truong| kinh doanh)?(?: hom nay)?", fold_text(query).strip(" ?!.")
    ):
        hits = sorted(index.docs, key=lambda d: d["published"], reverse=True)
    else:
        # Python xét index rồi chỉ tính nhánh được chọn để gán cho hits.
        hits = index.search(query, 12 if kind == "news" else 5, original=original, mode=mode) if index else []
    if kind == "news" and symbol:
        names = [symbol, ALIASES.get(symbol, symbol)]
        hits = [d for d in hits if any(re.search(rf"\b{re.escape(n)}\b", d["text"], re.I) for n in names)]
    return {"kind": kind, "documents": hits[:limit], "symbol": symbol, "retrieval": "BM25 + vector (RRF)"}


# Ghép tên nguồn, ngày và nội dung của từng kết quả thành các đoạn văn có thể hiển thị.
def render_documents(result):
    if result.get("error"):
        return result["error"]
    rows = result.get("documents", [])
    if not rows:
        return "Chưa tìm thấy tài liệu phù hợp trong nguồn đã tra."
    return "\n\n".join(f"{d['source']} {d.get('published','')}\n{d['text']} {d.get('url','')}".strip() for d in rows)
