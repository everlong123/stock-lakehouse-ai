"""Aggregate v1 routers."""

# Gắn các router chức năng vào một router để ứng dụng dùng chung tiền tố API phiên bản 1.
from fastapi import APIRouter

from app.api.v1.endpoints import agent, backtesting, dashboard, data, forecasting, health, indicators, market, pipeline, quality, stocks
from app.api.v1.endpoints import admin as admin_endpoints
from app.api.v1.endpoints import global_forecasts

# Gom các router chức năng vào router API phiên bản v1.
api_router = APIRouter()
api_router.include_router(global_forecasts.router)
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(stocks.router)
api_router.include_router(indicators.router)
api_router.include_router(pipeline.router)
api_router.include_router(forecasting.router)
api_router.include_router(backtesting.router)
api_router.include_router(agent.router)
api_router.include_router(data.router)
api_router.include_router(market.router)
api_router.include_router(quality.router)
api_router.include_router(admin_endpoints.router)
