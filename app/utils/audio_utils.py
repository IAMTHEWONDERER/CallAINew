import base64
from typing import Union

async def validate_audio_payload(payload: str) -> bool:
    try:
        decoded = base64.b64decode(payload)
        return len(decoded) > 0
    except:
        return False
