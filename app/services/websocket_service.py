import os
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse

from core.websocket_manager import WebSocketConnectionManager
from services.websocket_service import WebSocketService
from utils.twilio_utils import create_twilio_response
from config.settings import SETTINGS

# Create necessary directories
os.makedirs("recordings", exist_ok=True)
os.makedirs("conversations", exist_ok=True)

app = FastAPI()
manager = WebSocketConnectionManager()

@app.on_event("shutdown")
async def shutdown_event():
    await manager.cleanup()

@app.get("/", response_class=JSONResponse)
async def index_page():
    return {"message": "Twilio Media Stream Server is running!"}

@app.api_route("/incoming-call", methods=["GET", "POST"])
async def handle_incoming_call(request: Request):
    host = request.headers.get('Host', request.url.hostname)
    response = create_twilio_response(host)
    return HTMLResponse(content=str(response), media_type="application/xml")

@app.websocket("/media-stream")
async def handle_media_stream(websocket: WebSocket):
    service = WebSocketService(websocket, manager)
    await service.handle_connection()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=SETTINGS['PORT'])