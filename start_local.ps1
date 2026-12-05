# Lokal Windows muhitida butun platformani (API + Bot + Admin Panel) ishga tushirish
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "1/3: Backend API (http://localhost:8000) ishga tushirilmoqda..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000"

Write-Host "2/3: Telegram Bot (@EduFlowOnlineBot) ishga tushirilmoqda..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; .\.venv\Scripts\python.exe -m app.bot_main"

Write-Host "3/3: Admin Panel (http://localhost:3000) ishga tushirilmoqda..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\admin-panel'; npm run dev -- --port 3000"

Write-Host "`nBarcha xizmatlar alohida oynalarda ishga tushirildi!" -ForegroundColor Magenta
Write-Host "Admin Panel: http://localhost:3000  (Login: admin / AdminStrongPassword123!)"
Write-Host "API Docs:    http://localhost:8000/docs"
Write-Host "Telegram:    https://t.me/EduFlowOnlineBot"
