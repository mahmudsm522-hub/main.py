from telebot import TeleBot, types
import sqlite3
import threading
from fpdf import FPDF
import os

# ===== CONFIG =====
TOKEN = "8393436143:AAGM7CLx1X7j24NVhKN5mvrseIVsBMQZyPg"  # Your bot token
ADMIN_ID = 6648308251               # Your Telegram ID
bot = TeleBot(TOKEN)
DB_NAME = "bot_data.db"
TIME_PER_QUESTION = 60  # seconds per question

# ===== DATABASE =====
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER PRIMARY KEY,
            name TEXT,
            score INTEGER DEFAULT 0,
            attempts INTEGER DEFAULT 0,
            question_index INTEGER DEFAULT 0,
            current_category TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            question TEXT,
            answer TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ===== UTILITY FUNCTIONS =====
def add_user(chat_id, name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (chat_id, name) VALUES (?, ?)", (chat_id, name))
    conn.commit()
    conn.close()

def get_user(chat_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,))
    row = c.fetchone()
    conn.close()
    return row

def update_user(chat_id, score=None, attempts=None, question_index=None, category=None):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    if score is not None:
        c.execute("UPDATE users SET score=? WHERE chat_id=?", (score, chat_id))
    if attempts is not None:
        c.execute("UPDATE users SET attempts=? WHERE chat_id=?", (attempts, chat_id))
    if question_index is not None:
        c.execute("UPDATE users SET question_index=? WHERE chat_id=?", (question_index, chat_id))
    if category is not None:
        c.execute("UPDATE users SET current_category=? WHERE chat_id=?", (category, chat_id))
    conn.commit()
    conn.close()

def add_question(category, question, answer):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO questions (category, question, answer) VALUES (?, ?, ?)", (category, question, answer))
    conn.commit()
    conn.close()

def get_questions(category):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT question, answer FROM questions WHERE category=?", (category,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_all_users():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT chat_id FROM users")
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]

# ===== PDF CERTIFICATE =====
def generate_certificate(username, category):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 24)
    pdf.cell(0, 50, "Certificate of Excellence", ln=True, align="C")
    pdf.set_font("Arial", "", 18)
    pdf.cell(0, 20, f"Congratulations {username}!", ln=True, align="C")
    pdf.cell(0, 20, f"Category: {category}", ln=True, align="C")
    filename = f"{username}_{category}_certificate.pdf"
    pdf.output(filename)
    return filename

# ===== START COMMAND =====
@bot.message_handler(commands=["start"])
def start(message):
    chat_id = message.chat.id
    msg = bot.send_message(chat_id, "👋 Welcome! Enter your name:")
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    chat_id = message.chat.id
    name = message.text.strip()
    add_user(chat_id, name)
    bot.send_message(chat_id, f"Nice to meet you, {name} 😊")
    show_main_menu(chat_id)

# ===== MAIN MENU =====
def show_main_menu(chat_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("🐍 Python", "📘 Physics")
    markup.add("👤 Profile")
    if chat_id == ADMIN_ID:
        markup.add("🛠 Admin Panel")
    bot.send_message(chat_id, "📌 Choose an option:", reply_markup=markup)

    links = types.InlineKeyboardMarkup()
    links.add(
        types.InlineKeyboardButton("🌐 Facebook", url="https://www.facebook.com/share/1GWma4DRsg/"),
        types.InlineKeyboardButton("📣 Telegram Channel", url="https://t.me/Mahmudsm1"),
    )
    links.add(
        types.InlineKeyboardButton("🐦 X (Twitter)", url="https://x.com/Mahmud_sm1"),
        types.InlineKeyboardButton("ℹ️ About", callback_data="about")
    )
    bot.send_message(chat_id, "🔗 Links:", reply_markup=links)

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    if call.data == "about":
        bot.send_message(call.message.chat.id,
                         "👨‍💻 About Me:\nI am Mahmud.\nEducational bot for Python & Physics.\nContact: @MHSM5")

# ===== PROFILE =====
@bot.message_handler(func=lambda m: m.text == "👤 Profile")
def profile(message):
    chat_id = message.chat.id
    user = get_user(chat_id)
    if user:
        bot.send_message(chat_id, f"👤 Name: {user[1]}\n🏆 Score: {user[2]}")
    else:
        bot.send_message(chat_id, "⚠️ Use /start first.")

# ===== QUIZ HANDLERS =====
@bot.message_handler(func=lambda m: m.text in ["🐍 Python", "📘 Physics"])
def quiz_start(message):
    chat_id = message.chat.id
    user = get_user(chat_id)
    if not user:
        bot.send_message(chat_id, "⚠️ Use /start first.")
        return
    category = "Python" if message.text == "🐍 Python" else "Physics"
    update_user(chat_id, score=0, attempts=0, question_index=0, category=category)
    bot.send_message(chat_id, f"{message.text} Quiz Started!")
    ask_question(chat_id, category)

def ask_question(chat_id, category):
    user = get_user(chat_id)
    index = user[4]
    questions = get_questions(category)
    if index >= len(questions):
        score = user[2]
        bot.send_message(chat_id, f"📊 Quiz Finished. Score: {score}/{len(questions)}")
        if score == len(questions):
            pdf_file = generate_certificate(user[1], category)
            with open(pdf_file, "rb") as f:
                bot.send_document(chat_id, f)
        show_main_menu(chat_id)
        return
    q, _ = questions[index]
    msg = bot.send_message(chat_id, f"❓ {q}\n⏱ You have {TIME_PER_QUESTION} seconds!")
    timer = threading.Timer(TIME_PER_QUESTION, lambda: timeout_question(chat_id, category))
    timer.start()
    bot.register_next_step_handler(msg, lambda m: check_answer(m, category, timer))

def timeout_question(chat_id, category):
    user = get_user(chat_id)
    index = user[4]
    questions = get_questions(category)
    if index < len(questions):
        correct = questions[index][1]
        bot.send_message(chat_id, f"⌛ Time's up! Correct answer: {correct}")
        update_user(chat_id, question_index=index+1, attempts=0)
        ask_question(chat_id, category)

def check_answer(message, category, timer):
    timer.cancel()
    chat_id = message.chat.id
    user = get_user(chat_id)
    index = user[4]
    questions = get_questions(category)
    correct = questions[index][1]
    answer = message.text.strip()
    if answer.lower() == correct.lower():
        update_user(chat_id, score=user[2]+1, question_index=index+1, attempts=0)
        bot.send_message(chat_id, "✅ Correct!")
    else:
        attempts = user[3]+1
        if attempts >= 3:
            bot.send_message(chat_id, f"❌ Failed! Correct answer: {correct}")
            update_user(chat_id, question_index=index+1, attempts=0)
        else:
            update_user(chat_id, attempts=attempts)
            bot.send_message(chat_id, f"⚠️ Try again! Attempts left: {3-attempts}")
            ask_question(chat_id, category)
            return
    ask_question(chat_id, category)

# ===== ADMIN PANEL =====
@bot.message_handler(func=lambda m: m.text == "🛠 Admin Panel")
def admin_panel(message):
    chat_id = message.chat.id
    if chat_id != ADMIN_ID:
        bot.send_message(chat_id, "❌ Access Denied")
        return
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("➕ Add Question", "📢 Broadcast")
    markup.add("⬅️ Back to Menu")
    bot.send_message(chat_id, "🛠 Admin Panel", reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == "➕ Add Question")
def add_question_handler(message):
    chat_id = message.chat.id
    if chat_id != ADMIN_ID:
        bot.send_message(chat_id, "❌ Access Denied")
        return
    msg = bot.send_message(chat_id, "Enter question: category;question;answer")
    bot.register_next_step_handler(msg, save_question)

def save_question(message):
    chat_id = message.chat.id
    try:
        category, question, answer = message.text.strip().split(";")
        add_question(category.strip(), question.strip(), answer.strip())
        bot.send_message(chat_id, "✅ Question added successfully!")
    except:
        bot.send_message(chat_id, "⚠️ Invalid format.")

@bot.message_handler(func=lambda m: m.text == "📢 Broadcast")
def broadcast_handler(message):
    chat_id = message.chat.id
    if chat_id != ADMIN_ID:
        bot.send_message(chat_id, "❌ Access Denied")
        return
    msg = bot.send_message(chat_id, "Enter the message to broadcast:")
    bot.register_next_step_handler(msg, send_broadcast)

def send_broadcast(message):
    chat_id = message.chat.id
    users_list = get_all_users()
    for u_id in users_list:
        try:
            bot.send_message(u_id, f"📣 Broadcast from Admin:\n\n{message.text}")
        except:
            pass
    bot.send_message(chat_id, "✅ Message sent to all users!")

@bot.message_handler(func=lambda m: m.text == "⬅️ Back to Menu")
def back_to_menu(message):
    show_main_menu(message.chat.id)

# ===== ADD FULL PHYSICS QUESTIONS =====
physics_questions = [
    ("Physics", "What is Newton's First Law?", "Law of Inertia"),
    ("Physics", "What is Newton's Second Law formula?", "Force=mass*acceleration"),
    ("Physics", "What is Newton's Third Law?", "Action=Reaction"),
    ("Physics", "Unit of Force?", "Newton"),
    ("Physics", "Unit of Energy?", "Joule"),
    ("Physics", "Speed formula?", "distance/time"),
    ("Physics", "Acceleration formula?", "change in velocity/time"),
    ("Physics", "What is the speed of light in vacuum?", "3e8 m/s"),
    ("Physics", "What does Ohm's Law state?", "V=IR"),
    ("Physics", "Unit of electric current?", "Ampere"),
    ("Physics", "What is work formula?", "Force*distance"),
    ("Physics", "Kinetic Energy formula?", "0.5*mass*velocity^2"),
    ("Physics", "Potential Energy formula?", "mass*gravity*height"),
    ("Physics", "What is frequency formula?", "1/period"),
    ("Physics", "What is wavelength formula?", "speed/frequency"),
]

for category, q, a in physics_questions:
    add_question(category, q, a)

# ===== ADD FULL PYTHON QUESTIONS =====
python_questions = [
    ("Python", "Which keyword is used to print output?", "print"),
    ("Python", "How do you create a list?", "[]"),
    ("Python", "How do you define a function?", "def"),
    ("Python", "Which keyword is used for loops?", "for"),
    ("Python", "How do you comment a line?", "#"),
    ("Python", "How do you import a module?", "import"),
    ("Python", "What is the symbol for exponent?", "**"),
    ("Python", "Which keyword is used for condition?", "if"),
    ("Python", "How do you get user input?", "input"),
    ("Python", "Which data type is True/False?", "bool"),
]

for category, q, a in python_questions:
    add_question(category, q, a)

# ===== RUN BOT =====
print("🤖 Bot is running 24/7...")
bot.infinity_polling()
