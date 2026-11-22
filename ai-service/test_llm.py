import os
import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("LLM_API_KEY")
model = os.getenv("LLM_MODEL", "gemini-3.5-flash")
if not key:
    raise SystemExit("Clé introuvable : vérifiez le fichier .env")

url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
r = requests.post(
    url,
    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    json={"contents": [{"parts": [{"text": "Explique le protocole TCP en 2 phrases."}]}]},
    timeout=60,
)

print("Code HTTP :", r.status_code)
if r.ok:
    parts = r.json()["candidates"][0]["content"]["parts"]
    print("".join(p.get("text", "") for p in parts))
else:
    print(r.text)