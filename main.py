import html
import json
import logging
import os
import time
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "8836368100:AAF-hdycZ3YNk6PxGiz1TL934c4a7kITAQQ")  # <-- ONLY place for your bot token
PAYMENTS = Path(__file__).with_name("payments.json")


def load_payments():
    if PAYMENTS.exists():
        return json.loads(PAYMENTS.read_text(encoding="utf-8"))
    return []


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return

    buyers = {}
    for pay in load_payments():
        buyer = buyers.setdefault(pay["user_id"], {"name": pay["name"], "stars": 0, "count": 0})
        buyer["name"] = pay["name"]
        buyer["stars"] += pay["stars"]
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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        "<blockquote>💎 Instant invoice links\n"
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


async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return
    begin = time.perf_counter()
    await context.bot.get_me()
    ms = (time.perf_counter() - begin) * 1000
    await query.answer(f"🏓 Pong! {ms:.0f} ms", show_alert=True)
