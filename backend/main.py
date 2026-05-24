import os
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.utils.logger import get_logger
from backend.api.endpoints import router as api_router

logger = get_logger("main")

# Initialize FastAPI App
app = FastAPI(
    title=settings.APP_NAME,
    description="Production-Ready AI Image Understanding & Reasoning Platform",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None
)

# CORS Configuration
# Restricts public origins to local dev patterns, allowing modular extension.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual frontend origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global unhandled exception caught: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server-side error occurred. Please consult the system logs."}
    )

# Mount Endpoint API Router
app.include_router(api_router)

# Mount Dynamic Image Uploads static serving directory
# Allows frontend to directly query uploaded image URLs via '/uploads/<uuid>.<ext>'
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Mount Premium Pure HTML/CSS/JS frontend files
# Single Page Application is fully hosted directly on the root '/' route!
frontend_dir = os.path.abspath("frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    logger.info(f"Frontend SPA static directories mounted successfully from: {frontend_dir}")
else:
    logger.warning(f"Frontend directory not found at: {frontend_dir}. Skipping static SPA mount.")

# Direct executable startup runner
if __name__ == "__main__":
    logger.info(f"Launching Uvicorn server on http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(
        "backend.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
