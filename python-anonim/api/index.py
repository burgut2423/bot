import os, json, hashlib, hmac, base64, time, uuid, asyncio
from datetime import datetime, timezone
from collections import Counter
from urllib.parse import quote
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from google.oauth2 import service_account
from google.auth.transport.requests import Request as GoogleRequest
import httpx

load_dotenv()
app = FastAPI()
TOKEN = os.getenv("BOT_TOKEN", "")
ADMINS = set(os.getenv("ADMIN_IDS", "").replace(",", " ").split())
SHEET = os.getenv("SHEET_ID", "1HrPtUNRBW6_lYMbEayM0HCiPrcIybYQ3o2cqE36w05w")
SECRET = hmac.new(TOKEN.encode(), b"telegram-webhook-v3", hashlib.sha256).hexdigest()
EMAIL = os.getenv("GOOGLE_CLIENT_EMAIL", "")
KEY = os.getenv("GOOGLE_PRIVATE_KEY", "").replace("\\n", "\n")
client = httpx.AsyncClient(timeout=35)
credentials = None
auth_lock = asyncio.Lock()
org_cache = (0, [])
session_cache = {}
gate = asyncio.Lock()
headers = {
    "SETTINGS": ["Key","Value"],
    "ORGANIZATIONS": ["ID","Tashkilot","Faol"],
    "EMPLOYEES": ["ID","Tashkilot ID","F.I.Sh."],
    "REQUESTS": ["ID","Sana","Tashkilot ID","Tashkilot","Tur","Xodim","Izoh","Rasm soni","Holat"],
    "PHOTOS": ["Murojaat ID","Rasm ID","Qism","Jami","MIME","Base64"],
    "SESSIONS": ["Session hash","Yangilangan","JSON"],
    "MONITORING": ["Tashkilot","Jami","Anonim","Ochiq","Yangi","Korib chiqilgan"],
}
def configured():
    return bool(TOKEN and ADMINS and EMAIL and KEY)
async def google_headers():
    global credentials
    async with auth_lock:
        if credentials is None:
            credentials = service_account.Credentials.from_service_account_info(
                {"type":"service_account","client_email":EMAIL,"private_key":KEY,"token_uri":"https://oauth2.googleapis.com/token"},
                scopes=["https://www.googleapis.com/auth/spreadsheets"])
        if not credentials.valid:
            await asyncio.to_thread(credentials.refresh, GoogleRequest())
        return {"Authorization":"Bearer "+credentials.token}
async def gs(method, path="", **kwargs):
    r = await client.request(method, "https://sheets.googleapis.com/v4/spreadsheets/"+SHEET+path,
                             headers=await google_headers(), **kwargs)
    r.raise_for_status()
    return r.json()
async def read(r):
    return (await gs("GET","/values/"+quote(r,safe=""))).get("values",[])
async def write(r, rows):
    return await gs("PUT","/values/"+quote(r,safe=""),params={"valueInputOption":"RAW"},json={"values":rows})
async def append(r,rows):
    return await gs("POST","/values/"+quote(r,safe="")+":append",params={"valueInputOption":"RAW","insertDataOption":"INSERT_ROWS"},json={"values":rows})
async def tg(method, **data):
    r = await client.post("https://api.telegram.org/bot"+TOKEN+"/"+method,json=data)
    if not r.is_success or not r.json().get("ok"):
        raise RuntimeError("Telegram API failed: "+method)
    return r.json()["result"]
def btn(text,data):
    return {"text":str(text)[:100],"callback_data":data}
async def send(chat,text,rows=None):
    args={"chat_id":chat,"text":str(text)[:4000]}
    if rows: args["reply_markup"]={"inline_keyboard":rows}
    return await tg("sendMessage",**args)
def now():
    return datetime.now(timezone.utc).isoformat()
def session_key(chat):
    return hmac.new(SECRET.encode(),str(chat).encode(),hashlib.sha256).hexdigest()
async def state(chat):
    k=session_key(chat)
    v=session_cache.get(k)
    if v and time.monotonic()-v[0]<300: return v[1],v[2]
    a=await read("SESSIONS!A2:C")
    for i,row in enumerate(a,2):
        if row and row[0]==k:
            try:
                s=json.loads(row[2]) if (datetime.now(timezone.utc)-datetime.fromisoformat(row[1])).total_seconds()<3600 else {}
            except (ValueError,IndexError,TypeError): s={}
            session_cache[k]=(time.monotonic(),i,s)
            return i,s
    return None,{}
async def save(chat,row,s):
    k=session_key(chat)
    data=[[k,now(),json.dumps(s,ensure_ascii=False)]]
    if row:
        await write(f"SESSIONS!A{row}:C{row}",data)
    else:
        result=await append("SESSIONS!A:C",data)
        import re
        row=int(re.search(r"A(\d+)",result["updates"]["updatedRange"]).group(1))
    if len(session_cache)>2000: session_cache.clear()
    session_cache[k]=(time.monotonic(),row,s)
async def orgs():
    global org_cache
    if time.monotonic()-org_cache[0]>60 or not org_cache[1]:
        rows=await read("ORGANIZATIONS!A2:C")
        org_cache=(time.monotonic(),[r for r in rows if len(r)>=3 and r[2].lower()=="true"])
    return org_cache[1]
async def menu(chat,p=0,prefix="o"):
    a=await orgs()
    p=max(0,min(p,max(0,(len(a)-1)//10)))
    rows=[[btn(r[1],prefix+":"+r[0])] for r in a[p*10:p*10+10]]
    nav=[]
    if p: nav.append(btn("◀",prefix+"p:"+str(p-1)))
    if (p+1)*10<len(a): nav.append(btn("▶",prefix+"p:"+str(p+1)))
    if nav: rows.append(nav)
    await send(chat,"Tashkilotni tanlang",rows)
async def monitoring():
    a=await read("REQUESTS!A2:I")
    org=await orgs()
    rows=[]
    for oid,name,*_ in org:
        b=[r for r in a if len(r)>=9 and r[2]==oid]
        rows.append([name,len(b),sum(r[4]=="Anonim" for r in b),sum(r[4]=="Ochiq" for r in b),sum(r[8]=="Yangi" for r in b),sum(r[8]=="Korib chiqilgan" for r in b)])
    await write("MONITORING!A1:F"+str(len(rows)+1),[headers["MONITORING"]]+rows)
    return a
async def report(chat,oid=None,page=0):
    a=[r for r in await monitoring() if len(r)>=9 and (not oid or r[2]==oid)]
    a.reverse()
    page=max(0,min(page,max(0,(len(a)-1)//10)))
    rows=[[btn(r[3]+" | "+r[0][:8],"v:"+r[0])] for r in a[page*10:page*10+10]]
    nav=[]
    key=oid or "_"
    if page: nav.append(btn("◀",f"rp:{key}:{page-1}"))
    if (page+1)*10<len(a): nav.append(btn("▶",f"rp:{key}:{page+1}"))
    if nav: rows.append(nav)
    rows.append([btn("Tashkilotlar","ap:0")])
    counts=Counter(r[3] for r in a)
    await send(chat,f"📊 Jami: {len(a)}\nAnonim: {sum(r[4]=='Anonim' for r in a)}\nOchiq: {sum(r[4]=='Ochiq' for r in a)}\nYangi: {sum(r[8]=='Yangi' for r in a)}\n"+"\n".join(f"{k}: {v}" for k,v in counts.items()),rows)
async def photo_chunks(rid,ids):
    async def get(i,fid):
        f=await tg("getFile",file_id=fid)
        r=await client.get("https://api.telegram.org/file/bot"+TOKEN+"/"+f["file_path"])
        r.raise_for_status()
        if len(r.content)>2_000_000: raise ValueError("Rasm hajmi katta")
        s=base64.b64encode(r.content).decode()
        chunks=[s[j:j+40000] for j in range(0,len(s),40000)]
        return [[rid,f"{rid}-{i}",j+1,len(chunks),"image/jpeg",c] for j,c in enumerate(chunks)]
    return [r for group in await asyncio.gather(*(get(i,f) for i,f in enumerate(ids))) for r in group]
async def handle(u):
    q=u.get("callback_query")
    m=q["message"] if q else u.get("message")
    if not m or m["chat"]["type"]!="private": return
    chat=m["chat"]["id"]
    uid=str((q or m)["from"]["id"])
    d=q.get("data","") if q else ""
    t=m.get("text","") if not q else ""
    if q: await tg("answerCallbackQuery",callback_query_id=q["id"])
    if t=="/id": return await send(chat,"ID: "+uid)
    if t=="/admin" or d.startswith(("ap:","a:","v:","done:","rp:")):
        if uid not in ADMINS: return await send(chat,"Ruxsat yo‘q")
        if d.startswith("ap:"): return await menu(chat,int(d[3:]),"a")
        if d.startswith("a:"): return await report(chat,d[2:])
        if d.startswith("rp:"):
            _,oid,p=d.split(":")
            return await report(chat,None if oid=="_" else oid,int(p))
        if d.startswith(("v:","done:")):
            rid=d.split(":",1)[1]
            a=await read("REQUESTS!A2:I")
            for i,r in enumerate(a,2):
                if len(r)<9 or r[0]!=rid: continue
                if d.startswith("done:"):
                    await write(f"REQUESTS!I{i}",[["Korib chiqilgan"]])
                    await monitoring()
                    return await send(chat,"Holat yangilandi")
                await send(chat,"\n".join(f"{k}: {v}" for k,v in zip(headers["REQUESTS"],r)),[[btn("Ko‘rib chiqildi","done:"+rid)]])
                if int(r[7]):
                    p=[x for x in await read("PHOTOS!A2:F") if len(x)>=6 and x[0]==rid]
                    for pid in dict.fromkeys(x[1] for x in p):
                        b=base64.b64decode("".join(x[5] for x in sorted((x for x in p if x[1]==pid),key=lambda x:int(x[2]))))
                        response=await client.post("https://api.telegram.org/bot"+TOKEN+"/sendPhoto",data={"chat_id":str(chat)},files={"photo":("asos.jpg",b,"image/jpeg")})
                        response.raise_for_status()
                return
            return await send(chat,"Topilmadi")
        return await report(chat)
    row,s=await state(chat)
    if t in ("/start","/cancel") or d=="cancel":
        await save(chat,row,{})
        return await send(chat,"Murojaat turini tanlang. Anonim rejimda ism va Telegram ID murojaatga yozilmaydi. Matn yoki rasm shaxsingizni oshkor qilishi mumkin.",[[btn("Anonim","mode:Anonim"),btn("Ochiq","mode:Ochiq")]])
    if d in ("mode:Anonim","mode:Ochiq"):
        await save(chat,row,{"step":"org","mode":d[5:],"photos":[]})
        return await menu(chat)
    if s.get("step")=="org":
        if d.startswith("op:"): return await menu(chat,int(d[3:]))
        if d.startswith("o:"):
            r=next((r for r in await orgs() if r[0]==d[2:]),None)
            if not r: return await send(chat,"Tashkilot topilmadi")
            s.update(org=r[0],orgName=r[1],step="name" if s["mode"]=="Ochiq" else "note")
            await save(chat,row,s)
            return await send(chat,"F.I.Sh. kiriting" if s["step"]=="name" else "Izohni yozing")
    if s.get("step")=="name" and t and not t.startswith("/"):
        s.update(name=t[:200],step="note")
        await save(chat,row,s)
        return await send(chat,"Izohni yozing")
    if s.get("step")=="note" and t and not t.startswith("/"):
        s.update(note=t[:4000],step="photo",rid=str(uuid.uuid4()))
        await save(chat,row,s)
        return await send(chat,"3 tagacha rasm yuboring yoki davom eting.",[[btn("Davom etish","confirm")]])
    if s.get("step")=="photo":
        if m.get("photo"):
            p=m["photo"][-1]
            if len(s["photos"])>=3 or p.get("file_size",0)>2_000_000: return await send(chat,"3 ta, har biri 2 MB gacha.")
            s["photos"].append(p["file_id"])
            await save(chat,row,s)
            return await send(chat,"Rasm qabul qilindi.",[[btn("Davom etish","confirm")]])
        if d=="confirm":
            s["step"]="confirm"
            await save(chat,row,s)
            return await send(chat,f"{s['orgName']}\n{s['mode']}\n{s.get('name','Anonim')}\n{s['note']}\nRasm: {len(s['photos'])}",[[btn("Yuborish","submit"),btn("Bekor qilish","cancel")]])
    if s.get("step")=="confirm" and d=="submit":
        rid=s["rid"]
        if not any(r and r[0]==rid for r in await read("REQUESTS!A2:A")):
            chunks=await photo_chunks(rid,s["photos"])
            if chunks and not any(r and r[0]==rid for r in await read("PHOTOS!A2:A")): await append("PHOTOS!A:F",chunks)
            await append("REQUESTS!A:I",[[rid,now(),s["org"],s["orgName"],s["mode"],s.get("name","Anonim") if s["mode"]=="Ochiq" else "Anonim",s["note"],len(s["photos"]),"Yangi"]])
        await save(chat,row,{})
        await send(chat,"✅ Murojaat qabul qilindi. ID: "+rid)
        await monitoring()
        return
    await send(chat,"Davom etish uchun /start")
@app.get("/")
@app.get("/api/webhook")
async def health():
    return {"online":True,"configured":configured(),"version":"python-v1"}
@app.post("/api/webhook")
async def webhook(request:Request):
    if not TOKEN or not hmac.compare_digest(request.headers.get("x-telegram-bot-api-secret-token",""),SECRET): raise HTTPException(403)
    if not configured(): raise HTTPException(503,"Configuration missing")
    async with gate:
        await handle(await request.json())
    return {"ok":True}
def authorize(request):
    if not TOKEN or not hmac.compare_digest(request.headers.get("authorization",""),"Bearer "+SECRET): raise HTTPException(403)
@app.post("/api/setup")
async def setup(request:Request):
    authorize(request)
    if not configured(): raise HTTPException(503,"Configuration missing")
    meta=await gs("GET",params={"fields":"sheets(properties(title)" + ")"})
    existing={s["properties"]["title"] for s in meta["sheets"]}
    missing=[n for n in headers if n not in existing]
    if missing:
        await gs("POST",":batchUpdate",json={"requests":[{"addSheet":{"properties":{"title":n,"gridProperties":{"frozenRowCount":1}}}} for n in missing]})
    for n,h in headers.items():
        if not await read(n+"!A1:"+chr(64+len(h))+"1"): await write(n+"!A1",[h])
    if not await read("ORGANIZATIONS!A2:C2"):
        await write("ORGANIZATIONS!A2:C55",[[f"M{i}",f"{i}-son maktab",True] for i in range(1,55)])
    host=os.getenv("PUBLIC_URL") or ("https://"+os.getenv("VERCEL_PROJECT_PRODUCTION_URL",""))
    if not host.startswith("https://") or host=="https://": raise HTTPException(400,"PUBLIC_URL missing")
    result=await tg("setWebhook",url=host.rstrip("/")+"/api/webhook",secret_token=SECRET,max_connections=1,allowed_updates=["message","callback_query"])
    await monitoring()
    return {"ok":result}
