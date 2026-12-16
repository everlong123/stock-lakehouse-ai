from datetime import date
from fastapi import APIRouter, Query
from app.services.global_screen import screen

router = APIRouter(prefix="/global-forecasts", tags=["forecasting"])


# FastAPI gọi hàm này khi nhận yêu cầu GET tại đường dẫn con ''.
@router.get("")
def global_forecasts(horizon: int = Query(5), symbol: str | None = None, market: str | None = None,
                     limit: int = Query(100, ge=1, le=2000), verification: bool = False, offset: int = Query(0, ge=0)):
    from fastapi import HTTPException
    if horizon not in (1, 5, 10, 20):
        raise HTTPException(422, "Use a supported forecast horizon")
    return screen(horizon, symbol, market, limit, verification, offset)



# FastAPI gọi hàm này khi nhận yêu cầu GET tại đường dẫn con '/context'.
@router.get("/context")
def context(symbol: str = "", session: date | None = None, limit: int = Query(2000, ge=1, le=2000)):
    from app.services.global_screen import gold_screen
    return gold_screen(symbol=symbol.strip(), session=session, limit=limit)


# FastAPI gọi hàm này khi nhận yêu cầu GET tại đường dẫn con '/status'.
@router.get("/status")
def global_status():
    from collections import Counter
    import pandas as pd
    from app.lakehouse.storage_factory import get_storage_backend

    store = get_storage_backend()
    keys = [k for k in store.list_objects("gold", "_global_inputs/") if k.endswith("/manifest.json")]
    if not keys:
        return {"symbols": 0, "eligible": 0, "median_seconds": None, "snapshot": None}
    batch = store.read_json("gold", max(keys))
    statuses = Counter(v["status"] for v in batch["inputs"].values())
    rows = screen(horizon=1, limit=len(batch["inputs"]))["rows"]
    # Trong biểu thức tạo latencies, r lần lượt nhận từng phần tử của rows. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    latencies = [r["receipt_to_publication_seconds"] for r in rows if r.get("receipt_to_publication_seconds") is not None]
    return {"symbols": len(batch["inputs"]), "eligible": statuses["eligible"], "statuses": statuses,
            "median_seconds": float(pd.Series(latencies).median()) if latencies else None,
            "snapshot": batch["snapshot_utc"]}
