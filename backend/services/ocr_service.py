import os
from PIL import Image
from backend.utils.logger import get_logger

logger = get_logger("ocr_service")

# Try to import pytesseract at module level, handling missing package gracefully
try:
    import pytesseract
    HAS_PYTESSERACT = True
except ImportError:
    HAS_PYTESSERACT = False
    logger.warning("pytesseract package is not installed. OCR extraction will utilize text fallback.")

class OCRService:
    """
    Service for extracting printed text from images using Tesseract OCR.
    Handles missing libraries and unconfigured binaries without crashing.
    """
    def __init__(self):
        self.enabled = HAS_PYTESSERACT
        if self.enabled:
            logger.info("pytesseract engine module is loaded successfully.")
            
    def extract_text(self, image_path: str) -> str:
        """
        Attempts to extract text from the image file.
        Uses Tesseract OCR if available, otherwise falls back to Groq Vision OCR.
        """
        if not os.path.exists(image_path):
            logger.error(f"Image path does not exist: {image_path}")
            return "[Error: Image file not found for OCR]"

        # Try local Tesseract OCR first if enabled
        if self.enabled:
            try:
                # Load the image using PIL
                with Image.open(image_path) as img:
                    # Perform OCR using pytesseract
                    extracted_text = pytesseract.image_to_string(img)
                    cleaned_text = extracted_text.strip()
                    
                    if not cleaned_text:
                        return "[No printed text detected in the image.]"
                        
                    logger.info(f"Successfully extracted {len(cleaned_text)} characters of text from image via pytesseract.")
                    return cleaned_text
            except Exception as e:
                logger.warning(f"Tesseract OCR execution failed: {e}. Falling back to Groq Vision OCR...")
        else:
            logger.info("pytesseract is disabled or not fully configured. Checking if Groq Vision is available...")

        # Fallback to Groq Vision OCR
        try:
            from backend.ai.groq_client import groq_client
            if groq_client.enabled:
                logger.info("Using Groq Vision model (meta-llama/llama-4-scout-17b-16e-instruct) for OCR text extraction...")
                import base64
                
                # Determine image format/extension
                ext = os.path.splitext(image_path)[1].lower().strip(".")
                mime_type = f"image/{ext}" if ext in ["png", "jpeg", "jpg", "webp"] else "image/png"
                
                with open(image_path, "rb") as img_file:
                    base64_image = base64.b64encode(img_file.read()).decode("utf-8")
                
                # Call Groq vision
                completion = groq_client.client.chat.completions.create(
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Extract all readable text from this image exactly as it appears. Do not summarize, just output the raw text. If there is no text, return an empty string."},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{mime_type};base64,{base64_image}"
                                    }
                                }
                            ]
                        }
                    ],
                    model="meta-llama/llama-4-scout-17b-16e-instruct",
                    temperature=0.1,
                    max_tokens=1024
                )
                extracted_text = completion.choices[0].message.content.strip()
                if extracted_text:
                    logger.info("Successfully extracted text from image using Groq Vision OCR fallback.")
                    return extracted_text
                else:
                    return "[No printed text detected in the image via Groq Vision OCR.]"
        except Exception as groq_err:
            logger.error(f"Groq Vision OCR fallback also failed: {groq_err}")
            return f"[Failed to perform OCR text extraction. Local Tesseract and Groq Vision both failed. Details: {groq_err}]"

        return "[Tesseract OCR is not installed or configured, and Groq Vision fallback is not available. Please install Tesseract OCR or set GROQ_API_KEY in your .env file.]"

# Create a singleton service instance
ocr_service = OCRService()
