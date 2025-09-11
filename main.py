import logging
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import pipeline
from typing import Dict
from llm_analyzer import analyze_transcript_with_llm

# --- Basic Setup ---
logging.basicConfig(level=logging.INFO)
app = FastAPI()

# --- CORS Configuration ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Pydantic Models ---
class TranscriptRequest(BaseModel):
    transcript: str

class FeedbackPayload(BaseModel):
    model_type: str
    transcript: str
    model_output: Dict
    user_rating: int
    user_emotion: str
    user_comment: str

# --- ML Model Loading ---
classifier = None

@app.on_event("startup")
async def startup_event():
    """Load the model on server startup."""
    global classifier
    try:
        logging.info("Loading RoBERTa model...")
        classifier = pipeline(
            task="text-classification",
            model="SamLowe/roberta-base-go_emotions",
            top_k=None
        )
        logging.info("RoBERTa model loaded successfully.")
    except Exception as e:
        logging.error(f"Failed to load model during startup: {e}", exc_info=True)
        classifier = None

# --- API Endpoints ---
@app.post("/run_models")
async def run_models(request: TranscriptRequest):
    if not request.transcript:
        raise HTTPException(status_code=400, detail="Transcript cannot be empty.")

    try:
        cleaned_transcript = request.transcript.strip().replace("\n", " ")
        print(f"TRANSCRIPT RECEIVED: {cleaned_transcript}")
        
        # Try enhanced LLM analysis first, fallback to RoBERTa if needed
        try:
            logging.info("Using enhanced LLM analysis...")
            analysis_result = analyze_transcript_with_llm(cleaned_transcript, "gemini")
            return analysis_result
        except Exception as llm_error:
            logging.warning(f"LLM analysis failed: {llm_error}. Falling back to RoBERTa...")
            
            # Fallback to RoBERTa
            if not classifier:
                raise HTTPException(status_code=503, detail="Both LLM and RoBERTa models unavailable.")
            
            model_outputs = classifier(cleaned_transcript)
            all_emotions = {item['label']: round(item['score'] * 100, 2) for item in model_outputs[0]}
            
            respect_emotions = ["admiration", "approval", "gratitude", "love", "optimism", "caring", "pride", "joy", "excitement", "relief"]
            contempt_emotions = ["anger", "annoyance", "disappointment", "disapproval", "disgust", "fear", "grief", "nervousness", "remorse", "sadness"]

            respect_total = sum(all_emotions.get(e, 0) for e in respect_emotions)
            contempt_total = sum(all_emotions.get(e, 0) for e in contempt_emotions)
            
            return {
                "model_type": "roberta_fallback",
                "respect_total": round(respect_total, 2),
                "contempt_total": round(contempt_total, 2),
                "all_emotions": all_emotions
            }
            
    except Exception as e:
        logging.error(f"Error during analysis: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred during analysis.")

@app.post("/feedback")
async def receive_feedback(payload: FeedbackPayload):
    feedback_file = 'feedback_log.xlsx'
    try:
        # Handle both LLM and RoBERTa output formats
        if 'overall_peace_score' in payload.model_output:
            # LLM format
            score = payload.model_output.get('overall_peace_score', 0)
            score_type = 'peace_score'
        else:
            # RoBERTa format
            score = payload.model_output.get('respect_total', 0) - payload.model_output.get('contempt_total', 0)
            score_type = 'respect_contempt_diff'

        feedback_data = {
            'timestamp': pd.Timestamp.now(),
            'user_rating': 'up' if payload.user_rating == 1 else 'down',
            'user_emotion': payload.user_emotion,
            'user_comment': payload.user_comment,
            'score': score,
            'score_type': score_type,
            'transcript': payload.transcript
        }
        
        new_feedback_df = pd.DataFrame([feedback_data])

        try:
            existing_df = pd.read_excel(feedback_file)
            combined_df = pd.concat([existing_df, new_feedback_df], ignore_index=True)
        except FileNotFoundError:
            combined_df = new_feedback_df

        combined_df.to_excel(feedback_file, index=False)
        
        return {"status": "success", "message": "Feedback received"}
    except Exception as e:
        logging.error(f"Failed to process feedback: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to save feedback.")
