# Anonim murojaat bot — Python
GitHub Pages Python backendni ishlatmaydi. Ushbu loyiha FastAPI bilan Vercel yoki doimiy Python serverida ishlaydi. Vercel import qilganda Root Directory: python-anonim.
.env.example faylini .env ga nusxalang. Haqiqiy tokenni GitHub ga push qilmang. Google Sheets API uchun service account yarating, jadvalni shu emailga Editor sifatida ulashing, GOOGLE_CLIENT_EMAIL va GOOGLE_PRIVATE_KEY ni kiriting. Jadvalni Restricted qiling.
Vercel Environment Variables bo‘limiga .env qiymatlarini kiriting, PUBLIC_URL sifatida production manzilini yozing. Deploy protection Telegram webhookni bloklamasligi kerak.
Lokal: pip install -r requirements.txt; uvicorn api.index:app --port 8000.
Deploydan keyin python setup_webhook.py ni ishga tushiring. Bu mavjud jadvallarni saqlagan holda yetishmaganlarini yaratadi va webhookni ulaydi.
Telegram: /start, /id, /admin, /cancel.
Google Sheets ichida rasm Base64 bo‘laklarida saqlanadi. Anonim sessiyalar HMAC identifikator bilan vaqtincha saqlanadi; mutlaq anonimlik kafolatlanmaydi. Eski sessiyalarni va jadval tarixini davriy tozalash zarur. Vercel keshi doimiy emas. Bir vaqtda ko‘p murojaatlar uchun tranzaksion DB tavsiya etiladi.
