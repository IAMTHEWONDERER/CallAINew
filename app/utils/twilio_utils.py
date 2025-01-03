from twilio.twiml.voice_response import VoiceResponse, Connect, Say, Stream
from typing import Union

def create_twilio_response(host: str) -> VoiceResponse:
    response = VoiceResponse()
    response.say("Please wait")
    response.pause(length=1)
    response.say("you can start talking!")
    connect = Connect()
    connect.stream(url=f'wss://{host}/media-stream')
    response.append(connect)
    return response
