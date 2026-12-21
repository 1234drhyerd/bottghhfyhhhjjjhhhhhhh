import os
import json
import asyncio
import logging
from aiohttp import web, ClientSession
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN      = os.getenv("BOT_TOKEN")
API_KEY        = os.getenv("API_KEY")
API_BASE       = os.getenv("API_BASE_URL", "https://api.cheapai.io/v1")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "VANYSE3TOPORa@!")
CHANNEL_ID     = os.getenv("CHANNEL_ID", "@etehodrop")
CHANNEL_URL    = os.getenv("CHANNEL_URL", "https://t.me/etehodrop")
IMAGE_MODEL    = os.getenv("IMAGE_MODEL", "flux-schnell")
MODELS = [m.strip() for m in os.getenv(
    "MODELS",
    "gpt-6.3-astra,gpt-4o,gpt-4o-mini,claude-3-5-sonnet,claude-3-5-haiku,gemini-2.0-flash"
).split(",") if m.strip()]
PORT = int(os.getenv("PORT", "8080"))

bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher(storage=MemoryStorage())

USERS_FILE = "users.json"
LANGS_FILE = "user_langs.json"

def load_set(path):
    try:
        return set(json.load(open(path)))
    except Exception:
        return set()

def load_dict(path):
    try:
        return json.load(open(path))
    except Exception:
        return {}

def save(path, obj):
    try:
        json.dump(obj, open(path, "w"))
    except Exception as e:
        logging.warning(f"save {path}: {e}")

users = load_set(USERS_FILE)
user_models    = {}
user_histories = {}
user_langs     = load_dict(LANGS_FILE)

# Языки: сначала русский и английский, потом остальные
LANGUAGES = [
    ("🇷🇺 Русский",    "ru"),
    ("🇬🇧 English",    "en"),
    ("🇪🇸 Español",    "es"),
    ("🇫🇷 Français",   "fr"),
    ("🇩🇪 Deutsch",    "de"),
    ("🇮🇹 Italiano",   "it"),
    ("🇵🇹 Português",  "pt"),
    ("🇨🇳 中文",        "zh"),
    ("🇯🇵 日本語",       "ja"),
    ("🇰🇷 한국어",       "ko"),
    ("🇸🇦 العربية",      "ar"),
    ("🇹🇷 Türkçe",     "tr"),
    ("🇵🇱 Polski",     "pl"),
    ("🇳🇱 Nederlands", "nl"),
    ("🇸🇪 Svenska",    "sv"),
    ("🇺🇦 Українська", "uk"),
    ("🇮🇳 हिन्दी",        "hi"),
    ("🇮🇩 Bahasa",     "id"),
    ("🇬🇷 Ελληνικά",    "el"),
    ("🇨🇿 Čeština",    "cs"),
    ("🇮🇱 עברית",       "he"),
    ("🇻🇳 Tiếng Việt", "vi"),
    ("🇹🇭 ไทย",         "th"),
    ("🇮🇷 فارسی",       "fa"),
]

class AdminStates(StatesGroup):
    waiting_password  = State()
    waiting_broadcast = State()

class UserStates(StatesGroup):
    waiting_custom_lang = State()

def sub_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на канал", url=CHANNEL_URL)],
        [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")],
    ])

def models_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=m, callback_data=f"model:{m}")] for m in MODELS
    ])

def langs_keyboard():
    rows = []
    for i in range(0, len(LANGUAGES), 2):
        row = []
        for label, code in LANGUAGES[i:i+2]:
            row.append(InlineKeyboardButton(text=label, callback_data=f"lang:{code}"))
        rows.append(row)
    rows.append([InlineKeyboardButton(text="🌍 Другой язык / Other", callback_data="lang:custom")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def check_sub(user_id: int) -> bool:
    try:
        m = await bot.get_chat_member(CHANNEL_ID, user_id)
        return m.status in ("member", "administrator", "creator")
    except Exception as e:
        logging.warning(f"check_sub: {e}")
        return False

async def ensure_subscribed(event):
    if await check_sub(event.from_user.id):
        return True
    text = (f"❗ Для работы бота подпишитесь на канал:\n{CHANNEL_URL}\n\n"
            f"После подписки нажмите «Проверить подписку».")
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text, reply_markup=sub_keyboard())
        await event.answer()
    else:
        await event.answer(text, reply_markup=sub_keyboard())
    return False

def record_user(uid: int):
    if uid not in users:
        users.add(uid)
        save(USERS_FILE, list(users))

def set_user_lang(uid: int, lang: str):
    user_langs[str(uid)] = lang
    save(LANGS_FILE, user_langs)

def get_user_lang(uid: int) -> str:
    return user_langs.get(str(uid), "ru")

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    record_user(message.from_user.id)
    if not await ensure_subscribed(message):
        return
    await message.answer("🌍 Выберите язык / Choose your language:",
                         reply_markup=langs_keyboard())

@dp.message(Command("language"))
async def cmd_language(message: types.Message):
    record_user(message.from_user.id)
    if not await ensure_subscribed(message):
        return
    await message.answer("🌍 Выберите язык / Choose your language:",
                         reply_markup=langs_keyboard())

@dp.callback_query(F.data.startswith("lang:"))
async def cb_lang(call: types.CallbackQuery, state: FSMContext):
    code = call.data.split(":", 1)[1]
    if code == "custom":
        await state.set_state(UserStates.waiting_custom_lang)
        await call.message.edit_text(
            "🌍 Напишите название языка (например: Swahili, Қазақша, বাংলা)."
        )
        await call.answer()
        return
    set_user_lang(call.from_user.id, code)
    await call.message.edit_text(
        f"✅ Язык: {code}\n\nВыберите модель ИИ:",
        reply_markup=models_keyboard()
    )
    await call.answer()

@dp.message(UserStates.waiting_custom_lang)
async def custom_lang(message: types.Message, state: FSMContext):
    lang = (message.text or "").strip()[:64]
    if not lang:
        await message.answer("Введите название языка текстом.")
        return
    set_user_lang(message.from_user.id, lang)
    await state.clear()
    await message.answer(
        f"✅ Язык: {lang}\n\nВыберите модель ИИ:",
        reply_markup=models_keyboard()
    )

@dp.message(Command("models"))
async def cmd_models(message: types.Message):
    record_user(message.from_user.id)
    if not await ensure_subscribed(message):
        return
    await message.answer("Выберите модель:", reply_markup=models_keyboard())

@dp.message(Command("image"))
async def cmd_image(message: types.Message):
    record_user(message.from_user.id)
    if not await ensure_subscribed(message):
        return
    prompt = (message.text or "")[len("/image"):].strip()
    if not prompt:
        await message.answer("Использование: /image <описание>")
        return
    await message.answer("🎨 Генерирую изображение...")
    try:
        url = await call_image(prompt)
        await bot.send_photo(message.chat.id, url)
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.answer("✅ Подписка подтверждена")
        await call.message.edit_text(
            "🌍 Выберите язык / Choose your language:",
            reply_markup=langs_keyboard()
        )
    else:
        await call.answer("❌ Вы ещё не подписаны", show_alert=True)

@dp.callback_query(F.data.startswith("model:"))
async def cb_model(call: types.CallbackQuery):
    if not await ensure_subscribed(call):
        return
    model = call.data.split(":", 1)[1]
    user_models[call.from_user.id] = model
    lang = get_user_lang(call.from_user.id)
    await call.message.edit_text(
        f"✅ Модель: {model}\n🌍 Язык: {lang}\n\n"
        f"Пишите сообщение. Для картинки: /image <промпт>"
    )
    await call.answer()

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    await state.set_state(AdminStates.waiting_password)
    await message.answer("🔐 Введите пароль:")

@dp.message(AdminStates.waiting_password)
async def admin_password(message: types.Message, state: FSMContext):
    if (message.text or "") == ADMIN_PASSWORD:
        await state.clear()
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Рассылка", callback_data="admin:broadcast")],
            [InlineKeyboardButton(text="👥 Пользователей", callback_data="admin:count")],
        ])
        await message.answer("🛠 Админ-панель:", reply_markup=kb)
    else:
        await state.clear()
        await message.answer("❌ Неверный пароль.")

@dp.callback_query(F.data == "admin:count")
async def admin_count(call: types.CallbackQuery):
    await call.answer()
    await call.message.answer(f"👥 Пользователей: {len(users)}")

@dp.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_start(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    await state.set_state(AdminStates.waiting_broadcast)
    await call.message.answer(
        "📢 Отправьте сообщение (текст/фото/видео) для рассылки. /cancel — отмена."
    )

@dp.message(AdminStates.waiting_broadcast, Command("cancel"))
async def admin_broadcast_cancel(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Отменено.")

@dp.message(AdminStates.waiting_broadcast)
async def admin_broadcast_send(message: types.Message, state: FSMContext):
    await state.clear()
    ok = fail = 0
    for uid in list(users):
        try:
            await bot.copy_message(
                chat_id=uid,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )
            ok += 1
            await asyncio.sleep(0.05)
        except Exception:
            fail += 1
    await message.answer(f"✅ Отправлено: {ok}\n❌ Не доставлено: {fail}")

@dp.message(F.text & ~F.text.startswith("/"))
async def chat(message: types.Message):
    record_user(message.from_user.id)
    if not await ensure_subscribed(message):
        return
    model = user_models.get(message.from_user.id)
    if not model:
        await message.answer("Сначала выберите модель:", reply_markup=models_keyboard())
        return
    lang = get_user_lang(message.from_user.id)
    await message.answer("🤔 Думаю...")
    try:
        history = user_histories.setdefault(message.from_user.id, [])
        history.append({"role": "user", "content": message.text})
        history = history[-20:]
        user_histories[message.from_user.id] = history
        reply = await call_ai(model, history, lang)
        history.append({"role": "assistant", "content": reply})
        await send_ai_reply(message.chat.id, reply)
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

async def call_ai(model: str, messages: list, lang: str = "ru") -> str:
    sys_prompt = (f"Answer in language code: {lang}. "
                  f"If the user writes in another language, use that language.")
    full = [{"role": "system", "content": sys_prompt}] + messages
    async with ClientSession() as s:
        async with s.post(
            f"{API_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={"model": model, "messages": full, "temperature": 0.7, "max_tokens": 4096},
            timeout=120
        ) as r:
            data = await r.json()
            if "choices" not in data or not data["choices"]:
                raise Exception((data.get("error") or {}).get("message", str(data)[:200]))
            return data["choices"][0]["message"]["content"]

async def call_image(prompt: str) -> str:
    async with ClientSession() as s:
        async with s.post(
            f"{API_BASE}/images/generations",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={"model": IMAGE_MODEL, "prompt": prompt, "n": 1, "size": "1024x1024"},
            timeout=180
        ) as r:
            data = await r.json()
            if "data" in data and data["data"]:
                return data["data"][0]["url"]
            if "url" in data:
                return data["url"]
            raise Exception((data.get("error") or {}).get("message", str(data)[:200]))

def looks_like_code(text: str) -> bool:
    return "```" in text

async def send_ai_reply(chat_id: int, text: str):
    if looks_like_code(text) or len(text) > 1500:
        ext = "py" if "```python" in text else "txt"
        f = BufferedInputFile(text.encode("utf-8"), filename=f"ai_response.{ext}")
        await bot.send_document(chat_id, f, caption="📄 Ответ ИИ")
    else:
        await bot.send_message(chat_id, text)

async def health(request):
    return web.Response(text="OK")

async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info(f"Web server on :{PORT}")

async def main():
    await start_web()
    await dp.start_polling(bot, drop_pending_updates=True)

if __name__ == "__main__":
    asyncio.run(main())