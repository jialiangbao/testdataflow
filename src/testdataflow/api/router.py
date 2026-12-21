from __future__ import annotations

from fastapi import APIRouter

from . import auth, cases, projects, runs, tokens

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(tokens.router)
api_router.include_router(projects.router)
api_router.include_router(cases.router)
api_router.include_router(runs.router)
