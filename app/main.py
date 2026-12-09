from fastapi import FastAPI
from app.core.config import settings
from app.routes.ai import router as ai_router
from app.routes.usage import usage_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="An AI-powered content assistant API built with FastAPI and OpenAI.",
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


app.include_router(ai_router)
app.include_router(usage_router)
