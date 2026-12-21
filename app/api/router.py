"""Collects every module router under one APIRouter (mounted at /api/v1 in app.main)."""

from fastapi import APIRouter

from app.api import (
    analytics,
    assignments,
    attempts,
    auth,
    courses,
    documents,
    evaluation,
    health,
    jobs,
    orgs,
    quizzes,
    tutor,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(orgs.router)
api_router.include_router(courses.router)
api_router.include_router(documents.router)
api_router.include_router(quizzes.router)
api_router.include_router(attempts.router)
api_router.include_router(assignments.router)
api_router.include_router(tutor.router)
api_router.include_router(jobs.router)
api_router.include_router(analytics.router)
api_router.include_router(evaluation.router)
