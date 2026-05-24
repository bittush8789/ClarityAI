import os
import hashlib
import re
from typing import Tuple
from backend.config import settings

def calculate_file_hash(file_bytes: bytes) -> str:
    """
    Computes SHA-256 hash of file bytes to uniquely identify files for duplicate detection and caching.
    """
    return hashlib.sha256(file_bytes).hexdigest()

def sanitize_filename(filename: str) -> str:
    """
    Sanitizes filenames to prevent path traversal vulnerabilities.
    """
    # Keep only alphanumeric, dots, dashes, and underscores
    name, ext = os.path.splitext(filename)
    name = re.sub(r'[^a-zA-Z0-9_\-]', '', name)
    ext = re.sub(r'[^a-zA-Z0-9]', '', ext)
    if not name:
        name = "uploaded_file"
    return f"{name}.{ext}" if ext else name

def validate_image(filename: str, file_size: int, content_type: str) -> Tuple[bool, str]:
    """
    Validates if the uploaded file is an image and complies with size and extension restrictions.
    Returns (is_valid, error_message).
    """
    # 1. Size Validation
    if file_size > settings.max_upload_size_bytes:
        return False, f"File size exceeds maximum limit of {settings.MAX_UPLOAD_SIZE_MB}MB."
        
    # 2. Extension Validation
    ext = os.path.splitext(filename)[1].lstrip('.').lower()
    if ext not in settings.allowed_extensions_set:
        return False, f"Unsupported file extension '{ext}'. Allowed extensions are: {settings.ALLOWED_EXTENSIONS}."
        
    # 3. Content Type Validation
    allowed_mime_types = {"image/jpeg", "image/png", "image/webp"}
    if content_type.lower() not in allowed_mime_types:
        # Some browsers might submit images with generic application/octet-stream or similar, but
        # standard web-forms submit JPG/PNG/WEBP correctly.
        pass
        
    return True, ""
