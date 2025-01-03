from fastapi import WebSocket
from fastapi.websockets import WebSocketDisconnect
import asyncio
import json
from app import manager
from app.core.audio_recorder import AudioRecorder
from app.core.openai_client import OpenAIClient
from app.services.conversation_service import ConversationService
from app.utils.audio_utils import validate_audio_payload
from app.config import Config

class MediaStreamHandler:
    def __init__(self):
        self.openai_client = OpenAIClient(
            Config.OPENAI_API_KEY,
            Config.TIMEOUT,
            Config.HEARTBEAT_INTERVAL
        )
        self.conversation_service = ConversationService()
        
    async def handle_stream(self, websocket: WebSocket):
        await manager.connect(websocket)
        recorder = None
        is_initial = True
        
        try:
            openai_ws = await self.openai_client.connect()
            stream_sid = None
            
            await self.openai_client.initialize_session(
                openai_ws,
                Config.VOICE,
                f"{Config.BASE_INSTRUCTIONS}\n{Config.BIO_MESSAGE if is_initial else Config.FULL_BIO}",
                is_initial
            )
            
            receive_task = asyncio.create_task(
                self._handle_twilio_messages(websocket, openai_ws, recorder)
            )
            send_task = asyncio.create_task(
                self._handle_openai_messages(websocket, openai_ws)
            )
            
            done, pending = await asyncio.wait(
                [receive_task, send_task],
                return_when=asyncio.FIRST_EXCEPTION
            )
            
            for task in pending:
                task.cancel()
                
        except Exception as e:
            print(f"Connection error: {e}")
        finally:
            if recorder:
                recorder.save()
            await self._cleanup(openai_ws, websocket)
            
    async def _handle_twilio_messages(self, websocket, openai_ws, recorder):
        try:
            async for message in websocket.iter_text():
                data = json.loads(message)
                
                if recorder:
                    recorder.add_conversation_data(data)
                    
                if data['event'] == 'media':
                    if not await validate_audio_payload(data['media']['payload']):
                        continue
                        
                    self.conversation_service.latest_media_timestamp = int(data['media']['timestamp'])
                    
                    if recorder:
                        recorder.add_frame(data['media']['payload'])
                        
                    audio_append = {
                        "type": "input_audio_buffer.append",
                        "audio": data['media']['payload']
                    }
                    await openai_ws.send(json.dumps(audio_append))
                    
                elif data['event'] == 'start':
                    recorder = AudioRecorder(
                        data['start']['callSid'],
                        Config.RECORDINGS_DIR,
                        Config.CONVERSATIONS_DIR
                    )
                    print(f"Incoming stream started: {data['start']['streamSid']}")
                    
        except WebSocketDisconnect:
            if recorder:
                recorder.save()
                
    async def _handle_openai_messages(self, websocket, openai_ws):
        try:
            async for message in openai_ws:
                response = json.loads(message)
                if response['type'] in Config.LOG_EVENT_TYPES:
                    print(f"Received event: {response['type']}", response)
                    
                await self.conversation_service.handle_openai_response(
                    response, websocket, self.stream_sid
                )
                
        except Exception as e:
            print(f"Error in OpenAI message handling: {e}")
            
    async def _cleanup(self, openai_ws, websocket):
        try:
            await openai_ws.close()
            await manager.disconnect(websocket)
        except Exception as e:
            print(f"Error in cleanup: {e}")