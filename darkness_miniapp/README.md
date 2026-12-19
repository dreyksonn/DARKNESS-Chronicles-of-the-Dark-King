# DARKNESS RPG — Telegram Mini App starter

Це стартовий проєкт Telegram Mini App з RPG: профіль, золото, кейси з різним лутом, інвентар, екіпіровка та бої. Дані зберігаються в SQLite.

## 1. Створити Telegram-бота
1. У Telegram відкрий **@BotFather**.
2. Виконай `/newbot`, задай назву та username.
3. Скопіюй токен у `.env` замість `PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE`.
4. Після розгортання додай URL у `WEBAPP_URL` у файлі `.env`. Команда `/start` надішле кнопку відкриття Mini App. За бажанням також налаштуй Menu Button через `/setmenubutton` у BotFather.

## 2. Запуск локально
Потрібен Python 3.11+.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Скопіюй `.env.example` у `.env`, додай BOT_TOKEN і запусти:
```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

В іншому терміналі запусти Telegram-бота:
```bash
python bot.py
```

Telegram Mini Apps потребують HTTPS-посилання, тому для реального запуску розмісти проєкт на хостингу з HTTPS (наприклад Render, Railway або VPS). У BotFather додай саме цей HTTPS URL як Menu Button.

## 3. Важливо
- Не публікуй BOT_TOKEN і не надсилай його нікому.
- `DEV_MODE=1` призначений лише для локального тесту. Перед публічним запуском обов'язково постав `DEV_MODE=0`.
- Для простого прототипу використано SQLite. Для великої кількості гравців краще перейти на PostgreSQL.
- `aiogram` у залежностях — для наступного кроку, коли додамо команди бота та кнопку запуску Mini App. Сам Mini App зараз обслуговує FastAPI.
