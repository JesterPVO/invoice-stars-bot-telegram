import asyncio
import html
import json
import logging
import os
import time
from pathlib import Path

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "8836368100:AAF-hdycZ3YNk6PxGiz1TL934c4a7kITAQQ")  # <-- ONLY place for your bot token
ADMIN_IDS = {
    int(uid)
    for uid in os.environ.get("ADMIN_IDS", "").split(",")
    if uid.strip().isdigit()
}
PAYMENTS = Path(__file__).with_name("payments.json")
PAYMENTS_LOCK = asyncio.Lock()


def load_payments() -> list[dict]:
    if not PAYMENTS.exists():
        return []
    try:
        data = json.loads(PAYMENTS.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        logging.warning("Failed to read %s; returning empty list", PAYMENTS)
        return []


async def save_payment_if_new(record: dict) -> bool:
    charge_id = record.get("telegram_payment_charge_id")
    async with PAYMENTS_LOCK:
        payments = load_payments()
        if charge_id and any(
            p.get("telegram_payment_charge_id") == charge_id for p in payments
        ):
            return False
        payments.append(record)
        tmp = PAYMENTS.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(payments, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(PAYMENTS)
        return True


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    if not ADMIN_IDS:
        await message.reply_text("⚠️ ADMIN_IDS is not configured.")
        return
    if user.id not in ADMIN_IDS:
        await message.reply_text("⛔ This command is restricted to admins.")
        return

    buyers: dict[int, dict] = {}
    for pay in load_payments():
        uid = pay.get("user_id")
        if uid is None:
            continue
        try:
            stars = int(pay.get("stars", 0))
        except (TypeError, ValueError):
            stars = 0
        buyer = buyers.setdefault(
            uid,
            {"name": pay.get("name", "Unknown"), "stars": 0, "count": 0},
        )
        buyer["name"] = pay.get("name") or buyer["name"]
        buyer["stars"] += stars
        buyer["count"] += 1

    total = sum(b["stars"] for b in buyers.values())
    lines = [f"📊 Total earned: {total} ⭐", f"👥 Buyers: {len(buyers)}", ""]
    for b in sorted(buyers.values(), key=lambda x: x["stars"], reverse=True):
        lines.append(f"• {b['name']}: {b['stars']} ⭐ ({b['count']} purchases)")

    chunk = ""
    for line in lines:
        if len(chunk) + len(line) + 1 > 3900:
            await message.reply_text(chunk)
            chunk = ""
        chunk += line + "\n"
    if chunk:
        await message.reply_text(chunk)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    name = html.escape(user.first_name or "there")
    await message.reply_text(
        "🌟✨🌟✨🌟✨🌟✨🌟\n"
        "⚡ <b>STARS PAY BOT</b> ⚡\n"
        "🌟✨🌟✨🌟✨🌟✨🌟\n\n"
        f"👋 Hey <b>{name}</b>, welcome aboard!\n\n"
        "<blockquote>💎 Shareable Stars links (https://t.me/$...)\n"
        "🚀 Ready in one message\n"
        "🔒 Paid with official Telegram Stars</blockquote>\n"
        "👇 <b>Send any amount</b>, for example <code>150</code>\n\n"
        "🛟 Help: /paysupport",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("📩 Support", url="https://t.me/ghostpvo"),
            InlineKeyboardButton("🏓 Ping", callback_data="ping"),
        ]]),
    )


async def paysupport(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    await message.reply_text(
        "🛟 Telegram Stars payments are final once completed. "
        "For billing issues, contact @ghostpvo with your payment charge ID."
    )


async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    begin = time.perf_counter()
    await context.bot.get_me()
    ms = (time.perf_counter() - begin) * 1000
    await query.answer(f"🏓 Pong! {ms:.0f} ms", show_alert=True)


async def send_stars_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not message.text or not user:
        return

    raw = message.text.strip()
    if not (raw.isascii() and raw.isdigit()):
        await message.reply_text(
            "Send a whole number of Stars, e.g. <code>150</code>.",
            parse_mode="HTML",
        )
        return

    stars = int(raw)
    if stars < 1 or stars > 100_000:
        await message.reply_text("Please enter an amount between 1 and 100,000 Stars.")
        return

    payload = f"stars:{user.id}:{int(time.time())}"
    invoice_link = await context.bot.create_invoice_link(
        title=f"{stars} Telegram Stars",
        description=f"Support payment of {stars} Stars",
        payload=payload,
        currency="XTR",
        provider_token="",
        prices=[LabeledPrice(label=f"{stars} Stars", amount=stars)],
    )
    logging.info("Created Stars invoice link for user %s: %s", user.id, invoice_link)
    await message.reply_text(invoice_link, disable_web_page_preview=True)


async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.pre_checkout_query
    if not query:
        return
    await query.answer(ok=True)


async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not message.successful_payment or not user:
        return

    payment = message.successful_payment
    display_name = user.full_name or user.username or str(user.id)
    saved = await save_payment_if_new({
        "user_id": user.id,
        "name": display_name,
        "stars": payment.total_amount,
        "payload": payment.invoice_payload,
        "telegram_payment_charge_id": payment.telegram_payment_charge_id,
        "timestamp": int(time.time()),
    })
    if not saved:
        return
    await message.reply_text(f"✅ Thank you! Received {payment.total_amount} ⭐.")


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is not set.")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("paysupport", paysupport))
    app.add_handler(CallbackQueryHandler(ping, pattern="^ping$"))
    app.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, send_stars_invoice))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
