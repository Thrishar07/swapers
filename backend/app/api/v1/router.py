from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    listings,
    matches,
    notifications,
    profiles,
    saved,
    trades,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(profiles.router)
api_router.include_router(listings.router)
api_router.include_router(saved.router)
api_router.include_router(matches.router)
api_router.include_router(trades.router)
api_router.include_router(notifications.router)
