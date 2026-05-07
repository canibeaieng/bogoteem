import json
import logging
import os
from datetime import time
import httpx
import pytz
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
from telegram.request import HTTPXRequest


class DirectHTTPXRequest(HTTPXRequest):
    """HTTPXRequest без системного прокси."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = httpx.AsyncClient(
            timeout=None,
            trust_env=False,
        )

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
SCHEDULES_FILE = "schedules.json"
TZ = pytz.timezone("Europe/Moscow")
WAITING_TIME = 1

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ---------- Кнопки навигации ----------

def main_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("⏰ Установить время", callback_data="phrase"),
            InlineKeyboardButton("❌ Отключить", callback_data="cancel"),
        ],
        [
            InlineKeyboardButton("📋 Помощь", callback_data="help"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


# ---------- Хранилище расписаний ----------

def load_schedules() -> dict:
    if os.path.exists(SCHEDULES_FILE):
        with open(SCHEDULES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_schedules(schedules: dict) -> None:
    with open(SCHEDULES_FILE, "w", encoding="utf-8") as f:
        json.dump(schedules, f, ensure_ascii=False, indent=2)


def add_schedule(chat_id: int, hour: int, minute: int) -> None:
    schedules = load_schedules()
    schedules[str(chat_id)] = {"hour": hour, "minute": minute}
    save_schedules(schedules)


def remove_schedule(chat_id: int) -> None:
    schedules = load_schedules()
    schedules.pop(str(chat_id), None)
    save_schedules(schedules)


# ---------- Задание ----------

async def _send_phrase(context: ContextTypes.DEFAULT_TYPE) -> None:
    await context.bot.send_message(
        chat_id=context.job.chat_id,
        text="ты красавчик! 💪✨"
    )


def _schedule_job(app: Application, chat_id: int, hour: int, minute: int) -> None:
    current_jobs = app.job_queue.get_jobs_by_name(str(chat_id))
    for job in current_jobs:
        job.schedule_removal()
    app.job_queue.run_daily(
        _send_phrase,
        time=time(hour=hour, minute=minute, tzinfo=TZ),
        chat_id=chat_id,
        name=str(chat_id),
    )


# ---------- Команды ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    await update.message.reply_html(
        f"Привет, {user.mention_html()}! 👋\n"
        "Я бот-салам. Напиши /help чтобы узнать что я умею.",
        reply_markup=main_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "📋 <b>Команды:</b>\n"
        "/start — Запустить бота\n"
        "/help — Помощь\n"
        "/phrase — Установить ежедневное сообщение\n"
        "/cancel — Отключить ежедневное сообщение\n\n"
        "Или просто напиши любой текст — я отвечу! 😊"
    )
    if update.message:
        await update.message.reply_html(text, reply_markup=main_keyboard())
    else:
        await update.callback_query.message.reply_html(text, reply_markup=main_keyboard())


async def phrase(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = "⏰ В какое время присылать сообщение мой красавчик?"
    if update.message:
        await update.message.reply_text(text)
    else:
        await update.callback_query.message.reply_text(text)
    return WAITING_TIME


async def phrase_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    chat_id = update.effective_chat.id
    text = update.message.text.strip()
    try:
        hour, minute = map(int, text.split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "❌ Неверный формат. Введи время как ЧЧ:ММ, например: 08:30"
        )
        return WAITING_TIME
    _schedule_job(context.application, chat_id, hour, minute)
    add_schedule(chat_id, hour, minute)
    await update.message.reply_text(
        f"✅ Готово! Каждый день в {hour:02d}:{minute:02d} буду писать тебе 😊\n"
        "Даже если бот перезапустится — расписание сохранится.",
        reply_markup=main_keyboard(),
    )
    return ConversationHandler.END


async def phrase_cancel_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Ок, отменено.", reply_markup=main_keyboard())
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    if jobs:
        for job in jobs:
            job.schedule_removal()
        remove_schedule(chat_id)
        msg = "❌ Ежедневное сообщение отключено."
    else:
        msg = "У тебя не было установленного расписания."
    if update.message:
        await update.message.reply_text(msg, reply_markup=main_keyboard())
    else:
        await update.callback_query.message.reply_text(msg, reply_markup=main_keyboard())



async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text
    await update.message.reply_text(f"Ты написал: {user_text}", reply_markup=main_keyboard())


# ---------- Обработчик кнопок ----------

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data
    if data == "help":
        await help_command(update, context)
    elif data == "cancel":
        await cancel(update, context)


# ---------- Запуск ----------

async def post_init(app: Application) -> None:
    schedules = load_schedules()
    for chat_id_str, data in schedules.items():
        _schedule_job(app, int(chat_id_str), data["hour"], data["minute"])
        logger.info("Восстановлено расписание для чата %s в %02d:%02d", chat_id_str, data["hour"], data["minute"])


def main() -> None:
    if not TOKEN:
        raise ValueError("BOT_TOKEN не найден в файле .env!")
    request = HTTPXRequest(
        proxy="http://127.0.0.1:10809",
        connect_timeout=60.0,
        read_timeout=60.0,
        write_timeout=60.0,
        pool_timeout=60.0,
    )
    app = (
        Application.builder()
        .token(TOKEN)
        .request(request)
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(ConversationHandler(
        entry_points=[
            CommandHandler("phrase", phrase),
            CallbackQueryHandler(phrase, pattern="^phrase$"),
        ],
        states={
            WAITING_TIME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, phrase_time),
            ],
        },
        fallbacks=[CommandHandler("cancel", phrase_cancel_dialog)],
        per_message=False,
    ))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    logger.info("Бот запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
