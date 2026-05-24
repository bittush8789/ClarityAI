import os
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, UploadFile, BackgroundTasks, HTTPException, status
from pydantic import BaseModel, Field

from backend.config import settings
from backend.utils.logger import get_logger
from backend.utils.helpers import validate_image, calculate_file_hash, sanitize_filename
from backend.api.auth import rate_limit_dependency, get_current_user_optional
from backend.services.cache_service import cache_client
from backend.services.ai_service import ai_service
from backend.ai.groq_client import groq_client
from backend.services.in_memory_store import store

logger = get_logger("api_endpoints")

router = APIRouter(prefix="/api")

# --- REQUEST/RESPONSE SCHEMAS ---
class ChatRequest(BaseModel):
    image_id: str = Field(..., description="UUID of the analyzed image")
    message: str = Field(..., min_length=1, max_length=1000, description="Conversational query from user")

class ChatResponse(BaseModel):
    image_id: str
    response: str
    timestamp: str

class AnalysisResponse(BaseModel):
    image_id: str
    status: str
    image_url: Optional[str] = None
    short_caption: Optional[str] = None
    detailed_caption: Optional[str] = None
    ocr_text: Optional[str] = None
    objects_detected: Optional[list[str]] = None
    objects_with_boxes: Optional[list[dict]] = None
    detailed_explanation: Optional[str] = None
    error_message: Optional[str] = None

class UploadResponse(BaseModel):
    image_id: str
    status: str
    filename: str


# --- ASYNC BACKGROUND PIPELINE TASK ---
def process_image_analysis_task(image_id: str, file_path: str):
    """
    Asynchronous runner executed by FastAPI BackgroundTasks.
    Runs the complete computer vision + language reasoning pipeline
    and persists the outputs directly in-memory and Redis cache.
    """
    logger.info(f"Background task triggered for Image ID: {image_id}")
    
    try:
        # 1. Update analysis status in Store to "processing"
        store.update_analysis_status(image_id, "processing")
        
        # 2. Run the unified AI service analysis pipeline
        analysis_data = ai_service.analyze_image(file_path)
        
        # 3. Save completed results in-memory
        completed_analysis = store.save_analysis_results(image_id, analysis_data)
        
        # 4. Cache results in Redis / Memory for ultra-fast future retrieval
        if completed_analysis:
            cache_client.set(f"analysis:{image_id}", completed_analysis, ttl_seconds=86400) # 24 Hours TTL
            
        logger.info(f"Background task completed successfully for Image ID: {image_id}")
        
    except Exception as e:
        logger.error(f"Error occurred in background analysis task for Image ID {image_id}: {e}")
        store.update_analysis_status(image_id, "failed", error_message=str(e))


# --- REST ENDPOINTS ---

@router.post("/upload-image", response_model=UploadResponse, dependencies=[Depends(rate_limit_dependency)])
async def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Uploads a JPG/PNG/WEBP image, validates constraints, initializes RAM store records,
    and dispatches an async background worker to analyze.
    """
    # Read initial bytes to validate size and compute hash
    file_bytes = await file.read()
    file_size = len(file_bytes)
    
    # Validation check
    is_valid, err_msg = validate_image(file.filename, file_size, file.content_type)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)
        
    # Re-seek file pointer after reading so it can be saved to disk
    await file.seek(0)
    
    # Sanitize inputs
    safe_filename = sanitize_filename(file.filename)
    image_id = str(uuid.uuid4())
    
    # Define file storage location
    file_ext = os.path.splitext(safe_filename)[1]
    saved_filename = f"{image_id}{file_ext}"
    file_path = os.path.join(settings.UPLOAD_DIR, saved_filename)
    
    try:
        # Save image file to disk
        with open(file_path, "wb") as buffer:
            buffer.write(file_bytes)
        logger.info(f"Successfully saved uploaded file to disk: {file_path}")
        
        # Create Image & Pending Analysis in-memory logs
        store.create_image_record(
            image_id=image_id,
            filename=safe_filename,
            file_path=file_path,
            file_size=file_size,
            mime_type=file.content_type or "image/jpeg"
        )
        store.create_pending_analysis(image_id=image_id)
        
        # Dispatch background processor
        background_tasks.add_task(process_image_analysis_task, image_id, file_path)
        
        return UploadResponse(
            image_id=image_id,
            status="pending",
            filename=safe_filename
        )
        
    except Exception as e:
        logger.error(f"Failed to handle image upload: {e}")
        # Clean up file if written
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while uploading and saving the image: {e}"
        )


@router.get("/analysis/{image_id}", response_model=AnalysisResponse)
async def get_analysis_status(image_id: str):
    """
    Retrieves the analysis status and results. Attempts Redis cache hit,
    degrading to InMemoryStore on cache miss.
    """
    # 1. Attempt Cache Hit
    cached_data = cache_client.get(f"analysis:{image_id}")
    if cached_data:
        logger.info(f"Cache HIT for image_id: {image_id}")
        return AnalysisResponse(**cached_data)
        
    # 2. Query Store on Cache Miss
    logger.info(f"Cache MISS for image_id: {image_id}. Fetching from RAM Store.")
    analysis = store.get_analysis_by_image_id(image_id)
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis session not found for Image ID: {image_id}"
        )
        
    # Fetch exact image record to extract the safe filename dynamically
    image_rec = store.get_image_record(image_id)
    image_url = None
    if image_rec:
        image_url = f"/uploads/{os.path.basename(image_rec['file_path'])}"
        
    # Inject image_url in cache details
    analysis["image_url"] = image_url
        
    # If the analysis is complete, populate the cache for future hits
    if analysis["status"] == "completed":
        cache_client.set(f"analysis:{image_id}", analysis, ttl_seconds=86400)
        
    return AnalysisResponse(
        image_id=analysis["image_id"],
        status=analysis["status"],
        image_url=image_url,
        short_caption=analysis["short_caption"],
        detailed_caption=analysis["detailed_caption"],
        ocr_text=analysis["ocr_text"],
        objects_detected=analysis["objects_detected"],
        objects_with_boxes=analysis.get("objects_with_boxes"),
        detailed_explanation=analysis["detailed_explanation"],
        error_message=analysis["error_message"]
    )


@router.post("/chat-with-image", response_model=ChatResponse, dependencies=[Depends(rate_limit_dependency)])
async def chat_with_image(request_body: ChatRequest):
    """
    Interactively conversations over an analyzed image by passing historical chat state
    and visual features into the LLM logic layer.
    """
    image_id = request_body.image_id
    user_msg = request_body.message
    
    # 1. Fetch analysis outputs
    analysis = await get_analysis_status(image_id)
    if analysis.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Analysis for this image is currently in state '{analysis.status}'. Chat is only available for fully completed analyses."
        )
        
    # 2. Save User Message in Store
    store.save_chat_message(image_id, "user", user_msg)
    
    # 3. Retrieve conversational history
    history = store.get_chat_history(image_id)
    # The last item is the user message we just saved, so pass the history EXCEPT the very last message
    model_history = history[:-1]
    
    # 4. Generate response via Groq
    response_text = groq_client.chat_with_image(
        short_caption=analysis.short_caption or "An image.",
        detailed_caption=analysis.detailed_caption or "An image.",
        objects=analysis.objects_detected or [],
        ocr_text=analysis.ocr_text or "",
        history=model_history,
        user_message=user_msg
    )
    
    # 5. Save AI response in Store
    store.save_chat_message(image_id, "assistant", response_text)
    
    import datetime
    return ChatResponse(
        image_id=image_id,
        response=response_text,
        timestamp=datetime.datetime.utcnow().isoformat() + "Z"
    )


@router.get("/history")
async def get_analysis_history(page: int = 1, limit: int = 10):
    """
    Retrieves all past uploaded images that were successfully analyzed.
    Supports pagination.
    """
    if page < 1 or limit < 1:
        raise HTTPException(status_code=400, detail="Page and Limit parameters must be positive integers.")
        
    items, total = store.get_history_page(page, limit)
    pages = (total + limit - 1) // limit
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "pages": pages
    }
