import os
import wave
import json
import base64
import audioop
from datetime import datetime
from utils.file_utils import ensure_directory_exists

class AudioRecorder:
    def __init__(self, call_sid):
        self.frames = []
        self.call_sid = call_sid
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        ensure_directory_exists("data/recordings")
        ensure_directory_exists("data/conversations")
        
        self.filename = os.path.join("data/recordings", f"call_{call_sid}_{timestamp}.wav")
        self.conversation_data = []
        self.conversation_filename = os.path.join(
            "data/conversations", 
            f"conversation_{call_sid}_{timestamp}.json"
        )

    def add_frame(self, audio_data: str) -> None:
        decoded_audio = base64.b64decode(audio_data)
        self.frames.append(decoded_audio)
    
    def add_conversation_data(self, data: dict) -> None:
        self.conversation_data.append({
            'timestamp': datetime.now().isoformat(),
            'data': data
        })
    
    def save(self) -> tuple[str, str]:
        self._save_audio()
        self._save_conversation()
        return self.filename, self.conversation_filename
        
    def _save_audio(self) -> None:
        with wave.open(self.filename, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            pcm_frames = b''
            for frame in self.frames:
                pcm_frame = audioop.ulaw2lin(frame, 2)
                pcm_frames += pcm_frame
            wf.writeframes(pcm_frames)
            
    def _save_conversation(self) -> None:
        with open(self.conversation_filename, 'w') as f:
            json.dump(self.conversation_data, f, indent=2)
