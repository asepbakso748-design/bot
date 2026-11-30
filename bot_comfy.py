import asyncio
import os
import nest_asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

from comfy_client import run_outfit_workflow

nest_asyncio.apply()

BOT_TOKEN = os.environ["BOT_TOKEN"]
user_states = {}


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_states[chat_id] = {"step": "waiting_first", "first_photo": None}
    await update.message.reply_text(
        "Halo! Kirim *foto pertama* (gambar target) dulu ya.",
        parse_mode="Markdown"
    )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id not in user_states:
        user_states[chat_id] = {"step": "waiting_first", "first_photo": None}

    state = user_states[chat_id]
    tg_file = await update.message.photo[-1].get_file()

    if state["step"] == "waiting_first":
        first_path = f"/content/first_{chat_id}.jpg"
        await tg_file.download_to_drive(first_path)
        state["first_photo"] = first_path
        state["step"] = "waiting_second"
        await update.message.reply_text(
            "Foto pertama diterima! Sekarang kirim *foto kedua* (referensi outfit) dan tulis *prompt* di caption fotonya (atau kirim teks prompt setelah foto).",
            parse_mode="Markdown"
        )
    elif state["step"] == "waiting_second":
        second_path = f"/content/second_{chat_id}.jpg"
        await tg_file.download_to_drive(second_path)
        prompt_text = (update.message.caption or "").strip() or "clean studio outfit transfer, high quality, detailed"
        first_path = state["first_photo"]

        await update.message.reply_text("Sedang memproses di ComfyUI, tunggu sebentar ya...")
        try:
            out_file = await asyncio.to_thread(
                run_outfit_workflow,
                first_path,
                second_path,
                prompt_text,
                f"/content/hasil_{chat_id}.png"
            )
            with open(out_file, "rb") as photo_f:
                await update.message.reply_photo(photo=photo_f, caption="Selesai!")
        except Exception as e:
            await update.message.reply_text(f"Terjadi error saat proses ComfyUI:\n{e}")
        finally:
            user_states[chat_id] = {"step": "waiting_first", "first_photo": None}


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id not in user_states:
        user_states[chat_id] = {"step": "waiting_first", "first_photo": None}
    await update.message.reply_text("Kirim foto pertama (gambar target) dulu ya, atau ketik /start untuk mulai ulang.")


async def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot Telegram aktif dan menunggu pesan...")
    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
