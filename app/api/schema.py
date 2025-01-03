from pydantic import BaseModel
from typing import Optional, Dict, Any

class WebSocketMessage(BaseModel):
    event: str
    data: Dict[str, Any]
    timestamp: Optional[str]

class AudioPayload(BaseModel):
    payload: str
    timestamp: str

class CallEvent(BaseModel):
    callSid: str
    streamSid: str