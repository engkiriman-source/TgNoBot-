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
# ⚙️ НАСТРОЙКИ БОТА (БЕЗ ПРОКСИ ДЛЯ RENDER)
# ==========================================
TOKEN = "8720986277:AAG1A5Hrw-Zwn1iLdLBjtjj38LsQlmfTXTQ"
ADMIN_ID = 6822342929  # Твой Telegram ID для отчетов

logging.basicConfig(level=logging.INFO)

# Для Render прокси-сервер больше НЕ НУЖЕН — здесь свободный интернет
bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

active_checks = {}


# ==========================================
# ⌨️ КЛАВИАТУРЫ
# ==========================================
def get_start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔋 Начать Детокс (100 Stars)", callback_data="pay_deposit")]
    ])


def get_trap_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📱 Ой, я взял телефон (Сдаться)", callback_data="failed_trap")]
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
        "3. В случайный момент бот пришлет проверку. Если ты сидишь в телефоне и кликнешь по кнопке в течение минуты — ты проиграл! 50 Stars уйдут админу.\n"
        "4. Если ты честно оставил телефон и пропустил проверку — через 2 часа залог 100 Stars вернется полностью!",
        reply_markup=get_start_keyboard()
    )


@router.callback_query(F.data == "pay_deposit")
async def send_invoice(callback: CallbackQuery):
    await callback.message.answer_invoice(
        title="Залог (чтобы ты не вздумал брать телефон)",
        description="2 часа полной тишины. Отложи телефон.",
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
        "🔒 **Режим активирован!**\n\n"
        "Таймер запущен на 2 часа. Положи телефон и иди заниматься делами.\n"
        "Помни: если придет пуш и ты нажмешь на него — ставка сгорит!"
    )
    asyncio.create_task(run_detox_challenge(user_id, charge_id))


async def run_detox_challenge(user_id: int, charge_id: str):
    # Случайная проверка в интервале от 20 до 80 минут
    random_wait = random.randint(20 * 60, 80 * 60)
    await asyncio.sleep(random_wait)

    trap_msg = await bot.send_message(
        chat_id=user_id,
        text="⚠️ **ПРОВЕРКА НАШЛА ТЕБЯ!**\n\nТы заглянул в телефон! Если нажмешь кнопку ниже — залог сгорит.",
        reply_markup=get_trap_keyboard()
    )

    active_checks[user_id] = {"charge_id": charge_id, "status": "waiting"}
    await asyncio.sleep(60)

    check = active_checks.get(user_id)
    if check and check["status"] == "waiting":
        try:
            await bot.delete_message(user_id, trap_msg.message_id)
            await bot.refund_star_payment(user_id=user_id, telegram_payment_charge_id=charge_id)
            await bot.send_message(user_id,
                                   "🏆 **Победа! Ты проигнорировал телефон.**\n\nВсе 100 Stars успешно возвращены на твой баланс!")
        except Exception as e:
            logging.error(f"Ошибка рефанда: {e}")
        active_checks.pop(user_id, None)


@router.callback_query(F.data == "failed_trap")
async def process_failed_trap(callback: CallbackQuery):
    user_id = callback.from_user.id
    check = active_checks.get(user_id)

    if not check:
        await callback.answer("Проверка уже завершена.")
        return

    check["status"] = "failed"
    await callback.message.edit_text(
        "❌ **Попался! Ты взял телефон в руки.**\n\n"
        "50 Stars уходят админу в качестве штрафа. Оставшиеся 50 Stars сохранены на твой внутренний баланс в боте."
    )

    try:
        await bot.send_message(ADMIN_ID, f"💸 **Юзер {user_id} попался в капкан!** Твоя чистая доля: 50 Stars.")
    except Exception as e:
        logging.error(f"Не удалось отправить отчет админу: {e}")

    active_checks.pop(user_id, None)
    await callback.answer()


# ==========================================
# 🕸 ВЕБ-СЕРВЕР ДЛЯ АНТИ-ЗАСЫПАНИЯ (PING)
# ==========================================
async def handle_ping_request(request):
    return web.Response(text="Бот активен!", content_type='text/html')


async def start_web_server():
    app = web.Application()
    app.router.add_get('/', handle_ping_request)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logging.info(f"Встроенный веб-сервер запущен на порту {port}")


# ==========================================
# 🏁 ЗАПУСК ГЛАВНОГО СТРИМА
# ==========================================
async def main():
    dp.include_router(router)
    await start_web_server()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
