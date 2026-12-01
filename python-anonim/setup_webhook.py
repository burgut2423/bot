import os, hmac, hashlib, httpx
from dotenv import load_dotenv
load_dotenv()
token=os.environ["BOT_TOKEN"]
url=os.environ["PUBLIC_URL"].rstrip("/")
secret=hmac.new(token.encode(),b"telegram-webhook-v3",hashlib.sha256).hexdigest()
response=httpx.post(url+"/api/setup",headers={"Authorization":"Bearer "+secret},timeout=60)
print(response.status_code,response.text)
response.raise_for_status()
