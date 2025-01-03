import os
from typing import Any, Dict
from dotenv import load_dotenv

load_dotenv()

SETTINGS: Dict[str, Any] = {
    "OPENAI_API_KEY": os.getenv('OPENAI_API_KEY'),
    "PORT": int(os.getenv('PORT', 8000)),
    "VOICE": "alloy",
    "MAX_RETRIES": 3,
    "TIMEOUT": 30,
    "HEARTBEAT_INTERVAL": 30,
    "LOG_EVENT_TYPES": [
        "error",
        "response.content.done",
        "rate_limits.updated",
        "response.done",
        "input_audio_buffer.committed",
        "input_audio_buffer.speech_stopped",
        "input_audio_buffer.speech_started",
        "session.created"
    ],
    "DIRECTORIES": {
        "RECORDINGS": "data/recordings",
        "CONVERSATIONS": "data/conversations"
    }
}   