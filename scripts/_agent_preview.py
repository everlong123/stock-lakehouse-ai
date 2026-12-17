"""Isolated preview launcher; doesn't replace the user's running processes."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if sys.argv[1] == "backend":
    os.chdir(ROOT / "backend")
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ["AUTO_REFRESH_ENABLED"] = "false"
    os.environ["CORS_ORIGINS"] = "http://localhost:5174,http://127.0.0.1:5174"
    os.environ["AUTO_REFRESH_ON_START"] = "0"
    os.environ["FORECAST_SCORER_ENABLED"] = "false"
    import uvicorn
    from app.agent import orchestration
    original_plan = orchestration.plan_with_gemini

    def diagnostic_plan(*args, **kwargs):
        result = original_plan(*args, **kwargs)
        print("PREVIEW_PLANNER", repr(result), flush=True)
        return result

    orchestration.plan_with_gemini = diagnostic_plan
    uvicorn.run("app.main:app", host="127.0.0.1", port=8001)
else:
    os.environ["VITE_API_BASE_URL"] = "http://127.0.0.1:8001/api/v1"
    os.chdir(ROOT / "frontend")
    raise SystemExit(subprocess.call(["npm.cmd", "run", "dev", "--", "--host", "127.0.0.1",
                                     "--port", "5174", "--strictPort"]))
