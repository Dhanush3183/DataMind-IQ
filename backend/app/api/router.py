"""Top-level API router registration.

Mounted endpoints:
- GET  /health
- GET  /ready
- POST /api/v1/dataset/profile
- POST /api/v1/dataset/preview
- POST /api/v1/analysis/run
- POST /api/v1/forecast/run
- POST /api/v1/forecast/simulate
- POST /api/v1/forecast/inventory
- GET  /api/v1/copilot/status
- POST /api/v1/copilot/chat
- POST /api/v1/report/preview
- POST /api/v1/report/pdf
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import analysis, copilot, dataset, forecast, health, report, simulation

api_router = APIRouter()
api_router.include_router(health.router)

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(dataset.router)
v1_router.include_router(analysis.router)
v1_router.include_router(forecast.router)
v1_router.include_router(simulation.router)
v1_router.include_router(copilot.router)
v1_router.include_router(report.router)
api_router.include_router(v1_router)
