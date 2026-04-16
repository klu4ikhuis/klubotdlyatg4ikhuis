import asyncio
import json
import requests
from urllib.parse import urlparse, parse_qs

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = "8501770642:AAGvoh1PAte0-drt2ht33KXVdoLGByniEJw"
CHAT_ID = 1208590938

bot = Bot(token=TOKEN)
dp = Dispatcher()

DB_FILE = "db.json"


# ---------- DB ----------
def load_db():
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"filters": [], "enabled": True}


def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


def get_next_id(db):
    used = sorted([f["id"] for f in db["filters"]])
    expected = 1
    for i in used:
        if i != expected:
            return expected
        expected += 1
    return expected


# ---------- PRICE ----------
def format_price(price):
    try:
        price = int(price)
    except:
        return "Цена не указана"

    if price == 0:
        return "🆓 БЕСПЛАТНО"

    return f"💰 {price // 100} BYN"


# ---------- ADD ----------
@dp.message(Command("add"))
async def add_filter(message: types.Message):
    url = message.text.replace("/add", "").strip()

    if not url or len(url) < 10:
        await message.answer("❌ Пустая ссылка")
        return

    if "kufar.by" not in url:
        await message.answer("❌ Это не Kufar")
        return

    db = load_db()

    for f in db["filters"]:
        if f["url"] == url:
            await message.answer(f"⚠️ Уже есть (ID {f['id']})")
            return

    fid = get_next_id(db)

    db["filters"].append({
        "id": fid,
        "url": url,
        "seen": [],
        "active": True
    })

    save_db(db)

    await message.answer(f"✅ Добавлено! ID: {fid}")


# ---------- LIST ----------
@dp.message(Command("list"))
async def list_filters(message: types.Message):
    db = load_db()

    if not db["filters"]:
        await message.answer("📭 Пусто")
        return

    text = "📋 Фильтры:\n\n"

    for f in db["filters"]:
        status = "🟢 ON" if f.get("active", True) else "🔴 OFF"
        text += f"ID {f['id']} [{status}]\n{f['url']}\n\n"

    await message.answer(text)


# ---------- DELETE ----------
@dp.message(Command("del"))
async def delete_filter(message: types.Message):
    try:
        fid = int(message.text.replace("/del", "").strip())
    except:
        await message.answer("❌ /del 1")
        return

    db = load_db()
    db["filters"] = [f for f in db["filters"] if f["id"] != fid]
    save_db(db)

    await message.answer(f"🗑 Удалён ID {fid}")


# ---------- PAUSE ----------
@dp.message(Command("pause"))
async def pause_filter(message: types.Message):
    try:
        fid = int(message.text.replace("/pause", "").strip())
    except:
        await message.answer("❌ /pause 1")
        return

    db = load_db()

    for f in db["filters"]:
        if f["id"] == fid:
            f["active"] = False
            save_db(db)
            await message.answer(f"⏸ Фильтр {fid} остановлен")
            return

    await message.answer("❌ Не найден")


# ---------- RESUME ----------
@dp.message(Command("resume"))
async def resume_filter(message: types.Message):
    try:
        fid = int(message.text.replace("/resume", "").strip())
    except:
        await message.answer("❌ /resume 1")
        return

    db = load_db()

    for f in db["filters"]:
        if f["id"] == fid:
            f["active"] = True
            save_db(db)
            await message.answer(f"▶️ Фильтр {fid} включён")
            return

    await message.answer("❌ Не найден")


# ---------- ON/OFF ----------
@dp.message(Command("off"))
async def off(message: types.Message):
    db = load_db()
    db["enabled"] = False
    save_db(db)
    await message.answer("🔴 Бот выключен")


@dp.message(Command("on"))
async def on(message: types.Message):
    db = load_db()
    db["enabled"] = True
    save_db(db)
    await message.answer("🟢 Бот включён")


# ---------- KUFAR ----------
def get_ads(url):
    API = "https://api.kufar.by/search-api/v2/search/rendered-paginated"

    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    query = params.get("query", [""])[0]

    r = requests.get(API, params={"query": query, "size": 30})

    try:
        data = r.json()
    except:
        return []

    ads = []

    for ad in data.get("ads", []):
        images = ad.get("images") or []

        photos = []
        for img in images[:3]:  # максимум 3 фото
            if isinstance(img, dict) and "path" in img:
                photos.append("https://rms.kufar.by/v1/gallery/" + img["path"])

        ads.append({
            "id": ad.get("ad_id"),
            "title": ad.get("subject", "Без названия"),
            "price": ad.get("price_byn", 0),
            "link": f"https://www.kufar.by/item/{ad.get('ad_id')}",
            "photos": photos
        })

    return ads


# ---------- CHECKER ----------
async def checker():
    while True:
        try:
            db = load_db()

            if not db.get("enabled", True):
                await asyncio.sleep(5)
                continue

            for f in db["filters"]:
                if not f.get("active", True):
                    continue

                ads = get_ads(f["url"])

                for ad in ads:
                    if ad["id"] not in f["seen"]:
                        f["seen"].append(ad["id"])

                        text = f"🆕 <b>{ad['title']}</b>\n{format_price(ad['price'])}"

                        keyboard = InlineKeyboardMarkup(inline_keyboard=[
                            [InlineKeyboardButton(text="🔗 Открыть", url=ad["link"])]
                        ])

                        if ad["photos"]:
                            try:
                                media = [types.InputMediaPhoto(media=p) for p in ad["photos"]]
                                media[0].caption = text
                                media[0].parse_mode = "HTML"

                                await bot.send_media_group(CHAT_ID, media)
                                await bot.send_message(CHAT_ID, "👇 Ссылка", reply_markup=keyboard)
                            except:
                                await bot.send_message(CHAT_ID, text + f"\n🔗 {ad['link']}", parse_mode="HTML")
                        else:
                            await bot.send_message(
                                CHAT_ID,
                                text + f"\n🔗 {ad['link']}",
                                parse_mode="HTML",
                                reply_markup=keyboard
                            )

            save_db(db)
            await asyncio.sleep(60)

        except Exception as e:
            print("ERROR:", e)
            await asyncio.sleep(5)


# ---------- START ----------
async def main():
    asyncio.create_task(checker())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())