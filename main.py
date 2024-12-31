import os
import json
import base64
import asyncio
import wave
import audioop
import websockets
import backoff
from datetime import datetime
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.websockets import WebSocketDisconnect
from twilio.twiml.voice_response import VoiceResponse, Connect, Say, Stream
from dotenv import load_dotenv

# Create necessary directories
RECORDINGS_DIR = "recordings"
CONVERSATIONS_DIR = "conversations"

os.makedirs(RECORDINGS_DIR, exist_ok=True)
os.makedirs(CONVERSATIONS_DIR, exist_ok=True)

BIO_MESSAGE = """Cheikh Youssouf Hassane DIALLO est un réformateur, chercheur, écrivain et homme politique malien. Ancien candidat aux élections présidentielles du Mali en 2002 et actuel président d'honneur de FUSI-MALI (Front Uni pour la Sauvegarde de l'Intégrité du Mali), il est né le 10 septembre 1953 à Fafa (Ansongo). Marié et père de 5 enfants, il est détenteur d'un Baccalauréat malien du lycée Franco-Arabe de Tombouctou, avec une spécialisation en Philosophie/Langues."""

ECONOMIC_PRIORITIES = """
• Développer une économie autosuffisante centrée sur l'agriculture et l'industrie
• Moderniser l'agriculture et créer des industries de transformation
• Construire des infrastructures économiques modernes
• Valoriser les ressources minières avec transformation locale
• Promouvoir l'entrepreneuriat jeune et féminin
• Créer des emplois décents pour les jeunes
• Assurer l'indépendance financière vis-à-vis de l'aide étrangère
• Digitaliser l'économie et développer les TIC
"""

YOUTH_PRIORITIES = """
• Former les jeunes aux métiers d'avenir et au numérique
• Encourager l'entrepreneuriat et l'innovation chez les jeunes
• Créer des espaces pour activités culturelles et sportives
• Offrir des formations professionnelles adaptées au marché
• Renforcer les programmes de mentorat et leadership
• Faciliter l'accès au financement pour les projets des jeunes
"""

FULL_BIO = """Cheikh Youssouf Hassane DIALLO est un réformateur, chercheur, écrivain et homme politique malien. Ancien candidat aux élections présidentielles du Mali en 2002 et actuel président d'honneur de FUSI-MALI (Front Uni pour la Sauvegarde de l'Intégrité du Mali), il est né le 10 septembre 1953 à Fafa (Ansongo). Marié et père de 5 enfants, il est détenteur d'un Baccalauréat malien du lycée Franco-Arabe de Tombouctou, avec une spécialisation en Philosophie/Langues.

Il possède également un Diplôme Universitaire en Langue arabe et Études islamiques de l'Institut de Langue Arabe de l'Université du Roi Abdul Aziz, campus de La Mecque (aujourd'hui Umm Al-Qura University) en Arabie Saoudite. De plus, il détient un Bachelor Degree en Économie de la Faculté des Sciences Économiques et Administratives de l'Université du Roi Abdelaziz, campus de Djeddah en Arabie Saoudite, ainsi qu'un certificat d'« Advanced Level English » délivré par le Centre Culturel Américain à Niamey au Niger, supervisé par l'Université du Michigan aux États-Unis. Il a également étudié les Sciences Politiques à l'Institut d'Études Politiques de Grenoble.

De juin 1993 à novembre 2019, il a occupé un poste de cadre professionnel au Secrétariat général de l'Organisation de la Coopération Islamique (OCI). Pendant cette période, il a participé à plus d'une vingtaine de sessions de la Conférence Islamique au Sommet et du Conseil des Ministres des Affaires étrangères de l'OCI.

Il est membre fondateur du Cercle d'Études, de Recherches et de Formation islamiques au Mali (CERFIM) à Bamako, et a participé à la création de nombreuses organisations islamiques. Il a été président du Conseil des Maliens d'Arabie Saoudite (CMAS) à Djeddah de 2005 à 2015."""

load_dotenv()

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PORT = int(os.getenv('PORT', 8000))
VOICE = 'alloy'
MAX_RETRIES = 3
TIMEOUT = 30
HEARTBEAT_INTERVAL = 30
LOG_EVENT_TYPES = [
    'error', 'response.content.done', 'rate_limits.updated',
    'response.done', 'input_audio_buffer.committed', 
    'input_audio_buffer.speech_stopped', 'input_audio_buffer.speech_started',
    'session.created'
]

app = FastAPI()

class AudioRecorder:
    def __init__(self, call_sid):
        self.frames = []
        self.call_sid = call_sid
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filename = os.path.join(RECORDINGS_DIR, f"call_{call_sid}_{timestamp}.wav")
        self.conversation_data = []
        self.conversation_filename = os.path.join(CONVERSATIONS_DIR, f"conversation_{call_sid}_{timestamp}.json")
        
    def add_frame(self, audio_data):
        decoded_audio = base64.b64decode(audio_data)
        self.frames.append(decoded_audio)
    
    def add_conversation_data(self, data):
        self.conversation_data.append({
            'timestamp': datetime.now().isoformat(),
            'data': data
        })
    
    def save(self):
        # Save audio file
        with wave.open(self.filename, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            pcm_frames = b''
            for frame in self.frames:
                pcm_frame = audioop.ulaw2lin(frame, 2)
                pcm_frames += pcm_frame
            wf.writeframes(pcm_frames)
            
        # Save conversation JSON
        with open(self.conversation_filename, 'w') as f:
            json.dump(self.conversation_data, f, indent=2)
            
        return self.filename, self.conversation_filename

class WebSocketConnectionManager:
    def __init__(self):
        self.active_connections = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        await websocket.close()

    async def cleanup(self):
        for connection in self.active_connections.copy():
            await self.disconnect(connection)

manager = WebSocketConnectionManager()

@app.on_event("shutdown")
async def shutdown_event():
    await manager.cleanup()

@app.get("/", response_class=JSONResponse)
async def index_page():
    return {"message": "Twilio Media Stream Server is running!"}

@app.api_route("/incoming-call", methods=["GET", "POST"])
async def handle_incoming_call(request: Request):
    response = VoiceResponse()
    response.say("Please wait")
    response.pause(length=1)
    response.say("you can start talking!")
    host = request.headers.get('Host', request.url.hostname)
    connect = Connect()
    connect.stream(url=f'wss://{host}/media-stream')
    response.append(connect)
    return HTMLResponse(content=str(response), media_type="application/xml")

@backoff.on_exception(backoff.expo, Exception, max_tries=MAX_RETRIES)
async def connect_to_openai(headers):
    return await websockets.connect(
        'wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview',
        additional_headers=headers,
        ping_interval=HEARTBEAT_INTERVAL,
        ping_timeout=TIMEOUT,
        close_timeout=TIMEOUT
    )

async def validate_audio_payload(payload):
    try:
        decoded = base64.b64decode(payload)
        return len(decoded) > 0
    except:
        return False

@app.websocket("/media-stream")
async def handle_media_stream(websocket: WebSocket):
    await manager.connect(websocket)
    recorder = None
    is_initial = True
    
    async def get_next_openai_connection():
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "OpenAI-Beta": "realtime=v1"
        }
        return await connect_to_openai(headers)

    try:
        openai_ws = await get_next_openai_connection()
        stream_sid = None
        latest_media_timestamp = 0
        last_assistant_item = None
        mark_queue = []
        response_start_timestamp_twilio = None
        
        async def switch_to_full_content():
            nonlocal openai_ws, is_initial
            await openai_ws.close()
            openai_ws = await get_next_openai_connection()
            is_initial = False
            await initialize_session(openai_ws, is_initial=False)
            
        await initialize_session(openai_ws, is_initial=True)

        async def receive_from_twilio():
            nonlocal stream_sid, latest_media_timestamp, recorder
            try:
                async for message in websocket.iter_text():
                    data = json.loads(message)
                    if recorder:
                        recorder.add_conversation_data(data)
                        
                    if data['event'] == 'media':
                        if not await validate_audio_payload(data['media']['payload']):
                            continue
                            
                        latest_media_timestamp = int(data['media']['timestamp'])
                        if recorder:
                            recorder.add_frame(data['media']['payload'])
                            
                        audio_append = {
                            "type": "input_audio_buffer.append",
                            "audio": data['media']['payload']
                        }
                        await openai_ws.send(json.dumps(audio_append))
                        
                    elif data['event'] == 'start':
                        stream_sid = data['start']['streamSid']
                        recorder = AudioRecorder(data['start']['callSid'])
                        print(f"Incoming stream has started {stream_sid}")
                        response_start_timestamp_twilio = None
                        latest_media_timestamp = 0
                        last_assistant_item = None
                    elif data['event'] == 'mark':
                        if mark_queue:
                            mark_queue.pop(0)
                    elif data['event'] == 'stop':
                        if recorder:
                            audio_file, conversation_file = recorder.save()
                            print(f"Call recording saved: {audio_file}")
                            print(f"Conversation data saved: {conversation_file}")
            except WebSocketDisconnect:
                if recorder:
                    recorder.save()
                await cleanup_connections()
            except Exception as e:
                print(f"Error in receive_from_twilio: {e}")
                if recorder:
                    recorder.save()
                await cleanup_connections()

        async def send_to_twilio():
            nonlocal stream_sid, last_assistant_item, response_start_timestamp_twilio
            try:
                async for openai_message in openai_ws:
                    response = json.loads(openai_message)
                    if response['type'] in LOG_EVENT_TYPES:
                        print(f"Received event: {response['type']}", response)

                    if response.get('type') == 'response.audio.delta' and 'delta' in response:
                        audio_delta = {
                            "event": "media",
                            "streamSid": stream_sid,
                            "media": {
                                "payload": response['delta']
                            }
                        }
                        await websocket.send_json(audio_delta)

                        if response_start_timestamp_twilio is None:
                            response_start_timestamp_twilio = latest_media_timestamp

                        if response.get('item_id'):
                            last_assistant_item = response['item_id']

                        await send_mark(websocket, stream_sid)

                    if response.get('type') == 'input_audio_buffer.speech_started':
                        print("Speech started detected.")
                        if last_assistant_item:
                            print(f"Interrupting response with id: {last_assistant_item}")
                            await handle_speech_started_event()

                    if is_initial and response.get('type') == 'response.content.part':
                        content = response.get('content', '').lower()
                        if any(word in content for word in ['plus', 'suite', 'continue', 'details']):
                            await switch_to_full_content()

            except Exception as e:
                print(f"Error in send_to_twilio: {e}")
                await cleanup_connections()

        async def handle_speech_started_event():
            nonlocal response_start_timestamp_twilio, last_assistant_item
            try:
                if mark_queue and response_start_timestamp_twilio is not None:
                    elapsed_time = min(latest_media_timestamp - response_start_timestamp_twilio, 5000)
                    
                    if last_assistant_item:
                        truncate_event = {
                            "type": "conversation.item.truncate",
                            "item_id": last_assistant_item,
                            "content_index": 0,
                            "audio_end_ms": elapsed_time
                        }
                        await openai_ws.send(json.dumps(truncate_event))

                    await websocket.send_json({
                        "event": "clear",
                        "streamSid": stream_sid
                    })

                    mark_queue.clear()
                    last_assistant_item = None
                    response_start_timestamp_twilio = None
            except Exception as e:
                print(f"Error in handle_speech_started_event: {e}")

        async def send_mark(connection, stream_sid):
            if stream_sid:
                try:
                    mark_event = {
                        "event": "mark",
                        "streamSid": stream_sid,
                        "mark": {"name": "responsePart"}
                    }
                    await connection.send_json(mark_event)
                    mark_queue.append('responsePart')
                except Exception as e:
                    print(f"Error in send_mark: {e}")

        async def cleanup_connections():
            try:
                await openai_ws.close()
                await manager.disconnect(websocket)
            except Exception as e:
                print(f"Error in cleanup_connections: {e}")

        try:
            receive_task = asyncio.create_task(receive_from_twilio())
            send_task = asyncio.create_task(send_to_twilio())
            
            done, pending = await asyncio.wait(
                [receive_task, send_task],
                return_when=asyncio.FIRST_EXCEPTION
            )
            
            for task in pending:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                
        except Exception as e:
            print(f"Error in tasks: {e}")
        finally:
            await cleanup_connections()
            
    except Exception as e:
        print(f"Connection error: {e}")
        await manager.disconnect(websocket)

async def initialize_session(openai_ws, is_initial=True):
    base_instructions = """
    Vous êtes un assistant qui répond en français. Voici les règles à suivre:
    - Quand on vous pose des questions sur Cheikh Youssouf Hassane Diallo, donnez une brève introduction.
    - Gardez les réponses naturelles et brèves, moins de 5 secondes.
    - Utilisez un ton conversationnel avec des pauses naturelles.
    - Si on demande plus de détails sur l'économie ou la jeunesse, partagez les priorités correspondantes
    - Terminez toujours en demandant si la personne souhaite en savoir plus.
    - Si vous ne comprenez pas une question, dites "Je ne comprends pas, pouvez-vous reformuler ?"
    - Si vous ne savez pas la réponse, dites "Je ne sais pas, voulez-vous en savoir plus ?"
    - Si vous ne connaissez pas la réponse, dites "Je ne connais pas, désolé, voulez-vous en savoir plus ?"
    """
    
    content = BIO_MESSAGE if is_initial else FULL_BIO
    
    session_update = {
        "type": "session.update",
        "session": {
            "turn_detection": {"type": "server_vad"},
            "input_audio_format": "g711_ulaw",
            "output_audio_format": "g711_ulaw",
            "voice": VOICE,
            "instructions": f"{base_instructions}\n{content}",
            "modalities": ["text", "audio"],
        }
    }
    print('Sending session update:', json.dumps(session_update))
    try:
        await openai_ws.send(json.dumps(session_update))
    except Exception as e:
        print(f"Error in initialize_session: {e}")
        raise

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)