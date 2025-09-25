import os
import logging
from telegram import Update, Chat, User
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from telegram.error import TelegramError

try:
    # Try to import dotenv for local development. Not mandatory in production.
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except Exception:
    # If python-dotenv is not installed, ignore. Environment variables will be used directly.
    pass

"""
Telegram bot to remove (kick) a user from a group when commanded by an administrator.

Features:
 - `/ping` command replies with "pong" to verify bot responsiveness.
 - `/remove` command removes a user when used as a reply to their message, or when given
   a numeric user ID. Using a username is discouraged because the Bot API cannot
   reliably resolve usernames that have not interacted with the bot.

This bot expects the `TELEGRAM_BOT_TOKEN` environment variable to be set. Never
hard‑code your bot token in the code or logs. Use a `.env` file or your system's
environment variables to supply it.
"""

# Configure basic logging. Do not include secrets in logs.
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Fetch the bot token from environment variables.
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError(
        "TELEGRAM_BOT_TOKEN is not set. Please set it via environment variable or .env file."
    )


async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Simple command to check if the bot is alive."""
    if update.message:
        await update.message.reply_text("pong")


async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove a user from a group. Only administrators can invoke this command.

    Usage:
      - Reply to a user's message with /remove to kick them.
      - Alternatively, pass a numeric user ID as an argument (e.g. `/remove 123456789`).
    """
    message = update.effective_message
    chat = update.effective_chat
    sender = update.effective_user

    # Only in groups/supergroups
    if chat is None or chat.type not in (Chat.GROUP, Chat.SUPERGROUP):
        if message:
            await message.reply_text("Команду /remove можно использовать только в группах и супергруппах.")
        return

    # Sender must be admin
    try:
        member = await context.bot.get_chat_member(chat.id, sender.id)
    except TelegramError as e:
        logger.error("Не удалось получить статус участника: %s", e)
        if message:
            await message.reply_text("Не удалось проверить ваши права администратора. Попробуйте позже.")
        return

    if member.status not in ("administrator", "creator"):
        if message:
            await message.reply_text("Только администратор может использовать эту команду.")
        return

    target_id: int | None = None
    target_name: str | None = None

    # Case 1: reply to user's message
    if message and message.reply_to_message:
        target_user: User = message.reply_to_message.from_user  # type: ignore[assignment]
        target_id = target_user.id
        if target_user.full_name:
            target_name = target_user.full_name
        elif target_user.username:
            target_name = f"@{target_user.username}"
        else:
            target_name = str(target_user.id)
    # Case 2: numeric ID or username in args
    elif context.args:
        arg = context.args[0]
        if arg.isdigit():
            target_id = int(arg)
            target_name = arg
        elif arg.startswith("@"):
            if message:
                await message.reply_text(
                    "Бот не может надёжно определить пользователя только по username. "
                    "Пожалуйста, ответьте на сообщение участника командой /remove или передайте его числовой ID."
                )
            return
        else:
            if message:
                await message.reply_text(
                    "Неверный аргумент. Используйте reply на сообщение участника или передайте его числовой ID."
                )
            return
    else:
        if message:
            await message.reply_text(
                "Укажите, кого удалить. Ответьте на сообщение участника командой /remove "
                "или передайте его ID: `/remove <id>`"
            )
        return

    if target_id is None:
        if message:
            await message.reply_text("Не удалось определить пользователя. Пожалуйста, попробуйте ещё раз с reply или ID.")
        return

    try:
        await context.bot.ban_chat_member(chat.id, target_id)
        await context.bot.unban_chat_member(chat.id, target_id)
        if message:
            await message.reply_text(f"участник {target_name} был удален")
        logger.info("Пользователь %s (%s) удалён администратором %s в чате %s", target_name, target_id, sender.id, chat.id)
    except TelegramError as e:
        logger.error("Ошибка при попытке удалить пользователя: %s", e)
        error_text = str(e)
        if message:
            if "CHAT_ADMIN_REQUIRED" in error_text or "not enough rights" in error_text.lower():
                await message.reply_text(
                    "Бот не имеет достаточных прав для удаления участников. "
                    "Убедитесь, что бот назначен администратором с правом Ban Users."
                )
            elif "USER_ID_INVALID" in error_text or "PEER_ID_INVALID" in error_text or "user not found" in error_text.lower():
                await message.reply_text(
                    "Не удалось найти пользователя. Пожалуйста, убедитесь, что указан правильный ID или используйте reply."
                )
            elif "can't remove chat owner" in error_text.lower():
                await message.reply_text("Нельзя удалить создателя чата.")
            else:
                await message.reply_text(f"Произошла ошибка: {error_text}")




def main() -> None:
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("ping", ping))
    application.add_handler(CommandHandler("remove", remove))
    application.run_polling()  # БЛОКИРУЮЩИЙ вызов, сам управляет loop

if __name__ == "__main__":
    main()



if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
