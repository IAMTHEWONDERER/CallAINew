# app/config.py
import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.load_settings()
        self.setup_environment()
        
    def load_settings(self):
        settings_path = self.base_dir / "config" / "settings.json"
        with open(settings_path) as f:
            self.settings = json.load(f)
            
    def setup_environment(self):
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.port = int(os.getenv('PORT', self.settings['app']['port']))
        self.voice = self.settings['app']['voice']

config = Config()