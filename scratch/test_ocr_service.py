import os
import sys

# Add project root to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.services.ocr_service import ocr_service

uploads_dir = "uploads"
images = [f for f in os.listdir(uploads_dir) if f.endswith(".png")]
if not images:
    print("No images found in uploads directory!")
    exit(1)

image_path = os.path.join(uploads_dir, images[0])
print(f"Testing OCR Service with image: {image_path}")

result = ocr_service.extract_text(image_path)
print("\n--- OCR EXTRACTED TEXT ---")
print(result)
print("--------------------------")
