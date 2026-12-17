from fastapi import APIRouter

from app.api.routes import (
    auth,
    documents,
    exports,
    health,
    revision,
    summaries,
    tutor,
    visuals,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(summaries.router)
api_router.include_router(visuals.router)
api_router.include_router(revision.router)
api_router.include_router(exports.router)
api_router.include_router(tutor.router)
