import json
from typing import Dict, List, Any, Optional
from fastapi import WebSocket

class ConversationService:
    def __init__(self):
        """Initialize conversation service."""
        self.mark_queue: List[str] = []
        self.last_assistant_item: Optional[str] = None
        self.response_start_timestamp_twilio: Optional[int] = None
        self.latest_media_timestamp: int = 0

    async def handle_openai_response(
        self, 
        response: Dict[str, Any], 
        websocket: WebSocket,
        stream_sid: str
    ) -> None:
        """Process OpenAI responses and manage conversation flow.
        
        Args:
            response: Response data from OpenAI
            websocket: Active WebSocket connection
            stream_sid: Twilio stream identifier
        """
        if response.get('type') == 'response.audio.delta' and 'delta' in response:
            await self.handle_audio_delta(response, websocket, stream_sid)
        elif response.get('type') == 'input_audio_buffer.speech_started':
            await self.handle_speech_started(websocket, stream_sid)

    async def handle_audio_delta(
        self, 
        response: Dict[str, Any], 
        websocket: WebSocket,
        stream_sid: str
    ) -> None:
        """Process audio response segments.
        
        Args:
            response: Audio delta data from OpenAI
            websocket: Active WebSocket connection
            stream_sid: Twilio stream identifier
        """
        audio_delta = {
            "event": "media",
            "streamSid": stream_sid,
            "media": {
                "payload": response['delta']
            }
        }
        await websocket.send_json(audio_delta)

        if self.response_start_timestamp_twilio is None:
            self.response_start_timestamp_twilio = self.latest_media_timestamp

        if response.get('item_id'):
            self.last_assistant_item = response['item_id']

    async def handle_speech_started(
        self, 
        websocket: WebSocket,
        stream_sid: str
    ) -> None:
        """Handle user speech interruption.
        
        Args:
            websocket: Active WebSocket connection
            stream_sid: Twilio stream identifier
        """
        if self.mark_queue and self.response_start_timestamp_twilio is not None:
            elapsed_time = min(
                self.latest_media_timestamp - self.response_start_timestamp_twilio, 
                5000
            )
            
            if self.last_assistant_item:
                truncate_event = {
                    "type": "conversation.item.truncate",
                    "item_id": self.last_assistant_item,
                    "content_index": 0,
                    "audio_end_ms": elapsed_time
                }
                await websocket.send_json(truncate_event)

            await websocket.send_json({
                "event": "clear",
                "streamSid": stream_sid
            })

            self.mark_queue.clear()
            self.last_assistant_item = None
            self.response_start_timestamp_twilio = None