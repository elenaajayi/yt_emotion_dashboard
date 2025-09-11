import os
import google.generativeai as genai
import json
import logging
from typing import Dict, Any
from dotenv import load_dotenv

load_dotenv()
# --- API Key Configuration ---
genai.configure(api_key=os.getenv("GEMINI_API_KEY")) # type: ignore

# Enhanced prompt for peace analysis research
ENHANCED_PEACE_PROMPT = """
You are a media analyst AI specialized in assessing peace and conflict dynamics in digital content. Analyze the provided transcript across 5 dimensions of peaceful discourse, providing scores from -5 (actively harmful to peaceful discourse) to +5 (actively promotes peaceful discourse) with detailed rationale.

**Dimensions:**
1. **Contextual Nuance**: Presents multiple stakeholder perspectives appropriately (+5) vs. creates misleading framings or false dichotomies (-5)
2. **Emotional Authenticity**: Transparent, genuine expression serving communication (+5) vs. engineered outrage/manipulation for engagement (-5)  
3. **Bridge-Building**: Humanizes groups, invites dialogue, builds coalitions (+5) vs. dehumanizes, creates enemy categories, escalates conflicts (-5)
4. **Information Quality**: Evidence-based with transparent sources and uncertainty acknowledgment (+5) vs. spreads misinformation or obscures evidence (-5)
5. **Constructive Engagement**: Empowers action, focuses on solutions, promotes agency (+5) vs. promotes helplessness or passive consumption (-5)

Respond ONLY with valid JSON:
{
  "contextual_nuance": {"score": <integer>, "rationale": "<explanation>"},
  "emotional_authenticity": {"score": <integer>, "rationale": "<explanation>"},
  "bridge_building": {"score": <integer>, "rationale": "<explanation>"},
  "information_quality": {"score": <integer>, "rationale": "<explanation>"},
  "constructive_engagement": {"score": <integer>, "rationale": "<explanation>"},
  "overall_peace_score": <average of 5 scores>
}
"""

def analyze_with_gemini(transcript: str) -> Dict[str, Any]:
    """Sends the transcript to the Google Gemini API."""
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("GEMINI_API_KEY not set.")
    
    model = genai.GenerativeModel('gemini-1.5-flash')
    full_prompt = f"{ENHANCED_PEACE_PROMPT}\n\n**Transcript to Analyze:**\n```\n{transcript}\n```"
    
    # Gemini requires the response_mime_type for JSON output
    response = model.generate_content(
        full_prompt,
        generation_config=genai.types.GenerationConfig(
            response_mime_type="application/json"
        )
    )
    return json.loads(response.text)

def analyze_transcript_with_llm(transcript: str, model_name: str) -> Dict[str, Any]:
    """
    Main function to route the analysis to the specified model.
    """
    logging.info(f"Sending transcript to {model_name.upper()} API for analysis...")
    try:
        if model_name == "gemini":
            result = analyze_with_gemini(transcript)
        else:
            raise ValueError(f"Unknown model_name: {model_name}. Use 'gemini'.")
        
        logging.info(f"Successfully received and parsed analysis from {model_name.upper()}.")
        return result
        
    except json.JSONDecodeError:
        logging.error(f"Failed to decode JSON from {model_name.upper()} response.")
        raise ValueError("The model returned an invalid JSON response.")
    except Exception as e:
        logging.error(f"An unexpected error occurred with the {model_name.upper()} API: {e}")
        raise
