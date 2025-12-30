import logging
import random
import json
import os
import time
from pathlib import Path
import whisper
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)


BOT_TOKEN = "8171053042:AAHdJhQudp-8g1jcMa-SfuVGTl5n0WR7S6I"
HUNTERS_FILE = "hunters.json"
# Загружаем модель Whisper один раз при старте (модель "small" — баланс скорость/качество)
WHISPER_MODEL = whisper.load_model("small")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def load_hunters() -> dict:
    if not os.path.exists(HUNTERS_FILE):
        return {}
    try:
        with open(HUNTERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_hunters(data: dict) -> None:
    with open(HUNTERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def transcribe_voice(file_path: Path) -> str:
    """
    Распознаёт речь из файла с помощью Whisper и возвращает текст.
    Если что-то пошло не так — вернёт пустую строку.
    """
    try:
        result = WHISPER_MODEL.transcribe(str(file_path), language="ru")
        text = result.get("text", "").strip()
        logger.info(f"Whisper result for {file_path.name}: {text}")
        return text
    except Exception as e:
        logger.error(f"Ошибка распознавания Whisper: {e}")
        return ""


def get_rank(score: int) -> str:
    if score >= 91:
        return "💎 DIAMOND HUNTER"
    elif score >= 76:
        return "🥇 GOLD HUNTER"
    elif score >= 51:
        return "🥈 SILVER HUNTER"
    elif score >= 26:
        return "🥉 BRONZE HUNTER"
    return "🪨 STONE HUNTER"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (
        "🎮 Cum Deo Hunter (прототип v3)\n\n"
        "Теперь я сохраняю твой лучший результат и могу показывать TOP‑охотников.\n\n"
        "Команды:\n"
        "• /start — помощь\n"
        "• #CumDeoHunt или /hunt — получить/обновить ранг\n"
        "• /top — показать TOP‑10 охотников\n\n"
        f"Начнём, {user.first_name or user.username}? Напиши #CumDeoHunt."
    )
    await update.message.reply_text(text)


async def hunt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    username = user.username or user.first_name or "Hunter"
    user_id = str(user.id)

    hunters = load_hunters()
    prev_score = hunters.get(user_id, {}).get("score", 0)

    # Новый бросок
    score = random.randint(20, 100)
    # Сохраняем лучший результат
    best_score = max(prev_score, score)
    rank = get_rank(best_score)

    hunters[user_id] = {
        "username": username,
        "score": best_score,
    }
    save_hunters(hunters)

    response = (
        f"🎯 Cum Deo Hunt завершена!\n\n"
        f"👤 @{username}\n"
        f"📊 Теклый бросок: {score}/100\n"
        f"📈 Лучший результат: {best_score}/100\n"
        f"🏆 Текущий ранг: {rank}\n\n"
        f"🎁 Награда: +{score} Cum Deo Coins (пока условно)\n"
        "➡️ Квест: пригласи друга написать #CumDeoHunt."
    )

    await update.message.reply_text(response)


async def show_top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    hunters = load_hunters()
    if not hunters:
        await update.message.reply_text("Пока ещё нет ни одного охотника. Напиши #CumDeoHunt первым!")
        return

    # сортируем по очкам
    sorted_hunters = sorted(
        hunters.items(), key=lambda x: x[1].get("score", 0), reverse=True
    )
    top10 = sorted_hunters[:10]

    lines = ["🏆 TOP‑охотники Cum Deo:\n"]
    for i, (uid, data) in enumerate(top10, start=1):
        name = data.get("username", "Hunter")
        score = data.get("score", 0)
        rank = get_rank(score)
        lines.append(f"{i}. @{name} — {score}/100 — {rank}")

    await update.message.reply_text("\n".join(lines))


async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Скачиваем голосовое, сохраняем и распознаём текст."""
    user = update.effective_user
    username = user.username or user.first_name or "Hunter"
    user_id = user.id

    voices_dir = Path("voices")
    voices_dir.mkdir(exist_ok=True)

    voice = update.message.voice
    file = await context.bot.get_file(voice.file_id)

    ts = int(time.time())
    file_path = voices_dir / f"{user_id}_{ts}.ogg"

    await file.download_to_drive(str(file_path))

    # Распознаём текст
    recognized_text = transcribe_voice(file_path)

    if recognized_text:
        reply = (
            f"🗣️ Голосовое от @{username} сохранено.\n"
            f"Файл: `{file_path.name}`\n\n"
            "📜 Расшифровка:\n"
            f"\"{recognized_text}\"\n\n"
            "Если текст распознан криво — попробуй говорить ближе к микрофону и без шума."
        )
    else:
        reply = (
            f"🗣️ Голосовое от @{username} сохранено, но распознать не удалось.\n"
            f"Файл: `{file_path.name}`\n\n"
            "Попробуй ещё раз: говори чуть чётче и 2–3 секунды подряд."
        )
        

    await update.message.reply_text(reply, parse_mode="Markdown")


async def text_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.lower()

    if "#cumdeohunt" in text or "cumdeohunt" in text:
        await hunt(update, context)
    else:
        await update.message.reply_text(
            "🤔 Я понимаю команды /start, /hunt, /top и хештег #CumDeoHunt.\n"
            "Попробуй: #CumDeoHunt"
        )


def main():
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("hunt", hunt))
    application.add_handler(CommandHandler("top", show_top))
    application.add_handler(MessageHandler(filters.VOICE, voice_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))

    print("✅ Cum Deo Hunter v3 запущен. /start, #CumDeoHunt, /top.")
    application.run_polling()


if __name__ == "__main__":
    main()
