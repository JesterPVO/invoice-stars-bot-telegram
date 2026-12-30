import logging
import uuid

from telegram import LabeledPrice, Update
from telegram.error import TelegramError
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, PreCheckoutQueryHandler, filters)

BOT_TOKEN = "9270545890:AAHnGRmluj2wjc0DIGDEG1LqtWYxONnBrTo"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⭐ Send me an amount, e.g. 150, to get a Stars invoice link.")


async def make_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdecimal() or int(text) < 1:
        await update.message.reply_text("Send only a whole number, e.g. 150")
        return
    amount = int(text)
    try:
        link = await context.bot.create_invoice_link(
            title=f"{amount} Stars",
            description=f"Payment of {amount} Telegram Stars",
            payload=uuid.uuid4().hex,
            provider_token="",  # empty for Stars
            currency="XTR",
            prices=[LabeledPrice(f"{amount} Stars", amount)],
        )
    except TelegramError as error:
        await update.message.reply_text(f"Could not create link: {error}")
        return
    await update.message.reply_text(link)


async def pre_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)


async def paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    payment = update.message.successful_payment
    # Keep this ID: it is needed for refunds
    logging.warning("PAID user=%s stars=%s charge_id=%s", update.effective_user.id,
                    payment.total_amount, payment.telegram_payment_charge_id)
    await update.message.reply_text(
        f"✅ Received {payment.total_amount} Stars. Thank you!\n"
        f"Transaction ID: {payment.telegram_payment_charge_id}\n\n"
        "📩 Now DM @ghostpvo with this Transaction ID.")


async def paysupport(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "For payment help or a refund, DM @ghostpvo with your Transaction ID.")


def main():
    logging.basicConfig(level=logging.WARNING)
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("paysupport", paysupport))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, paid))
    app.add_handler(MessageHandler(
        filters.UpdateType.MESSAGE & filters.ChatType.PRIVATE
        & filters.TEXT & ~filters.COMMAND, make_link))
    app.run_polling()


if __name__ == "__main__":
    main()
