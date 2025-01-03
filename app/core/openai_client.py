import json
import backoff
import websockets
from typing import Dict, Any
from config.settings import SETTINGS

class OpenAIClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "OpenAI-Beta": "realtime=v1"
        }
        
    @backoff.on_exception(
        backoff.expo, 
        Exception, 
        max_tries=SETTINGS['MAX_RETRIES']
    )
    async def connect(self) -> websockets.WebSocketClientProtocol:
        return await websockets.connect(
            'wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview',
            additional_headers=self.headers,
            ping_interval=SETTINGS['HEARTBEAT_INTERVAL'],
            ping_timeout=SETTINGS['TIMEOUT'],
            close_timeout=SETTINGS['TIMEOUT']
        )
        
    async def initialize_session(
        self, 
        ws: websockets.WebSocketClientProtocol, 
        is_initial: bool = True,
        voice: str = SETTINGS['VOICE']
    ) -> None:
        from config.prompts import PROMPTS
        
        content = PROMPTS['BIO_MESSAGE'] if is_initial else PROMPTS['FULL_BIO']
        
        session_update = {
            "type": "session.update",
            "session": {
                "turn_detection": {"type": "server_vad"},
                "input_audio_format": "g711_ulaw",
                "output_audio_format": "g711_ulaw",
                "voice": voice,
                "instructions": f"{PROMPTS['BASE_INSTRUCTIONS']}\n{content}",
                "modalities": ["text", "audio"],
            }
        }
        await ws.send(json.dumps(session_update))
