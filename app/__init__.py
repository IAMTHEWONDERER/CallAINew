from fastapi import FastAPI
from app.api.routes import router
from app.core.websocket_manager import WebSocketConnectionManager

app = FastAPI()
manager = WebSocketConnectionManager()

app.include_router(router)

@app.on_event("shutdown")
async def shutdown_event():
    await manager.cleanup()