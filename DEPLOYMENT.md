# 🚀 Bepul va Production Serverga Joylashtirish Qo‘llanmasi

Ushbu qo‘llanma platformani **100% bepul bulutli xizmatlarga** (Render + Neon/Render PostgreSQL + Vercel) yoki shaxsiy VPS serverga joylashtirish tartibini ko‘rsatadi.

---

## A. 100% Bepul Bulutli Joylashtirish (Render + Vercel)

### 1-qadam: Loyihani GitHub’ga yuklash
1. GitHub’da yangi **private** repository yarating (masalan: `eduflow-platform`).
2. Loyiha papkasida quyidagi buyruqlarni bajaring (`.env` va `.db` fayllar `.gitignore` orqali avtomatik himoyalangan):
```bash
git init
git add .
git commit -m "Initial commit: EduFlow education platform"
git branch -M main
git remote add origin https://github.com/SIZNING_LOGIN/eduflow-platform.git
git push -u origin main
```

### 2-qadam: Backend + Telegram Bot + PostgreSQL (Render.com)
1. [Render.com](https://render.com) ga GitHub bilan kiring (bank kartasi talab qilinmaydi).
2. **New → Blueprint** tugmasini bosing va `eduflow-platform` repositoriyasini tanlang.
3. Render [render.yaml](render.yaml) faylini avtomatik o‘qiydi va ikkita bepul xizmat yaratadi:
   - `darslik-edu-api-bot` (FastAPI + Aiogram Bot + Scheduler bitta konteynerda)
   - `darslik-edu-db` (PostgreSQL)
4. Ochilgan oynada majburiy o‘zgaruvchilarni kiriting:
   - `BOT_TOKEN`: `9168093802:...` (`@BotFather` tokeningiz)
   - `ADMIN_DEFAULT_PASSWORD`: kuchli parol
   - `CORS_ORIGINS`: hozircha `http://localhost:3000` (3-qadamdan so‘ng Vercel manziliga yangilang)
5. Deploy tugagach, Render sizga HTTPS manzil beradi (masalan: `https://darslik-edu-api-bot.onrender.com`).
   - `RENDER_EXTERNAL_URL` Render tomonidan avtomatik beriladi va bot webhook (`https://.../api/v1/webhooks/telegram`) avtomatik ulanadi!
   - *Maslahat*: Render Free Web Service 15 daqiqa harakatsizlikda uxlaydi; Telegram xabar kelganda o‘zi uyg‘onadi. 24/7 uyg‘oq turishi uchun bepul [UptimeRobot](https://uptimerobot.com) da har 5 daqiqada `https://darslik-edu-api-bot.onrender.com/health` ni ping qildirib qo‘yishingiz mumkin.
   - *PostgreSQL eslatma*: Render’ning bepul PostgreSQL bazasi 30 kundan keyin cheklanadi; doimiy bepul baza uchun [Neon.tech](https://neon.tech) da bepul Postgres ochib, Render’dagi `DATABASE_URL` o‘rniga Neon URL ini qo‘ying.

### 3-qadam: Web Admin Panel (Vercel — doimiy bepul)
Terminalda:
```bash
cd admin-panel
vercel login
vercel --prod
```
Yoki [Vercel.com](https://vercel.com) → **Add New Project** → GitHub repo → **Root Directory: `admin-panel`**:
- **Environment Variable** qo‘shing:
  - `NEXT_PUBLIC_API_URL` = `https://darslik-edu-api-bot.onrender.com/api/v1`
- Deploy tugagach olingan `https://....vercel.app` manzilini Render’dagi `CORS_ORIGINS` ga yozib saqlang.

---

## B. VPS Serverga Joylashtirish (Docker Compose)

1. `.env.example` ni `.env` ga nusxalab, kuchli parollar va domenlarni kiriting.
2. `docker compose up -d --build` orqali barcha 4 konteynerni (`postgres`, `backend`, `bot`, `admin-panel`) ishga tushiring.
3. Click va Payme kabinetida webhook URL larni ulang:
   - **Click Prepare**: `https://api.sizning-domen.uz/api/v1/webhooks/click/prepare`
   - **Click Complete**: `https://api.sizning-domen.uz/api/v1/webhooks/click/complete`
   - **Payme JSON-RPC**: `https://api.sizning-domen.uz/api/v1/webhooks/payme`
