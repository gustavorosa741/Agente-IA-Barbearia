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

DIAS = ["quinta", "sexta", "sabado"]

HORARIOS = [
"09:00","09:30",
"10:00","10:30",
"11:00","11:30",
"13:00","13:30",
"14:00","14:30",
"15:00","15:30",
"16:00","16:30",
"17:00"
]

def pegar_horarios_ocupados(dia):

    dados = sheet.get_all_values()

    ocupados = []

    for linha in dados[1:]:

        if linha[1].lower() == dia:

            ocupados.append(linha[2])

    return ocupados

def verificar_nome_existente(nome):

    dados = sheet.get_all_values()

    for linha in dados[1:]:

        if linha[0].lower() == nome.lower():

            return True

    return False

def consultar_agendamento(nome):

    dados = sheet.get_all_values()

    for linha in dados[1:]:

        if linha[0].lower() == nome.lower():

            return linha

    return None

def salvar_agendamento(nome, dia, horario):

    sheet.append_row([
        nome,
        dia,
        horario,
        "Confirmado"
    ])


usuarios = {}

async def responder(update, context):

    user_id = update.effective_chat.id
    texto = update.message.text.lower()

    if user_id not in usuarios:
        usuarios[user_id] = {"estado":"inicio"}

    estado = usuarios[user_id]["estado"]

    # MENU
    if estado == "inicio":

        await update.message.reply_text(
        "Olá! ✂️\n\n"
        "1️⃣ Marcar agendamento\n"
        "2️⃣ Consultar agendamento\n\n"
        "Digite 1 ou 2"
        )

        usuarios[user_id]["estado"] = "menu"

    elif estado == "menu":

        if texto == "1":

            usuarios[user_id]["estado"] = "nome_agendamento"

            await update.message.reply_text(
            "Informe seu nome completo:"
            )

        elif texto == "2":

            usuarios[user_id]["estado"] = "nome_consulta"

            await update.message.reply_text(
            "Informe seu nome completo:"
            )

        else:

            await update.message.reply_text(
            "Digite apenas 1 ou 2."
            )

    # ======================
    # NOVO AGENDAMENTO
    # ======================

    elif estado == "nome_agendamento":

        usuarios[user_id]["nome"] = texto.title()
        usuarios[user_id]["estado"] = "dia"

        await update.message.reply_text(
        "Escolha o dia:\n\n"
        "Quinta\n"
        "Sexta\n"
        "Sabado"
        )

    elif estado == "dia":

        if texto not in DIAS:

            await update.message.reply_text(
            "Dia inválido.\nEscolha: quinta, sexta ou sabado"
            )
            return

        usuarios[user_id]["dia"] = texto

        horarios_ocupados = pegar_horarios_ocupados(texto)

        livres = [h for h in HORARIOS if h not in horarios_ocupados]

        usuarios[user_id]["horarios_livres"] = livres
        usuarios[user_id]["estado"] = "horario"

        await update.message.reply_text(
        "Horários disponíveis:\n\n" + "\n".join(livres)
        )

    elif estado == "horario":

        if texto not in usuarios[user_id]["horarios_livres"]:

            await update.message.reply_text(
            "Escolha um horário disponível."
            )
            return

        nome = usuarios[user_id]["nome"]
        dia = usuarios[user_id]["dia"]
        horario = texto

        if verificar_nome_existente(nome):

            await update.message.reply_text(
            "Você já possui um agendamento esta semana."
            )
            usuarios[user_id]["estado"] = "inicio"
            return

        salvar_agendamento(nome, dia, horario)

        await update.message.reply_text(
        f"✅ Agendamento confirmado\n\n"
        f"Nome: {nome}\n"
        f"Dia: {dia}\n"
        f"Horário: {horario}"
        )

        usuarios[user_id]["estado"] = "inicio"

    # ======================
    # CONSULTAR AGENDAMENTO
    # ======================

    elif estado == "nome_consulta":

        nome = texto.title()

        agendamento = consultar_agendamento(nome)

        if agendamento:

            await update.message.reply_text(
            f"📅 Você possui agendamento:\n\n"
            f"Dia: {agendamento[1]}\n"
            f"Horário: {agendamento[2]}"
            )

        else:

            await update.message.reply_text(
            "Você não possui agendamento esta semana."
            )

        usuarios[user_id]["estado"] = "inicio"

    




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