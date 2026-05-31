import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.environ.get("GEMINI_API_KEYS")
print(f"api_key: {api_key}")  # デバッグ用にキーが正しく読み込まれているか確認