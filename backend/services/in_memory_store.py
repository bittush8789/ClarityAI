import time
import datetime
import threading
from typing import Dict, List, Tuple, Optional
from backend.utils.logger import get_logger

logger = get_logger("in_memory_store")

class InMemoryStore:
    """
    Thread-safe in-memory data store replacing SQLAlchemy / SQLite.
    Stores image records, analysis pipeline results, and chat threads in active RAM.
    """
    def __init__(self):
        self.images_store: Dict[str, dict] = {}
        self.analysis_store: Dict[str, dict] = {}
        self.chat_store: Dict[str, list] = {}
        self.lock = threading.Lock()
        logger.info("In-Memory Cognitive Store initialized successfully (Database-free mode active).")

    # --- IMAGE OPERATIONS ---
    def create_image_record(self, image_id: str, filename: str, file_path: str, file_size: int, mime_type: str) -> dict:
        with self.lock:
            record = {
                "id": image_id,
                "filename": filename,
                "file_path": file_path,
                "file_size": file_size,
                "mime_type": mime_type,
                "uploaded_at": datetime.datetime.utcnow().isoformat() + "Z"
            }
            self.images_store[image_id] = record
            logger.info(f"[Store] Saved image metadata for '{filename}' (ID: {image_id})")
            return record

    def get_image_record(self, image_id: str) -> Optional[dict]:
        with self.lock:
            return self.images_store.get(image_id)

    # --- ANALYSIS OPERATIONS ---
    def create_pending_analysis(self, image_id: str) -> dict:
        with self.lock:
            now = datetime.datetime.utcnow().isoformat() + "Z"
            record = {
                "image_id": image_id,
                "status": "pending",
                "short_caption": None,
                "detailed_caption": None,
                "ocr_text": None,
                "objects_detected": None,
                "objects_with_boxes": None,
                "detailed_explanation": None,
                "error_message": None,
                "created_at": now,
                "updated_at": now
            }
            self.analysis_store[image_id] = record
            logger.info(f"[Store] Initialized pending analysis for Image ID: {image_id}")
            return record

    def get_analysis_by_image_id(self, image_id: str) -> Optional[dict]:
        with self.lock:
            return self.analysis_store.get(image_id)

    def update_analysis_status(self, image_id: str, status: str, error_message: Optional[str] = None) -> Optional[dict]:
        with self.lock:
            record = self.analysis_store.get(image_id)
            if record:
                record["status"] = status
                if error_message:
                    record["error_message"] = error_message
                record["updated_at"] = datetime.datetime.utcnow().isoformat() + "Z"
                logger.info(f"[Store] Updated analysis status for {image_id} to '{status}'")
            return record

    def save_analysis_results(self, image_id: str, results: dict) -> Optional[dict]:
        with self.lock:
            record = self.analysis_store.get(image_id)
            if record:
                record["status"] = "completed"
                record["short_caption"] = results.get("short_caption")
                record["detailed_caption"] = results.get("detailed_caption")
                record["ocr_text"] = results.get("ocr_text")
                record["objects_detected"] = results.get("objects_detected")
                record["objects_with_boxes"] = results.get("objects_with_boxes")
                record["detailed_explanation"] = results.get("detailed_explanation")
                record["error_message"] = None
                record["updated_at"] = datetime.datetime.utcnow().isoformat() + "Z"
                logger.info(f"[Store] Saved completed analysis pipeline details for {image_id}")
            return record

    # --- CHAT OPERATIONS ---
    def save_chat_message(self, image_id: str, role: str, message: str) -> dict:
        with self.lock:
            chat_list = self.chat_store.get(image_id, [])
            chat_msg = {
                "role": role,
                "message": message,
                "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
            }
            chat_list.append(chat_msg)
            self.chat_store[image_id] = chat_list
            logger.info(f"[Store] Recorded chat message role '{role}' for Image ID: {image_id}")
            return chat_msg

    def get_chat_history(self, image_id: str) -> List[Tuple[str, str]]:
        with self.lock:
            chat_list = self.chat_store.get(image_id, [])
            return [(msg["role"], msg["message"]) for msg in chat_list]

    # --- HISTORY PAGINATION ---
    def get_history_page(self, page: int = 1, limit: int = 10) -> Tuple[List[dict], int]:
        with self.lock:
            # Filter only successfully completed analysis logs
            completed_ids = [img_id for img_id, r in self.analysis_store.items() if r["status"] == "completed"]
            
            # Sort completed image items by their upload timestamp descending
            completed_images = []
            for img_id in completed_ids:
                img_meta = self.images_store.get(img_id)
                analysis_meta = self.analysis_store.get(img_id)
                if img_meta and analysis_meta:
                    import os
                    completed_images.append({
                        "image_id": img_id,
                        "filename": img_meta["filename"],
                        "image_url": f"/uploads/{os.path.basename(img_meta['file_path'])}",
                        "short_caption": analysis_meta["short_caption"] or "No description",
                        "uploaded_at": img_meta["uploaded_at"],
                        "status": "completed"
                    })
            
            # Sort by uploaded_at descending
            completed_images.sort(key=lambda x: x["uploaded_at"], reverse=True)
            
            total = len(completed_images)
            offset = (page - 1) * limit
            paginated_items = completed_images[offset : offset + limit]
            
            return paginated_items, total

# Global Singleton In-Memory Store
store = InMemoryStore()
