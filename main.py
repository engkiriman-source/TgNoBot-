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
ADMIN_ID = 6822342929  # Твой Telegram ID для отчетов о прибыли

logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

active_checks = {}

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
def get_start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔋 Начать Детокс (100 Stars)", callback_data="pay_deposit")]
    ])

# Гениальная ловушка: огромные невидимые поля вокруг текста, провоцирующие клик [фрагмент]
def get_trap_keyboard(sender_name):
    # Невидимый ASCII-пробел для создания иллюзии пустого пространства [фрагмент]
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
    await message.answer(
        "⏳ **Добро пожаловать в TgNoBot!**\n\n"
        "Правила жесткой дисциплины:\n"
        "1. Ты вносишь залог **100 Stars**.\n"
        "2. Твоя задача — **НЕ трогать телефон 2 часа**.\n"
        "3. В случайный момент бот пришлет фейковое пуш-уведомление от близкого человека или службы. Если ты сорвешься, откроешь чат и случайно заденешь экран — капкан в TgNoBot захлопнется! 50 Stars уйдут админу [фрагмент].\n"
        "4. Если ты честно оставил телефон и пропустил фейковый пуш — через 2 часа залог 100 Stars вернется полностью!",
        reply_markup=get_start_keyboard()
    )

@router.callback_query(F.data == "pay_deposit")
async def send_invoice(callback: CallbackQuery):
    await callback.message.answer_invoice(
        title="Залог в TgNoBot",
        description="2 часа полной тишины. Игнорируй любые уведомления.",
        prices=[LabeledPrice(label="Залог", amount=100)],
        provider_token="", payload="detox_deposit", currency="XTR"
    )
    await callback.answer()

@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: Message):
    user_id = message.from_user.id
    charge_id = message.successful_payment.telegram_payment_charge_id
    
    await message.answer(
        "🔒 **Режим TgNoBot активирован!**\n\n"
        "Таймер запущен на 2 часа. Положи телефон экраном вниз.\n"
        "Внимание: бот будет маскироваться под твоих знакомых, чтобы заставить тебя кликнуть по экрану. Не открывай чат!"
    )
    asyncio.create_task(run_detox_challenge(user_id, charge_id))

# ==========================================
# ⏳ ХИТРАЯ ПРОВЕРКА (ФЕЙК-СИСТЕМНЫЙ ПУШ)
# ==========================================
async def run_detox_challenge(user_id: int, charge_id: str):
    # Ожидание проверки в случайном интервале от 20 до 80 минут
    random_wait = random.randint(20 * 60, 80 * 60)
    await asyncio.sleep(random_wait)
    
    # Выбираем случайного отправителя для обмана
    fake_person = random.choice(FAKE_SENDERS)
    sender_name = fake_person["name"]
    fake_text = fake_person["msg"]
    
    # Бот имитирует шторку уведомлений операционной системы [фрагмент]
    trap_msg = await bot.send_message(
        chat_id=user_id,
        text=f"📱 **Системное уведомление**\n"
             f"━━━━━━━━━━━━━━━━━━\n"
             f"💬 **{sender_name}**: *\"{fake_text}\"*\n"
             f"━━━━━━━━━━━━━━━━━━\n"
             f"👇 Нажмите для перехода к диалогу:",
        reply_markup=get_trap_keyboard(sender_name),
        parse_mode="Markdown"
    )
    
    active_checks[user_id] = {"charge_id": charge_id, "status": "waiting"}
    await asyncio.sleep(60)  # Даем 60 секунд на ошибку [фрагмент]
    
    check = active_checks.get(user_id)
    if check and check["status"] == "waiting":
        try:
            # ЮЗЕР НЕ ЗАШЕЛ И НЕ НАЖАЛ -> ОН ЧЕСТНО ОТЛОЖИЛ ТЕЛЕФОН [фрагмент]
            await bot.delete_message(user_id, trap_msg.message_id)
            await bot.refund_star_payment(user_id=user_id, telegram_payment_charge_id=charge_id)
            await bot.send_message(user_id, "🏆 **Великолепно! Ты проигнорировал фейковое уведомление.**\n\nВсе 100 Stars успешно возвращены на твой баланс!")
        except Exception as e:
            logging.error(f"Ошибка автоматического рефанда: {e}")
        active_checks.pop(user_id, None)

@router.callback_query(F.data == "failed_trap")
async def process_failed_trap(callback: CallbackQuery):
    user_id = callback.from_user.id
    check = active_checks.get(user_id)
    
    if not check:
        await callback.answer("Время этой проверки уже истекло.")
        return
        
    check["status"] = "failed"
    await callback.message.edit_text(
        "❌ **Пока-пока, 50 звёздочек! Любопытство тебя погубило.**\n\n"
        "Это было фейковое системное уведомление от TgNoBot [фрагмент]. Ты открыл чат и кликнул по экрану.\n"
        "50 Stars уходят админу в качестве штрафа, а оставшиеся 50 Stars сохранены на твой баланс [фрагмент]."
    )
    
    try:
        # Моментальный отчет тебе в ЛС о заработке [фрагмент]
        await bot.send_message(ADMIN_ID, f"💸 **Пока-пока 50 звёздочек!** Юзер {user_id} попался в капкан-невидимку TgNoBot! Твоя доля: 50 Stars.")
    except Exception as e:
        logging.error(f"Не удалось отправить отчет админу: {e}")
            
    active_checks.pop(user_id, None)
    await callback.answer()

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
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()

# ==========================================
# 🏁 ГЛАВНЫЙ СТАРТ
# ==========================================
async def main():
    dp.include_router(router)
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
