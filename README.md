# 🎓 Darslik Edu — Premium Telegram Ta'lim Platformasi

O‘zbekiston bozori uchun mo‘ljallangan, tijorat maqsadida foydalanishga tayyor, to‘liq funksional **Telegram ta'lim ekotizimi**.

---

## 🚀 Asosiy imkoniyatlar

- **📚 12+ fanlar va darsliklar**: Matematika, Fizika, Kimyo, Biologiya, Ingliz tili, Ona tili, Adabiyot, Tarix, Geografiya, Informatika, Rus tili va Huquq (dastlabki seed bilan tayyor).
- **🎁 Bir martalik bepul darslik**: Har bir yangi foydalanuvchi o‘zi tanlagan 1 ta darslikni bepul ochadi (Telegram ID orqali doimiy nazorat).
- **⭐ Premium obuna (60 000 so‘m / 365 kun)**: To‘lov tasdiqlangach avtomatik faollashadi, tugashidan 7 kun va 3 kun oldin eslatma yuboriladi, muddati tugagach avtomatik yopiladi.
- **🎬 Telegram Video `file_id` tizimi**: `/admin` buyrug‘i orqali botga video yuklash, tartib saqlash, oldingi/keyingi dars tugmalari, backup kanalga nusxalash va JSON orqali `file_id` eksport/import.
- **📈 O‘qish jarayoni (Progress Tracking)**: Fanlar bo‘yicha haqiqiy o‘zlashtirish foizlari, tugatilgan/tugallanmagan darslar va oxirgi joydan «Davom ettirish».
- **📝 Test tizimi**: Har bir darslikka bog‘langan 4 variantli (A/B/C/D) testlar, natijani hisoblash, to‘g‘ri javoblar tahlili va foydalanuvchi statistikasi.
- **🎯 Referal tizimi**: Anti-abuse himoyalangan shaxsiy havola (`?start=ref_USERID`), 3 ta taklif uchun +1 bepul darslik, 5 ta uchun 30 kun Premium, 10 ta uchun 90 kun Premium.
- **💳 To‘lov tizimlari (Click & Payme + Demo)**: Click Prepare/Complete MD5 imzo tekshiruvi, Payme JSON-RPC Merchant API (Basic Auth + barcha 6 metod), takroriy callbacklardan himoya va real tushumdan ajratilgan sinov rejimi.
- **🖥️ Professional Web Admin Panel (Next.js)**: Dark/Light rejim, Recharts grafiklar, Fanlar/Darsliklar/Video/Testlar CRUD, Foydalanuvchilar, Referallar, To‘lovlar, Ommaviy xabarnomalar, Audit loglar va Zaxira nusxa.

---

## 🧱 Texnologik Stack

- **Backend & Bot**: Python 3.12+, Aiogram 3, FastAPI, SQLAlchemy 2 (async), Alembic
- **Ma’lumotlar bazasi**: PostgreSQL 16 (lokal testlarda SQLite `aiosqlite` ham qo‘llab-quvvatlanadi)
- **Web Admin Panel**: Next.js 15, TypeScript, Tailwind CSS, Recharts
- **Infratuzilma**: Docker, Docker Compose

---

## 📂 Loyiha tuzilmasi

```text
.
├── backend/
│   ├── alembic/                  # Ma'lumotlar bazasi migratsiyalari
│   ├── app/
│   │   ├── api/                  # FastAPI endpointlar va Click/Payme webhooklari
│   │   ├── bot/                  # Aiogram 3 handlerlar, keyboardlar, scheduler
│   │   ├── core/                 # Sozlamalar, DB, JWT, rate limiting
│   │   ├── models/               # 18 ta SQLAlchemy ORM jadvali
│   │   ├── schemas/              # Pydantic v2 sxemalar
│   │   ├── services/             # Umumiy biznes mantiq (bot + API)
│   │   ├── bot_main.py           # Telegram bot ishga tushirish nuqtasi
│   │   ├── main.py               # FastAPI server nuqtasi
│   │   └── seed.py               # 12 ta boshlang'ich fan va testlarni yuklash
│   ├── scripts/                  # Backup va file_id eksport skriptlari
│   └── tests/                    # Pytest avtomatlashtirilgan testlar
├── admin-panel/                  # Next.js Web Admin Panel
├── docker-compose.yml
├── .env.example
├── README.md
└── DEPLOYMENT.md
```

---

## ⚡ Tezkor ishga tushirish

### 1. Docker Compose orqali (Tavsiya etiladi)

```bash
cp .env.example .env
# .env fayl ichida BOT_TOKEN, JWT_SECRET_KEY va parollarni tahrirlang
docker compose up -d --build
```

Xizmatlar manzillari:
- **Admin Panel**: http://localhost:3000
- **Backend API & Swagger Docs**: http://localhost:8000/docs
- **Healthcheck**: http://localhost:8000/health

### 2. Lokal rejimda ishga tushirish (Docker’siz)

**Backend va Bot:**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
# Yangi terminalda Telegram botni ishga tushiring:
python -m app.bot_main
```

**Admin Panel:**
```bash
cd admin-panel
npm install
npm run dev
```

---

## 🧪 Testlarni ishga tushirish

```bash
cd backend
pytest -v
```

---

## 🛡️ Xavfsizlik eslatmalari

- Ishlab chiqarish (production) muhitida `.env` ichidagi `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `ADMIN_DEFAULT_PASSWORD` qiymatlarini albatta kuchli parollarga almashtiring.
- Haqiqiy to‘lovlarni qabul qilish uchun `PAYMENT_DEMO_MODE=false` qilib, `CLICK_*` va `PAYME_*` kalitlarini kiriting.
- Batafsil serverga joylashtirish qo‘llanmasi uchun [DEPLOYMENT.md](./DEPLOYMENT.md) faylini o‘qing.
