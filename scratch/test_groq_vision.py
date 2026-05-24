import os
import base64
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    print("Error: GROQ_API_KEY not found in environment!")
    exit(1)

client = Groq(api_key=api_key)

uploads_dir = "uploads"
images = [f for f in os.listdir(uploads_dir) if f.endswith(".png")]
if not images:
    print("No images found in uploads directory!")
    exit(1)

image_path = os.path.join(uploads_dir, images[0])
print(f"Testing with image: {image_path}")

# Base64 encode
with open(image_path, "rb") as f:
    img_data = base64.b64encode(f.read()).decode("utf-8")

model_name = "meta-llama/llama-4-scout-17b-16e-instruct"

try:
    completion = client.chat.completions.create(
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract all readable text from this image exactly as it appears. Do not summarize, just output the raw text. If there is no text, return an empty string."},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{img_data}"
                        }
                    }
                ]
            }
        ],
        model=model_name,
        temperature=0.1,
        max_tokens=1024
    )
    res = completion.choices[0].message.content
    with open("scratch/ocr_result.txt", "w", encoding="utf-8") as out:
        out.write(res)
    print("Success! Result written to scratch/ocr_result.txt")
except Exception as e:
    print(f"Error executing Groq Vision API with {model_name}: {e}")
