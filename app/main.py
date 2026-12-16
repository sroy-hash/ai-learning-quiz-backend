from fastapi import FastAPI

from app.core.config import settings

from app.api.documents import router as documents_router


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
)

app.include_router(documents_router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": "AI Learning & Quiz Platform API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }