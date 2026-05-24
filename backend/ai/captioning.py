import torch
from PIL import Image
from backend.utils.logger import get_logger

logger = get_logger("ai_captioning")

class BLIPCaptioner:
    """
    Lazy-loaded BLIP Image Captioning service using transformers.
    Loads the PyTorch models only upon the first analysis request to speed up server boot times.
    """
    def __init__(self):
        self.processor = None
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"BLIP Captioner initialized to use device: {self.device}")

    def _load_model(self):
        """
        Loads the Salesforce BLIP base model and processor into memory.
        """
        if self.model is not None and self.processor is not None:
            return
            
        logger.info("First call received. Loading 'Salesforce/blip-image-captioning-base' into memory...")
        try:
            from transformers import BlipProcessor, BlipForConditionalGeneration
            
            # Load processor and model
            self.processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
            self.model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
            self.model.to(self.device)
            
            logger.info("BLIP Image Captioning model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load BLIP Captioning model: {e}")
            raise e

    def generate_captions(self, image_path: str) -> tuple[str, str]:
        """
        Generates both a short caption and a detailed caption for the given image.
        Returns: (short_caption, detailed_caption)
        """
        try:
            self._load_model()
            
            # Load and convert image to RGB
            img = Image.open(image_path).convert("RGB")
            
            # 1. Generate Short Caption (Greedy search, fast)
            inputs = self.processor(images=img, return_tensors="pt").to(self.device)
            with torch.no_grad():
                out = self.model.generate(**inputs, max_new_tokens=30)
            short_caption = self.processor.decode(out[0], skip_special_tokens=True)
            logger.info(f"Generated short caption: '{short_caption}'")
            
            # 2. Generate Detailed Caption (Using beam search and nucleus sampling for descriptive depth)
            with torch.no_grad():
                out_detailed = self.model.generate(
                    **inputs,
                    max_new_tokens=80,
                    num_beams=4,
                    no_repeat_ngram_size=2,
                    early_stopping=True
                )
            detailed_caption = self.processor.decode(out_detailed[0], skip_special_tokens=True)
            logger.info(f"Generated detailed caption: '{detailed_caption}'")
            
            return short_caption, detailed_caption
        except Exception as e:
            logger.error(f"Error during BLIP caption generation: {e}")
            return (
                "An image showing an analyzed scene.",
                f"An image file which could not be fully captioned by the local BLIP model due to: {e}"
            )

# Singleton Instance
blip_captioner = BLIPCaptioner()
