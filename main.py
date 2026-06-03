import asyncio
import logging
import random
import os
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, PreCheckoutQuery, LabeledPrice, 
    InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiohttp import web

# ==========================================
# ⚙️ НАСТРОЙКИ БОТА 
# ==========================================
TOKEN = "8720986277:AAG1A5Hrw-Zwn1iLdLBjtjj38LsQlmfTXTQ"
ADMIN_ID = 6822342929  # Твой Telegram ID для отчетов

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

# Сессии: user_id -> {"has_failed": bool}
active_sessions = {}
# База данных скидок (True — у юзера скидка 50%, False/None — платит 100)
user_discounts = {}  

# 🎭 СПИСОК ЛИЧНОСТЕЙ ДЛЯ ПСИХОЛОГИЧЕСКОГО ОБМАНА
FAKE_SENDERS = [
    {"name": "❤️ Мама", "msg": "Ты где? Позвони мне срочно, тут такое случилось!!"},
    {"name": "🕵️ Шерлок Холмс", "msg": "Элементарно, мой друг. Нам открылись новые улики, срочно зайди."},
    {"name": "🎮 Мистик", "msg": "Бро, заходи в дискорд быстрее, лобби уже заполнено, тебя одного ждем!"},
    {"name": "🍕 Доставка Еды", "msg": "Курьер прибыл по вашему адресу. Пожалуйста, откройте для подтверждения."},
    {"name": "💼 Босс / Начальник", "msg": "Срочно ответь на это сообщение! Горит годовой отчет!"},
    {"name": "💎 Telegram Security", "msg": "Обнаружена подозрительная попытка входа. Подтвердите, что это вы."},
    {"name": "⚡️ Напарник", "msg": "Всё пропало! Зайди в сеть, план полностью меняется, нас раскрыли!"}
]

# ==========================================
# ⌨️ КЛАВИАТУРЫ И КАПКАНЫ
# ==========================================
def get_start_keyboard(user_id: int):
    # Динамическая кнопка в зависимости от прошлых успехов [▲]
    if user_discounts.get(user_id) == True:
        text = "🎟 Войти со скидкой 50% (За 50 ⭐️)"
    else:
        text = "🔋 Начать Детокс (100 Stars)"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, callback_data="pay_deposit")]])

def get_trap_keyboard(sender_name):
    invisible_space = " " * 35  
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{invisible_space}Читать сообщение{invisible_space}", callback_data="failed_trap")],
        [InlineKeyboardButton(text=f"↩️ Быстрый ответ для {sender_name}", callback_data="failed_trap")]
    ])

# ==========================================
# 🤖 ЛОГИКА ОБРАБОТКИ КОМАНД И ПЛАТЕЖЕЙ
# ==========================================
@router.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    await message.answer(
        "⏳ **Добро пожаловать в TgNoBot!**\n\n"
        "Правила жесткой дисциплины:\n"
        "1. Ты вносишь залог **100 Stars** (если победил в прошлый раз — вход со скидкой 50% за **50 Stars**!) [▲].\n"
        "2. Твоя задача — **НЕ трогать телефон строго 2 часа**.\n"
        "3. Бот пришлет проверку. Если ты сорвешься и возьмешь телефон — в следующий раз скидки не будет, вход снова 100 Stars! [▲]\n"
        "4. Выдержишь честно до конца — сохранишь и закрепишь свою скидку 50% на будущее! [▲]",
        reply_markup=get_start_keyboard(user_id)
    )

@router.callback_query(F.data == "pay_deposit")
async def send_invoice(callback: CallbackQuery):
    user_id = callback.from_user.id
    
    # Считаем цену: если заслужил победой — 50, если новичок или сорвался — 100 [▲]
    if user_discounts.get(user_id) == True:
        stars = 50
        desc = "Награда за прошлую победу! Марафон всего за 50 Stars."
    else:
        stars = 100
        desc = "Полный залог 100 Stars за режим тишины на 2 часа."

    await callback.message.answer_invoice(
        title="Залог в TgNoBot", description=desc,
        prices=[LabeledPrice(label="Залог", amount=stars)],
        provider_token="", payload="detox_deposit", currency="XTR"
    )
    await callback.answer()

@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: Message):
    user_id = message.from_user.id
    
    await message.answer("🔒 **Режим TgNoBot активирован!**\n\nТаймер запущен на 2 часа. Полная тишина. Убери телефон и не открывай фейковые уведомления!")
    
    # Запускаем фоновый таймер
    asyncio.create_task(run_detox_challenge_timer(user_id))

# ==========================================
# ⏳ ТАЙМЕР НА 2 ЧАСА (БЕЗ РЕФАНДОВ)
# ==========================================
async def run_detox_challenge_timer(user_id: int):
    # Создаем сессию в памяти, изначально статус не проиграл
    active_sessions[user_id] = {"has_failed": False}
    
    # Ждем случайное время для отправки фейкового капкана
    await asyncio.sleep(random.randint(20 * 60, 40 * 60))
    
    fake_person = random.choice(FAKE_SENDERS)
    sender_name = fake_person["name"]
    fake_text = fake_person["msg"]
    
    trap_msg = await bot.send_message(
        chat_id=user_id,
        text=f"📱 **Системное уведомление**\n━━━━━━━━━━\n💬 **{sender_name}**: *\"{fake_text}\"*\n━━━━━━━━━━\n👇 Нажмите для перехода к диалогу:",
        reply_markup=get_trap_keyboard(sender_name),
        parse_mode="Markdown"
    )
    
    # Кнопка висит 60 секунд, затем бесшумно исчезает
    await asyncio.sleep(60)
    try:
        await bot.delete_message(user_id, trap_msg.message_id)
    except:
        pass
        
    # Дожидаемся окончания полных 2 часов (оставшиеся 80 минут)
    await asyncio.sleep(80 * 60) 
    
    session = active_sessions.get(user_id)
    if not session:
        return

    # Никаких рефандов! Все деньги уже на балансе твоего бота. Распределяем только скидки [▲]
    if session["has_failed"] == False:
        # 🏆 ПОБЕДА: ЮЗЕР НЕ СОРВАЛСЯ
        user_discounts[user_id] = True  # Награждаем/сохраняем скидку 50% на следующий раз! [▲]
        await bot.send_message(
            user_id, 
            "🏆 **Время истекло! ПОЛНАЯ ПОБЕДА!**\n\nТы честно не трогал телефон 2 часа. Твой залог переходит в фонд проекта, но ты заслужил **скидку 50% на следующий марафон**! [▲]\n\nЖми кнопку ниже, чтобы запустить следующий круг всего за 50 Stars!",
            reply_markup=get_start_keyboard(user_id)
        )
        try:
            await bot.send_message(ADMIN_ID, f"💰 **Таймер завершен!** Юзер {user_id} победил. Его взнос навсегда остался у нас, а ему выдана скидка 50% [▲].")
        except:
            pass
            
    else:
        # ❌ ЮЗЕР СОРВАЛСЯ И КЛИКНУЛ ПО ЭКРАНУ
        user_discounts[user_id] = False  # Аннулируем скидку! В следующий раз платит 100 [▲]
        await bot.send_message(
            user_id,
            "❌ **Таймер завершен. Но ты СОРВАЛСЯ посреди марафона!**\n\n"
            "Ты взял телефон раньше времени и попался на фейковый пуш. Твой залог сгорел, а твоя скидка 50% аннулирована! [▲]\n\nВ следующий раз тебе придется платить полную стоимость — 100 Stars.",
            reply_markup=get_start_keyboard(user_id)
        )
        try:
            await bot.send_message(ADMIN_ID, f"🔥 **100% ЧИСТАЯ ПРИБЫЛЬ!** Юзер {user_id} сорвался. Скидка сброшена, в следующий раз он снова принесет нам 100 Stars! [▲]")
        except:
            pass

    active_sessions.pop(user_id, None)

# 🤫 ТИХИЙ КАПКАН (ЮЗЕР ДУМАЕТ, ЧТО ВСЁ ОК ДО САМОГО КОНЦА)
@router.callback_query(F.data == "failed_trap")
async def process_failed_trap(callback: CallbackQuery):
    user_id = callback.from_user.id
    session = active_sessions.get(user_id)
    if session:
        session["has_failed"] = True
    await callback.answer("Загрузка сообщения...", show_alert=False)

# ==========================================
# 🕸 ВЕБ-СЕРВЕР ДЛЯ АНТИ-ЗАСЫПАНИЯ (PING)
# ==========================================
async def handle_ping_request(request):
    return web.Response(text="TgNoBot активен!", content_type='text/html')

async def start_web_server():
    app = web.Application()
    app.router.add_get('/', handle_ping_request)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    await web.TCPSite(runner, '0.0.0.0', port).start()

async def main():
    dp.include_router(router)
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
