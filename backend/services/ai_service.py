import os
import time
from backend.ai.captioning import blip_captioner
from backend.ai.detection import detr_detector
from backend.services.ocr_service import ocr_service
from backend.ai.groq_client import groq_client
from backend.utils.logger import get_logger

logger = get_logger("ai_service")

class AIService:
    """
    Coordinates the entire Image Understanding pipeline:
    - Step 1: Captioning (BLIP)
    - Step 2: Object Detection (DETR)
    - Step 3: OCR Text Extraction (Tesseract)
    - Step 4: Scene Explanation (Groq LLM)
    """
    def __init__(self):
        logger.info("Unified AI Service Layer initialized.")

    def analyze_image(self, image_path: str) -> dict:
        """
        Runs the complete visual and textual intelligence pipeline on the specified image file.
        Returns a dictionary with all extracted features and descriptive explanations.
        """
        if not os.path.exists(image_path):
            error_msg = f"Target image path does not exist for analysis: {image_path}"
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)

        logger.info(f"Starting full AI image analysis pipeline for file: {os.path.basename(image_path)}")
        start_time = time.time()

        # Step 1: BLIP Captioning
        logger.info("Executing pipeline Step 1/4: Image Captioning...")
        caption_start = time.time()
        short_caption, detailed_caption = blip_captioner.generate_captions(image_path)
        logger.info(f"Step 1 completed in {time.time() - caption_start:.2f} seconds.")

        # Step 2: DETR Object Detection
        logger.info("Executing pipeline Step 2/4: Object Detection...")
        det_start = time.time()
        detection_result = detr_detector.detect_objects(image_path)
        objects_detected = detection_result.get("unique_labels", [])
        objects_with_boxes = detection_result.get("objects_with_boxes", [])
        logger.info(f"Step 2 completed in {time.time() - det_start:.2f} seconds. Detected: {objects_detected}")

        # Step 3: Tesseract OCR text extraction
        logger.info("Executing pipeline Step 3/4: OCR Text Extraction...")
        ocr_start = time.time()
        ocr_text = ocr_service.extract_text(image_path)
        logger.info(f"Step 3 completed in {time.time() - ocr_start:.2f} seconds.")

        # Step 4: Detailed AI reasoning and scene synthesis via Groq
        logger.info("Executing pipeline Step 4/4: Generative Scene Breakdown...")
        groq_start = time.time()
        detailed_explanation = groq_client.generate_explanation(
            short_caption=short_caption,
            detailed_caption=detailed_caption,
            objects=objects_detected,
            ocr_text=ocr_text
        )
        logger.info(f"Step 4 completed in {time.time() - groq_start:.2f} seconds.")

        total_duration = time.time() - start_time
        logger.info(f"Full Image Analysis pipeline completed successfully in {total_duration:.2f} seconds.")

        return {
            "short_caption": short_caption,
            "detailed_caption": detailed_caption,
            "ocr_text": ocr_text,
            "objects_detected": objects_detected,
            "objects_with_boxes": objects_with_boxes,
            "detailed_explanation": detailed_explanation,
            "analysis_duration_seconds": round(total_duration, 2)
        }

# Singleton Instance
ai_service = AIService()
