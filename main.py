import html
import json
import logging
import time
import uuid
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, Update
from telegram.error import TelegramError
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, PreCheckoutQueryHandler, filters)

BOT_TOKEN = "8836368100:AAE1rkOOFtX7geflsMYEDdRCqG78FlzpPFc"
ADMIN_ID = 0  # your numeric ID (from @userinfobot)

PAYMENTS = Path(__file__).with_name("payments.json")


def load_payments():
    if PAYMENTS.exists():
        return json.loads(PAYMENTS.read_text(encoding="utf-8"))
    return []


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only the owner can use /stats")
        return
    buyers = {}
    for pay in load_payments():
        buyer = buyers.setdefault(pay["user_id"], {"name": "", "stars": 0, "count": 0})
        buyer["name"] = pay["name"]
        buyer["stars"] += pay["stars"]
        buyer["count"] += 1
    total = sum(b["stars"] for b in buyers.values())
    lines = [f"📊 Total earned: {total} ⭐", f"👥 Buyers: {len(buyers)}", ""]
    for b in sorted(buyers.values(), key=lambda x: x["stars"], reverse=True):
        lines.append(f"• {b['name']}: {b['stars']} ⭐ ({b['count']} purchases)")
    chunk = ""
    for line in lines:
        if len(chunk) + len(line) > 3900:
            await update.message.reply_text(chunk)
            chunk = ""
        chunk += line + "\n"
    await update.message.reply_text(chunk)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = html.escape(update.effective_user.first_name)
    await update.message.reply_text(
        "🌟✨🌟✨🌟✨🌟✨🌟\n"
        "⚡ <b>STARS PAY BOT</b> ⚡\n"
        "🌟✨🌟✨🌟✨🌟✨🌟\n\n"
        f"👋 Hey <b>{name}</b>, welcome aboard!\n\n"
        "<blockquote>💎 Instant invoice links\n"
        "🚀 Ready in one message\n"
        "🔒 Paid with official Telegram Stars</blockquote>\n"
        "👇 <b>Send any amount</b>, for example <code>150</code>\n\n"
        "🛟 Help: /paysupport",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("📩 Support", url="https://t.me/ghostpvo"),
            InlineKeyboardButton("🏓 Ping", callback_data="ping")]]))


async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    begin = time.perf_counter()
    await context.bot.get_me()
    ms = (time.perf_counter() - begin) * 1000
    await update.callback_query.answer(f"🏓 Pong! {ms:.0f} ms", show_alert=True)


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
    user = update.effective_user
    records = load_payments()
    records.append({
        "user_id": user.id,
        "name": user.full_name + (f" (@{user.username})" if user.username else ""),
        "stars": payment.total_amount,
        "charge_id": payment.telegram_payment_charge_id,
    })
    PAYMENTS.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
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
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CallbackQueryHandler(ping, pattern="^ping$"))
    app.add_handler(CommandHandler("paysupport", paysupport))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, paid))
    app.add_handler(MessageHandler(
        filters.UpdateType.MESSAGE & filters.ChatType.PRIVATE
        & filters.TEXT & ~filters.COMMAND, make_link))
    app.run_polling()


if __name__ == "__main__":
    main()
