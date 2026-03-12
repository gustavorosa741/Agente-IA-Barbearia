import google.generativeai as genai
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, ContextTypes, filters
import re
from dotenv import load_dotenv
import os

# =========================
# CONFIG
# =========================
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PLANILHA_NOME = os.getenv("PLANILHA_NOME")

# =========================
# GEMINI
# =========================

genai.configure(api_key=GEMINI_API_KEY)

modelo = genai.GenerativeModel("gemini-2.5-flash")

# =========================
# GOOGLE SHEETS
# =========================

scope = [
'https://spreadsheets.google.com/feeds',
'https://www.googleapis.com/auth/drive'
]

cred = ServiceAccountCredentials.from_json_keyfile_name(
'credentials.json', scope
)

client = gspread.authorize(cred)

sheet = client.open(PLANILHA_NOME).sheet1

# =========================
# MEMORIA
# =========================

usuarios = {}

# =========================
# CLASSIFICAR MENSAGEM
# =========================

def classificar_mensagem(texto):

    prompt = f"""
Classifique a mensagem do cliente.

Mensagem: {texto}

Responda apenas:

SAUDACAO
NOME
HORARIO
OUTRO
"""

    resposta = modelo.generate_content(prompt)

    return resposta.text.strip()

# =========================
# EXTRAIR NOME
# =========================

def extrair_nome(texto):

    prompt = f"""
Extraia apenas o nome da frase:

{texto}
"""

    resposta = modelo.generate_content(prompt)

    return resposta.text.strip()

# =========================
# EXTRAIR HORARIO
# =========================

def extrair_horario(texto):

    match = re.search(r"\d{1,2}:\d{2}", texto)

    if match:
        return match.group()

    return None

# =========================
# SALVAR NA PLANILHA
# =========================

def salvar_agendamento(nome, horario):

    sheet.append_row([
        nome,
        horario,
        "Hoje",
        "Confirmado"
    ])

# =========================
# BOT
# =========================

async def responder(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.effective_chat.id
    texto = update.message.text

    tipo = classificar_mensagem(texto)

    if user_id not in usuarios:
        usuarios[user_id] = {}

    if tipo == "SAUDACAO":

        await update.message.reply_text(
        "Olá! Bem-vindo à barbearia ✂️\nQual seu nome?"
        )

    elif tipo == "NOME":

        nome = extrair_nome(texto)

        usuarios[user_id]["nome"] = nome

        await update.message.reply_text(
        f"Prazer {nome}! Qual horário deseja?"
        )

    elif tipo == "HORARIO":

        horario = extrair_horario(texto)

        if horario:

            usuarios[user_id]["horario"] = horario

            nome = usuarios[user_id].get("nome","Cliente")

            salvar_agendamento(nome, horario)

            await update.message.reply_text(
            f"✅ Agendamento confirmado\n\n"
            f"Nome: {nome}\n"
            f"Horário: {horario}"
            )

        else:

            await update.message.reply_text(
            "Não consegui identificar o horário. Ex: 14:30"
            )

    else:

        await update.message.reply_text(
        "Pode me informar seu nome ou horário?"
        )

# =========================
# START BOT
# =========================

def main():

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(
        MessageHandler(filters.TEXT, responder)
    )

    print("Bot rodando...")

    app.run_polling()

main()