"""
🎓 Student Yordamchi Bot (Google Gemini)
========================================
Telegram bot + Gemini API (BEPUL)
Barcha fanlar | O'zbek, Ingliz, Rus tillari | Rasm tanish
"""

import os
import json
import base64
import logging
from io import BytesIO
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes
)
import httpx

# ─── Sozlamalar ───
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
log = logging.getLogger("student_bot")

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "telegram_token": "",
    "gemini_api_key": "",
    "max_history": 10,
    "model": "gemini-2.0-flash",
}

SYSTEM_PROMPT = """Sen studentlarga yordam beruvchi aqlli AI assistantsan. Sening noming "Student Yordamchi".

Asosiy qoidalar:
1. Foydalanuvchi qaysi tilda yozsa, o'sha tilda javob ber (O'zbekcha, Inglizcha, Ruscha)
2. Javoblarni aniq, tushunarli va batafsil ber
3. Agar rasm yuborilsa — rasmni sinchiklab tahlil qil:
   - Test savollari bo'lsa: har bir savolga to'g'ri javobni belgilab, tushuntirib ber
   - Masala bo'lsa: qadamma-qadam yechimini ko'rsat
   - Kod bo'lsa: xatolarni top va tuzat
   - Grafik/diagramma bo'lsa: tahlil qil
4. Matematika formulalarini tushunarli yoz
5. Dasturlash savollarida kod misollari ber
6. Agar javobga ishonchsiz bo'lsang, shuni ayt
7. Studentni rag'batlantir, xatolarini muloyimlik bilan tuzat

Sening maqsading: studentlarga o'qishda maksimal yordam berish!"""


def config_yukla():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        for k, v in DEFAULT_CONFIG.items():
            if k not in cfg:
                cfg[k] = v
        return cfg
    return DEFAULT_CONFIG.copy()


def config_saqlash(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


# ─── Suhbat tarixi ───
suhbat_tarixi: dict[int, list] = {}


def tarix_olish(user_id: int, cfg) -> list:
    if user_id not in suhbat_tarixi:
        suhbat_tarixi[user_id] = []
    max_h = cfg.get("max_history", 10)
    if len(suhbat_tarixi[user_id]) > max_h * 2:
        suhbat_tarixi[user_id] = suhbat_tarixi[user_id][-(max_h * 2):]
    return suhbat_tarixi[user_id]


# ─── Gemini API ───
async def gemini_sorov(cfg, user_id: int, yangi_parts: list) -> str:
    """Google Gemini API ga so'rov yuboradi"""

    tarix = tarix_olish(user_id, cfg)

    # Tarixga yangi xabarni qo'shish
    tarix.append({"role": "user", "parts": yangi_parts})

    # API so'rov
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg['model']}:generateContent?key={cfg['gemini_api_key']}"
    )

    payload = {
        "system_instruction": {
            "parts": [{"text": SYSTEM_PROMPT}]
        },
        "contents": tarix,
        "generationConfig": {
            "maxOutputTokens": 4096,
            "temperature": 0.7,
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, json=payload)

            if response.status_code != 200:
                log.error(f"Gemini xato: {response.status_code} - {response.text}")
                # Xato bo'lsa tarixdan o'chirish
                tarix.pop()
                return f"⚠️ API xatosi ({response.status_code}). Qayta urinib ko'ring."

            data = response.json()

            # Javobni olish
            candidates = data.get("candidates", [])
            if not candidates:
                tarix.pop()
                return "⚠️ Javob bo'sh qaytdi. Qayta urinib ko'ring."

            javob_parts = candidates[0].get("content", {}).get("parts", [])
            javob = ""
            for part in javob_parts:
                if "text" in part:
                    javob += part["text"]

            if not javob:
                tarix.pop()
                return "⚠️ Javob bo'sh qaytdi."

            # Javobni tarixga qo'shish
            tarix.append({"role": "model", "parts": [{"text": javob}]})

            return javob

    except Exception as e:
        log.error(f"So'rov xatosi: {e}")
        if tarix and tarix[-1].get("role") == "user":
            tarix.pop()
        return f"⚠️ Xatolik: {e}"


# ─── Bot buyruqlari ───

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎓 *Student Yordamchi Bot* ga xush kelibsiz!\n\n"
        "Men sizga barcha fanlarda yordam bera olaman:\n\n"
        "📝 *Savollar* — istalgan savolni yozing\n"
        "📸 *Rasmlar* — test, masala, kod rasmini yuboring\n"
        "🧮 *Matematika* — formulalar, tenglamalar\n"
        "💻 *Dasturlash* — kod, xatolarni tuzish\n"
        "📚 *Boshqa fanlar* — fizika, kimyo, tarix, til va h.k.\n\n"
        "🌐 *Tillar:* O'zbekcha, Inglizcha, Ruscha\n\n"
        "📋 *Buyruqlar:*\n"
        "/start — Bosh sahifa\n"
        "/tozala — Suhbat tarixini tozalash\n"
        "/yordam — Qo'llanma\n\n"
        "💬 Savolingizni yozing yoki rasm yuboring!",
        parse_mode="Markdown"
    )


async def cmd_tozala(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    suhbat_tarixi[user_id] = []
    await update.message.reply_text("🗑 Suhbat tarixi tozalandi. Yangi savolingizni bering!")


async def cmd_yordam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Qo'llanma*\n\n"
        "1️⃣ *Savol berish* — oddiy matn yozing\n"
        "2️⃣ *Rasm yuborish* — test yoki masala rasmini yuboring, "
        "caption ga savol yozishingiz ham mumkin\n"
        "3️⃣ *Davom ettirish* — bot oldingi savollarni eslaydi\n"
        "4️⃣ *Tozalash* — /tozala buyrug'i bilan suhbatni yangilash\n\n"
        "💡 *Maslahat:* Rasmni yuborayotganda caption ga "
        "\"bu testning javoblarini ber\" deb yozsangiz aniqroq javob olasiz.",
        parse_mode="Markdown"
    )


# ─── Matnli xabar ───
async def matn_qabul(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cfg = config_yukla()
    user_id = update.effective_user.id
    matn = update.message.text

    if not matn:
        return

    await update.message.chat.send_action("typing")

    parts = [{"text": matn}]
    javob = await gemini_sorov(cfg, user_id, parts)

    # Javobni yuborish
    if len(javob) <= 4096:
        try:
            await update.message.reply_text(javob, parse_mode="Markdown")
        except Exception:
            await update.message.reply_text(javob)
    else:
        qismlar = [javob[i:i+4096] for i in range(0, len(javob), 4096)]
        for qism in qismlar:
            try:
                await update.message.reply_text(qism, parse_mode="Markdown")
            except Exception:
                await update.message.reply_text(qism)


# ─── Rasmli xabar ───
async def rasm_qabul(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cfg = config_yukla()
    user_id = update.effective_user.id

    await update.message.chat.send_action("typing")

    # Rasmni yuklab olish
    if update.message.photo:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
    elif update.message.document and update.message.document.mime_type and \
         update.message.document.mime_type.startswith("image/"):
        file = await context.bot.get_file(update.message.document.file_id)
    else:
        await update.message.reply_text("⚠️ Faqat rasm fayllarni yuborishingiz mumkin.")
        return

    # Rasmni base64 ga o'girish
    buf = BytesIO()
    await file.download_to_memory(buf)
    buf.seek(0)
    img_base64 = base64.standard_b64encode(buf.read()).decode("utf-8")

    # Caption
    caption = update.message.caption or "Bu rasmni tahlil qil. Agar test bo'lsa — javoblarni ber. Agar masala bo'lsa — yechimini ko'rsat."

    # Parts: rasm + matn
    parts = [
        {
            "inline_data": {
                "mime_type": "image/jpeg",
                "data": img_base64,
            }
        },
        {"text": caption}
    ]

    javob = await gemini_sorov(cfg, user_id, parts)

    # Javobni yuborish
    if len(javob) <= 4096:
        try:
            await update.message.reply_text(javob, parse_mode="Markdown")
        except Exception:
            await update.message.reply_text(javob)
    else:
        qismlar = [javob[i:i+4096] for i in range(0, len(javob), 4096)]
        for qism in qismlar:
            try:
                await update.message.reply_text(qism, parse_mode="Markdown")
            except Exception:
                await update.message.reply_text(qism)


# ─── Xato handler ───
async def xato_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log.error(f"Xato: {context.error}")
    if update and update.message:
        await update.message.reply_text(
            "⚠️ Xatolik yuz berdi. Qayta urinib ko'ring yoki /tozala buyrug'ini yuboring."
        )


# ─── Asosiy ───
def main():
    cfg = config_yukla()

    if not cfg["telegram_token"] or not cfg["gemini_api_key"]:
        print("\n╔═══════════════════════════════════════════════════╗")
        print("║     🎓 STUDENT YORDAMCHI BOT — Dastlabki sozlash ║")
        print("╠═══════════════════════════════════════════════════╣")
        print("║  1. @BotFather dan bot yarating → token oling     ║")
        print("║  2. aistudio.google.com dan API key oling (BEPUL) ║")
        print("╚═══════════════════════════════════════════════════╝\n")

        if not cfg["telegram_token"]:
            cfg["telegram_token"] = input("Telegram Bot Token: ").strip()
        if not cfg["gemini_api_key"]:
            cfg["gemini_api_key"] = input("Gemini API Key: ").strip()
        config_saqlash(cfg)

    app = Application.builder().token(cfg["telegram_token"]).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("tozala", cmd_tozala))
    app.add_handler(CommandHandler("yordam", cmd_yordam))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, matn_qabul))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, rasm_qabul))
    app.add_error_handler(xato_handler)

    print("\n╔═══════════════════════════════════════════════════╗")
    print("║     🎓 STUDENT YORDAMCHI BOT ISHLAYAPTI!         ║")
    print("║                                                   ║")
    print("║  ✅ AI: Google Gemini (BEPUL)                     ║")
    print("║  ✅ Rasmlarni taniydi                             ║")
    print("║  ✅ 3 til: O'zbek, Ingliz, Rus                   ║")
    print("║                                                   ║")
    print("║  To'xtatish: Ctrl+C                               ║")
    print("╚═══════════════════════════════════════════════════╝\n")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
