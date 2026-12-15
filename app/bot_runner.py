from telegram.ext import Application, CommandHandler, MessageHandler, filters
from telegram import Update
from telegram.ext import ContextTypes

class BotRunner:
    """Runs only built-in, reviewed templates. Uploaded Python files are never exec'd here."""
    def __init__(self):
        self.apps = {}

    async def _start_cmd(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            f"Welcome! This bot is hosted by SOJIB BOT HOSTING.\n"
            f"Template: {context.application.bot_data.get('template', 'echo')}"
        )

    async def _echo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.message and update.message.text:
            await update.message.reply_text(update.message.text)

    async def _welcome(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.message and update.message.new_chat_members:
            names = ", ".join(u.first_name for u in update.message.new_chat_members)
            await update.message.reply_text(f"Welcome {names}! Please follow the group rules.")

    async def start_bot(self, bot_id: int, token: str, template: str):
        if bot_id in self.apps:
            return
        app = Application.builder().token(token).build()
        app.bot_data["template"] = template
        app.add_handler(CommandHandler("start", self._start_cmd))
        if template == "welcome":
            app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, self._welcome))
        else:
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._echo))
        await app.initialize()
        await app.start()
        await app.updater.start_polling(drop_pending_updates=True)
        self.apps[bot_id] = app

    async def stop_bot(self, bot_id: int):
        app = self.apps.pop(bot_id, None)
        if not app:
            return
        if app.updater and app.updater.running:
            await app.updater.stop()
        await app.stop()
        await app.shutdown()

    async def stop_all(self):
        for bot_id in list(self.apps):
            await self.stop_bot(bot_id)
