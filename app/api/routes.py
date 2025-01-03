from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse
from services.websocket_service import WebSocketService
from core.websocket_manager import WebSocketConnectionManager
from utils.twilio_utils import create_twilio_response

router = APIRouter()
manager = WebSocketConnectionManager()

@router.get("/", response_class=JSONResponse)
async def index_page():
    return {"message": "Twilio Media Stream Server is running!"}

@router.api_route("/incoming-call", methods=["GET", "POST"])
async def handle_incoming_call(request: Request):
    host = request.headers.get('Host', request.url.hostname)
    response = create_twilio_response(host)
    return HTMLResponse(content=str(response), media_type="application/xml")

@router.websocket("/media-stream")
async def handle_media_stream(websocket: WebSocket):
    service = WebSocketService(websocket, manager)
    await service.handle_connection()