"""When Airflow/cron owns the batch, FastAPI must not also refresh."""

from __future__ import annotations


# Bài kiểm thử yêu cầu svc._thread trỏ đến đúng đối tượng None.
def test_airflow_orchestrator_disables_refresh_thread(monkeypatch):
    monkeypatch.setenv("ORCHESTRATOR", "airflow")
    monkeypatch.setenv("AUTO_REFRESH_ENABLED", "true")
    from app.services import auto_refresh as mod

    monkeypatch.setattr(mod.settings, "auto_refresh_enabled", True)
    monkeypatch.setattr(mod.settings, "orchestrator", "airflow")
    svc = mod.AutoRefreshService()
    assert svc._enabled is False
    svc.start()
    assert svc._thread is None


# Bài kiểm thử yêu cầu svc._enabled trỏ đến đúng đối tượng True.
def test_inprocess_keeps_refresh_when_enabled(monkeypatch):
    monkeypatch.setenv("ORCHESTRATOR", "inprocess")
    monkeypatch.setenv("AUTO_REFRESH_ENABLED", "true")
    from app.services import auto_refresh as mod

    monkeypatch.setattr(mod.settings, "auto_refresh_enabled", True)
    monkeypatch.setattr(mod.settings, "orchestrator", "inprocess")
    svc = mod.AutoRefreshService()
    assert svc._enabled is True
