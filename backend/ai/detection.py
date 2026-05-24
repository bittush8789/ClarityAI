import torch
from PIL import Image
from backend.utils.logger import get_logger

logger = get_logger("ai_detection")

# Check for timm dependency, required by DETR conv encoder inside transformers
try:
    import timm
    HAS_TIMM = True
except ImportError:
    HAS_TIMM = False
    logger.warning("timm package is not installed. DETR object detection will fall back to empty objects list gracefully. Install with 'pip install timm' to activate.")

class DETRDetector:
    """
    Lazy-loaded DETR Object Detection service using transformers.
    Loads the PyTorch models only upon the first request.
    """
    def __init__(self):
        self.processor = None
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"DETR Object Detector initialized to use device: {self.device}")

    def _load_model(self):
        """
        Loads the DETR model and processor into memory.
        """
        if self.model is not None and self.processor is not None:
            return
            
        logger.info("First call received. Loading 'facebook/detr-resnet-50' into memory...")
        try:
            from transformers import DetrImageProcessor, DetrForObjectDetection
            
            # Load processor and model
            self.processor = DetrImageProcessor.from_pretrained("facebook/detr-resnet-50")
            self.model = DetrForObjectDetection.from_pretrained("facebook/detr-resnet-50")
            self.model.to(self.device)
            
            logger.info("DETR Object Detection model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load DETR model: {e}")
            raise e

    def detect_objects(self, image_path: str, confidence_threshold: float = 0.70) -> dict:
        """
        Detects objects in the image.
        Returns a dictionary with unique labels and bounding boxes.
        """
        if not HAS_TIMM:
            logger.warning("Bypassing DETR object detection: timm library not installed.")
            return {
                "unique_labels": [],
                "objects_with_boxes": []
            }
            
        try:
            self._load_model()
            
            # Load and convert image to RGB
            img = Image.open(image_path).convert("RGB")
            
            # Prepare inputs
            inputs = self.processor(images=img, return_tensors="pt").to(self.device)
            
            # Forward pass
            with torch.no_grad():
                outputs = self.model(**inputs)
            
            # Post-process results
            target_sizes = torch.tensor([img.size[::-1]]).to(self.device)
            results = self.processor.post_process_object_detection(
                outputs,
                target_sizes=target_sizes,
                threshold=confidence_threshold
            )[0]
            
            detected_labels = []
            objects_with_boxes = []
            width, height = img.size
            
            for score, label_id, box in zip(results["scores"], results["labels"], results["boxes"]):
                label = self.model.config.id2label[label_id.item()]
                detected_labels.append(label)
                
                # Get box coordinates [xmin, ymin, xmax, ymax] in absolute pixels
                box_coords = [b.item() for b in box]
                
                # Normalize box coordinates relative to original image dimensions [0.0 - 1.0]
                xmin = max(0.0, min(1.0, box_coords[0] / width))
                ymin = max(0.0, min(1.0, box_coords[1] / height))
                xmax = max(0.0, min(1.0, box_coords[2] / width))
                ymax = max(0.0, min(1.0, box_coords[3] / height))
                
                objects_with_boxes.append({
                    "label": label,
                    "score": round(score.item(), 3),
                    "box": [round(xmin, 4), round(ymin, 4), round(xmax, 4), round(ymax, 4)]
                })
                
            # Filter and deduplicate labels
            unique_labels = sorted(list(set(detected_labels)))
            logger.info(f"Successfully detected objects: {unique_labels}")
            return {
                "unique_labels": unique_labels,
                "objects_with_boxes": objects_with_boxes
            }
            
        except Exception as e:
            logger.error(f"Error during DETR object detection: {e}")
            return {
                "unique_labels": [],
                "objects_with_boxes": []
            }

# Singleton Instance
detr_detector = DETRDetector()
