from twilio.twiml.voice_response import VoiceResponse, Connect, Say, Stream

class TwilioService:
    @staticmethod
    def create_response(host: str) -> VoiceResponse:
        """Create a TwiML response for incoming calls.
        
        Args:
            host: Server hostname for WebSocket connection
            
        Returns:
            TwiML response object
        """
        response = VoiceResponse()
        
        # Initial greeting
        response.say("Please wait")
        response.pause(length=1)
        response.say("you can start talking!")
        
        # Set up media stream
        connect = Connect()
        connect.stream(url=f'wss://{host}/media-stream')
        response.append(connect)
        
        return response