from typing import List, Dict, Tuple
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger("groq_client")

# Attempt Groq import
try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False
    logger.warning("groq Python SDK is not installed. AI Reasoning features will degrade to structural summary fallbacks.")

class GroqAIClient:
    """
    Client interface for Groq LLM API.
    Handles generating comprehensive scene analysis explanations and running chat completions.
    """
    def __init__(self):
        self.enabled = HAS_GROQ and bool(settings.GROQ_API_KEY)
        self.client = None
        
        if self.enabled:
            try:
                self.client = Groq(api_key=settings.GROQ_API_KEY)
                logger.info(f"Groq API Client initialized using model: {settings.GROQ_MODEL}")
            except Exception as e:
                logger.error(f"Failed to initialize Groq API Client: {e}")
                self.enabled = False
        else:
            logger.warning("GROQ_API_KEY is not configured. Detailed explanations and interactive chat will utilize local fallbacks.")

    def generate_explanation(self, short_caption: str, detailed_caption: str, objects: List[str], ocr_text: str) -> str:
        """
        Sends the metadata to Groq to generate a highly detailed scene explanation.
        Falls back gracefully if the API is disabled or throws an exception.
        """
        if not self.enabled:
            return self._local_explanation_fallback(short_caption, detailed_caption, objects, ocr_text)

        system_prompt = (
            "You are an advanced Computer Vision and Scene Understanding AI. Your task is to explain a scene based on three sources of metadata extracted from an image:\n"
            "1. AI-generated captions\n"
            "2. List of detected objects\n"
            "3. Extracted printed text (OCR)\n\n"
            "Combine these inputs into a natural, highly structured, cohesive description explaining what is happening, the context, environment, and activities in the scene. Speak as if you are describing the image directly. Do not mention that you received 'metadata' or 'inputs'; speak as a unified visual interpreter."
        )

        user_content = (
            f"Image Summary (Caption): {detailed_caption or short_caption}\n"
            f"Objects Present: {', '.join(objects) if objects else 'None detected'}\n"
            f"Extracted Text: {ocr_text if ocr_text and not ocr_text.startswith('[') else 'None visible'}"
        )

        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                model=settings.GROQ_MODEL,
                temperature=0.3,
                max_tokens=500
            )
            response_text = chat_completion.choices[0].message.content.strip()
            logger.info("Successfully generated scene explanation via Groq LLM.")
            return response_text
        except Exception as e:
            logger.error(f"Groq API error during explanation generation: {e}")
            return self._local_explanation_fallback(short_caption, detailed_caption, objects, ocr_text) + f"\n\n*(Note: Groq LLM API call failed: {e})*"

    def chat_with_image(self, short_caption: str, detailed_caption: str, objects: List[str], ocr_text: str,
                        history: List[Tuple[str, str]], user_message: str) -> str:
        """
        Answers a user's question about an image based on the extracted metadata and existing chat history.
        """
        if not self.enabled:
            return self._local_chat_fallback(short_caption, detailed_caption, objects, ocr_text, user_message)

        # Base Prompt explaining the context of the image the AI has "seen"
        system_prompt = (
            "You are an interactive Computer Vision AI chat assistant. You are conversing with a user about an image they have uploaded. "
            "Although you cannot see the pixels directly, you have access to highly accurate structural descriptions extracted from the image:\n\n"
            f"1. Overall Scene: {detailed_caption or short_caption}\n"
            f"2. Detected Items: {', '.join(objects) if objects else 'None'}\n"
            f"3. Text Printed inside the Image: {ocr_text if ocr_text and not ocr_text.startswith('[') else 'None visible'}\n\n"
            "Analyze these details to answer the user's questions. Always speak confidently about the image's contents. If the user asks about something not mentioned in the descriptions, explain that you cannot see it based on the available visual details."
        )

        messages = [{"role": "system", "content": system_prompt}]

        # Append historical messages
        for role, msg in history:
            messages.append({"role": role, "content": msg})

        # Append new user question
        messages.append({"role": "user", "content": user_message})

        try:
            chat_completion = self.client.chat.completions.create(
                messages=messages,
                model=settings.GROQ_MODEL,
                temperature=0.4,
                max_tokens=400
            )
            response_text = chat_completion.choices[0].message.content.strip()
            logger.info("Successfully received chat response from Groq LLM.")
            return response_text
        except Exception as e:
            logger.error(f"Groq API error during interactive chat: {e}")
            return f"I apologize, but I encountered a server-side error while trying to answer your question: {e}. Please ensure the GROQ_API_KEY is active and valid."

    def _local_explanation_fallback(self, short_caption: str, detailed_caption: str, objects: List[str], ocr_text: str) -> str:
        """
        Provides a beautifully structured local fallback description if the Groq API is not enabled.
        """
        explanation = (
            f"### Visual Summary\n"
            f"The AI model suggests that the image contains: **{detailed_caption or short_caption}**\n\n"
            f"### Object Detection\n"
            f"The following objects were identified with high confidence:\n"
        )
        if objects:
            for obj in objects:
                explanation += f"- **{obj.capitalize()}**\n"
        else:
            explanation += "- *No significant objects detected.*\n"

        explanation += f"\n### Text Recognition (OCR)\n"
        if ocr_text and not ocr_text.startswith("["):
            explanation += f"```text\n{ocr_text}\n```"
        else:
            explanation += "*No legible text could be extracted from the scene.*"

        explanation += (
            "\n\n---\n"
            "💡 **Developer Notice**: A detailed, human-like generative scene breakdown was bypassed because `GROQ_API_KEY` is not configured in `.env`. Please add your key to experience premium features."
        )
        return explanation

    def _local_chat_fallback(self, short_caption: str, detailed_caption: str, objects: List[str], ocr_text: str, user_message: str) -> str:
        """
        Provides a basic rule-based local answer to standard chat questions if Groq API is not available.
        """
        msg = user_message.lower()
        
        # Check for obvious keywords
        if "text" in msg or "written" in msg or "read" in msg:
            if ocr_text and not ocr_text.startswith("["):
                return f"Based on the image OCR scan, the following text is visible:\n\n```\n{ocr_text}\n```"
            return "Based on my analysis, there is no visible printed text in the uploaded image."
            
        if "object" in msg or "items" in msg or "see" in msg or "present" in msg:
            if objects:
                return f"I can see the following objects present in the image: {', '.join(objects)}."
            return "I did not detect any prominent predefined objects in this image."
            
        if "happen" in msg or "describe" in msg or "caption" in msg or "what is this" in msg:
            return f"This image is described as: '{detailed_caption or short_caption}'."

        return (
            f"💬 **In-Memory Chat Fallback**:\n"
            f"I cannot fully process your custom question: *\"{user_message}\"* because `GROQ_API_KEY` is not set in `.env`.\n\n"
            f"To enable complete interactive conversational reasoning over images, please add a valid Groq API Key!"
        )

# Singleton Instance
groq_client = GroqAIClient()
