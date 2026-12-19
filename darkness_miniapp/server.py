import os, json, hmac, hashlib, sqlite3, time
from urllib.parse import parse_qsl
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB = "darkness.db"
app = FastAPI(title="DARKNESS RPG Mini App")
app.mount("/static", StaticFiles(directory="static"), name="static")

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY, username TEXT, name TEXT,
            gold INTEGER NOT NULL DEFAULT 685, level INTEGER NOT NULL DEFAULT 1,
            xp INTEGER NOT NULL DEFAULT 0, hp INTEGER NOT NULL DEFAULT 100,
            attack INTEGER NOT NULL DEFAULT 10, inventory TEXT NOT NULL DEFAULT '[]',
            equipped TEXT NOT NULL DEFAULT '{}'
        )""")

def verify_telegram_init_data(init_data: str):
    # Telegram Mini App signature validation. In local preview, set DEV_MODE=1.
    if os.getenv("DEV_MODE") == "1":
        try:
            data = dict(parse_qsl(init_data, keep_blank_values=True))
            user = json.loads(data.get("user", "{}"))
            return user
        except Exception:
            return {"id": 123456789, "first_name": "BIG TRALLEW"}
    if not BOT_TOKEN or not init_data:
        raise HTTPException(401, "Telegram authorization required")
    vals = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = vals.pop("hash", None)
    if not received_hash:
        raise HTTPException(401, "Missing Telegram signature")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(vals.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(401, "Invalid Telegram signature")
    auth_date = int(vals.get("auth_date", "0"))
    if time.time() - auth_date > 86400:
        raise HTTPException(401, "Telegram session expired")
    return json.loads(vals.get("user", "{}"))

def get_player(user):
    uid = int(user["id"])
    with connect() as c:
        p = c.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()
        if not p:
            name = user.get("first_name", "Мандрівник")
            c.execute("INSERT INTO players(user_id, username, name) VALUES(?,?,?)",
                      (uid, user.get("username", ""), name))
            p = c.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()
    return dict(p)

def save_player(p):
    with connect() as c:
        c.execute("""UPDATE players SET gold=?, level=?, xp=?, hp=?, attack=?, inventory=?, equipped=?
                     WHERE user_id=?""",
                  (p["gold"], p["level"], p["xp"], p["hp"], p["attack"],
                   p["inventory"], p["equipped"], p["user_id"]))

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def home():
    return FileResponse("static/index.html")

async def authorized(request: Request):
    data = await request.json()
    user = verify_telegram_init_data(data.get("initData", ""))
    return get_player(user)

@app.post("/api/state")
async def state(request: Request):
    p = await authorized(request)
    p["inventory"] = json.loads(p["inventory"])
    p["equipped"] = json.loads(p["equipped"])
    return p

@app.post("/api/open-case")
async def open_case(request: Request):
    p = await authorized(request)
    data = await request.json()
    case_id = data.get("case")
    cases = game_cases()
    if case_id not in cases:
        raise HTTPException(400, "Unknown case")
    case = cases[case_id]
    if p["gold"] < case["price"]:
        raise HTTPException(400, "Недостатньо золота!")
    item = __import__("random").choices(case["loot"], weights=case["weights"], k=1)[0]
    p["gold"] -= case["price"]
    inv = json.loads(p["inventory"])
    inv.append(item)
    p["inventory"] = json.dumps(inv, ensure_ascii=False)
    save_player(p)
    return {"player": {**p, "inventory": inv, "equipped": json.loads(p["equipped"])}, "item": item}

@app.post("/api/equip")
async def equip(request: Request):
    p = await authorized(request)
    data = await request.json()
    idx = int(data.get("index", -1))
    inv = json.loads(p["inventory"])
    if idx < 0 or idx >= len(inv):
        raise HTTPException(400, "Предмет не знайдено")
    item = inv[idx]
    if item["kind"] not in ("Зброя", "Броня"):
        raise HTTPException(400, "Цей предмет не можна екіпірувати")
    eq = json.loads(p["equipped"])
    eq[item["kind"]] = item
    p["equipped"] = json.dumps(eq, ensure_ascii=False)
    p["attack"] = 10 + (eq.get("Зброя") or {}).get("power", 0)
    save_player(p)
    return {"player": {**p, "inventory": inv, "equipped": eq}}

@app.post("/api/fight")
async def fight(request: Request):
    p = await authorized(request)
    import random
    enemies = [
        {"name":"Печерний гоблін","hp":32,"xp":18,"gold":22,"power":5},
        {"name":"Скелет-воїн","hp":48,"xp":28,"gold":35,"power":8},
        {"name":"Тіньовий вовк","hp":58,"xp":36,"gold":48,"power":10},
        {"name":"Проклятий лицар","hp":90,"xp":65,"gold":85,"power":14},
    ]
    e = random.choice(enemies)
    damage = max(1, p["attack"] + random.randint(-3, 5))
    retaliation = max(0, e["power"] - random.randint(0, 5))
    e["hp"] -= damage
    won = e["hp"] <= 0
    p["hp"] = min(100, p["hp"] - (0 if won else retaliation))
    if p["hp"] <= 0:
        p["hp"] = 50
        p["gold"] = max(0, p["gold"] - 10)
        result = f"Поразка! Тебе врятували, але ти втратив 10 золота. {e['name']} переміг."
    else:
        if won:
            p["xp"] += e["xp"]
            p["gold"] += e["gold"]
            result = f"Перемога! {e['name']} переможений. +{e['xp']} XP, +{e['gold']} золота."
            if p["xp"] >= p["level"] * 100:
                p["xp"] -= p["level"] * 100
                p["level"] += 1
                p["attack"] += 2
                p["hp"] = 100
                result += f" Новий рівень: {p['level']}!"
        else:
            result = f"{e['name']} витримав удар ({damage} шкоди) і відповів на {retaliation}."
    save_player(p)
    return {"player": {**p, "inventory": json.loads(p["inventory"]), "equipped": json.loads(p["equipped"])},
            "result": result, "enemy": e}

def game_cases():
    return {
      "wood":{"name":"Дерев'яний","price":50,"loot":[
        {"name":"Зламаний меч","kind":"Зброя","power":4,"rarity":"Звичайний"},
        {"name":"Шкіряні рукавиці","kind":"Броня","power":3,"rarity":"Звичайний"},
        {"name":"Ніж мандрівника","kind":"Зброя","power":8,"rarity":"Незвичайний"},
        {"name":"Амулет коріння","kind":"Артефакт","power":5,"rarity":"Рідкісний"},
        {"name":"Сокира лісового духа","kind":"Зброя","power":18,"rarity":"Епічний"},
        {"name":"Клинок прадавнього дерева","kind":"Зброя","power":35,"rarity":"Легендарний"}],
        "weights":[48,25,15,8,3,1]},
      "iron":{"name":"Залізний","price":120,"loot":[
        {"name":"Залізний меч","kind":"Зброя","power":12,"rarity":"Звичайний"},
        {"name":"Бойова булава","kind":"Зброя","power":14,"rarity":"Незвичайний"},
        {"name":"Залізний шолом","kind":"Броня","power":8,"rarity":"Незвичайний"},
        {"name":"Сокира ката","kind":"Зброя","power":20,"rarity":"Рідкісний"},
        {"name":"Щит чорної варти","kind":"Броня","power":18,"rarity":"Епічний"},
        {"name":"Крушитель фортеці","kind":"Зброя","power":38,"rarity":"Легендарний"}],
        "weights":[42,27,18,8,4,1]},
      "hunter":{"name":"Мисливський","price":250,"loot":[
        {"name":"Короткий лук","kind":"Зброя","power":14,"rarity":"Звичайний"},
        {"name":"Парні кинджали","kind":"Зброя","power":17,"rarity":"Незвичайний"},
        {"name":"Плащ слідопита","kind":"Броня","power":12,"rarity":"Незвичайний"},
        {"name":"Довгий лук вовка","kind":"Зброя","power":27,"rarity":"Рідкісний"},
        {"name":"Арбалет нічного дозору","kind":"Зброя","power":35,"rarity":"Епічний"},
        {"name":"Лук примарного короля","kind":"Зброя","power":55,"rarity":"Легендарний"}],
        "weights":[35,30,20,10,4,1]},
      "silver":{"name":"Срібний","price":450,"loot":[
        {"name":"Спис срібного лицаря","kind":"Зброя","power":24,"rarity":"Незвичайний"},
        {"name":"Срібний нагрудник","kind":"Броня","power":20,"rarity":"Незвичайний"},
        {"name":"Меч місячного сяйва","kind":"Зброя","power":36,"rarity":"Рідкісний"},
        {"name":"Щит паладина","kind":"Броня","power":32,"rarity":"Епічний"},
        {"name":"Клинок білого полум'я","kind":"Зброя","power":62,"rarity":"Легендарний"}],
        "weights":[32,28,22,13,5]},
      "curse":{"name":"Проклятий","price":1100,"loot":[
        {"name":"Коса могильника","kind":"Зброя","power":38,"rarity":"Рідкісний"},
        {"name":"Маска некроманта","kind":"Броня","power":35,"rarity":"Рідкісний"},
        {"name":"Посох темряви","kind":"Зброя","power":52,"rarity":"Епічний"},
        {"name":"Лати проклятого","kind":"Броня","power":48,"rarity":"Епічний"},
        {"name":"Пожирач душ","kind":"Зброя","power":85,"rarity":"Легендарний"}],
        "weights":[28,25,25,15,7]},
      "dragon":{"name":"Драконячий","price":1800,"loot":[
        {"name":"Луска дракона","kind":"Броня","power":45,"rarity":"Рідкісний"},
        {"name":"Ікло дракона","kind":"Зброя","power":58,"rarity":"Епічний"},
        {"name":"Драконячий щит","kind":"Броня","power":62,"rarity":"Епічний"},
        {"name":"Вогняний дворучник","kind":"Зброя","power":90,"rarity":"Легендарний"},
        {"name":"Серце дракона","kind":"Артефакт","power":100,"rarity":"Легендарний"}],
        "weights":[25,25,20,20,10]},
      "king":{"name":"Королівський","price":3500,"loot":[
        {"name":"Королівська корона","kind":"Броня","power":65,"rarity":"Епічний"},
        {"name":"Меч останнього короля","kind":"Зброя","power":100,"rarity":"Легендарний"},
        {"name":"Екскалібур пітьми","kind":"Зброя","power":125,"rarity":"Легендарний"},
        {"name":"Обладунок падшого монарха","kind":"Броня","power":110,"rarity":"Легендарний"},
        {"name":"Серце безодні","kind":"Артефакт","power":150,"rarity":"Легендарний"}],
        "weights":[20,30,25,15,10]}
    }

@app.get("/api/cases")
def cases():
    return {k: {"name":v["name"],"price":v["price"]} for k,v in game_cases().items()}
