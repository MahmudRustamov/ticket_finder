# Chipta joylarini kuzatuvchi bot

Bot Avtoticket va UzRailways qidiruv sahifalarini Chromium orqali tekshiradi. Bo‘sh joy paydo bo‘lsa, Telegramga xabar yuboradi. Joy mavjud ekan, ayni taklifni qayta yubormaydi; joy tugab, keyin yana ochilsa, yangi xabar yuboradi.

## Loyihaning tuzilishi

| Fayl | Vazifasi |
| --- | --- |
| `bot.py` | Ishga tushirish va buyruq satri |
| `ticket_finder/config.py` | `.env` va `watches.json` sozlamalari |
| `ticket_finder/sources.py` | Avtoticket va UzRailways sahifalari |
| `ticket_finder/telegram.py` | Telegram API |
| `ticket_finder/runner.py` | Tekshirish, takror xabarlarni cheklash va holat |
| `server.py` | Bot bilan birga ishlaydigan `/health` HTTP endpointi |
| `watches.json` | Kuzatiladigan yo‘nalishlar |

## Ishga tushirish

macOS terminalida loyiha papkasida:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

`python -m playwright install chromium` internet orqali brauzerni bir marta yuklaydi. macOS da Google Chrome allaqachon o‘rnatilgan bo‘lsa, bot undan avtomatik foydalanadi va bu buyruqni o‘tkazib yuborish mumkin. Boshqa joydagi brauzer uchun `.env` faylida `CHROMIUM_EXECUTABLE` yo‘lini ko‘rsating.

@BotFather orqali **yangi** bot tokenini oling. Avvalgi token kodda oshkor bo‘lgan, shu sababli uni @BotFather orqali bekor qiling. `.env.example` faylidan `.env` yarating va yangi tokenni kiriting:

```bash
cp .env.example .env
```

`.env` fayli ichida:

```dotenv
TELEGRAM_BOT_TOKEN=YANGI_TOKEN
TELEGRAM_CHAT_ID=
```

Telegramda o‘z botingizga shaxsiy chatda `/start` yuboring. So‘ng chat ID ni oling:

```bash
python bot.py --chat-id
```

Chiqqan raqamni `.env` faylidagi `TELEGRAM_CHAT_ID=` dan keyin yozing. Botni ishga tushiring:

```bash
./run.sh
```

`./run.sh` loyiha papkasidan ham, boshqa papkadan ham ishlaydi. Jarayonni to‘xtatish uchun terminalda `Ctrl+C` bosing.

## Cron uchun health server

Botni HTTP server bilan birga ishlatish uchun `./run.sh` o‘rniga quyidagini ishga tushiring:

```bash
./serve.sh
```

Server `PORT` muhit o‘zgaruvchisidagi portni ishlatadi, qiymat berilmasa `8000` ni oladi. Lokal tekshiruv: `curl -i http://localhost:8000/health`. Bot ishlayotgan bo‘lsa `200` va `{"status": "ok"}`, bot to‘xtagan bo‘lsa `503` qaytadi. Cron xizmatida ommaviy hosting manzilingizdagi `https://SIZNING-DOMEN/health` URL’ni ping qiling. Lokal `localhost` manzili tashqi cron xizmatidan ochilmaydi.

`/health` faqat holatni ko‘rsatadi; har pingda yangi chipta tekshiruvi boshlanmaydi. Bot `watches.json` dagi oraliq bo‘yicha o‘zi tekshiradi. `./run.sh` va `./serve.sh` ni bir vaqtda ishga tushirmang, chunki ular bir xil Telegram bot va `state.json` faylidan foydalanadi.

### Render'da ishga tushirish (Python runtime)

Render servisi Settings sahifasida quyidagilarni kiriting:

| Sozlama | Qiymat |
| --- | --- |
| Build Command | `pip install -r requirements.txt && PLAYWRIGHT_BROWSERS_PATH=0 python -m playwright install --only-shell chromium` |
| Start Command | `python3 server.py` |
| Health Check Path | `/health` |

Build Command Playwright kutubxonasini va unga mos Chromium headless brauzerini o‘rnatadi. Render Environment sahifasida `TELEGRAM_BOT_TOKEN` va `TELEGRAM_CHAT_ID` ni kiriting. Lokal `.env` Git orqali Render'ga yuborilmaydi. Sozlamalarni saqlagach, yangi deploy boshlang. Logda `Health server: .../health` va ikkala yo‘nalish tekshiruvlari chiqishi kerak.

Bot ishlab turganida shu shaxsiy chatda `/start`, `/status` yoki `/help` yuborsangiz, bot kuzatilayotgan yo‘nalishlarni ko‘rsatadi. Telegram buyruqlari taxminan 5 soniyada bir tekshiriladi; sayt tekshiruvi davom etayotgan bo‘lsa, javob biroz kechikishi mumkin.

`.env` Git uchun e’tiborsiz fayl. Tokenni hech kimga yubormang va kodga kiritmang. Terminalda `export` qilingan qiymatlar `.env` dagi qiymatlardan ustun turadi; eski token qolgan bo‘lsa, `unset TELEGRAM_BOT_TOKEN` bilan olib tashlang.

## Sozlamalarni tekshirish

```bash
python bot.py --check
```

Bu buyruq saytlarni bir marta tekshiradi va natijani terminalga chiqaradi. Token yoki chat ID talab qilinmaydi. Brauzer oynasini ko‘rish uchun `--headed` qo‘shing. Tekshiruv xatosi bo‘lsa, buyruq xato kodi bilan tugaydi.

Telegramga ulanish xatosi chiqsa, avval `curl -I --max-time 10 https://api.telegram.org` bilan tarmoqni tekshiring. `HTTP 401` token bekor qilinganini yoki noto‘g‘ri kiritilganini bildiradi. DNS xatosi bo‘lsa, internet, VPN yoki proxy sozlamalarini tekshiring.

## Yo‘nalishlar

`watches.json` ichida 2026-12-20 uchun Toshkent → Denov avtobus havolasi bor. Boshqa sana yoki yo‘nalish uchun Avtoticket qidiruv natijasidagi to‘liq `/trips/…` havolasini qo‘ying. O‘tgan sana kuzatilmaydi.

Poyezd kuzatuvi hozir yoqilgan: Toshkent → Denov, 2026-12-20. Boshqa yo‘nalish yoki sana uchun `train` yozuvidagi `from`, `to`, `date` maydonlarini o‘zgartiring. Stansiya nomlari UzRailways qidiruvidagi nomlarga mos bo‘lsin.

Ixtiyoriy sozlamalar:

- `"time": "19:30"` faqat shu vaqtdagi jo‘nashlarni kuzatadi.
- `"contains": "Ekonom"` reys yoki vagon nomi bo‘yicha filtrlaydi.
- `interval_seconds` tekshiruv oralig‘i; hozir 60 soniya va eng kam qiymat ham 60 soniya.

Bot yuborilgan xabarlar holatini `state.json` faylida saqlaydi. Jarayon yoki kompyuter uxlab qolsa, kuzatuv to‘xtaydi. Uzluksiz kuzatish uchun bot doim ishlaydigan kompyuter yoki serverda ishga tushirilishi kerak.
