from flask import Flask, render_template, request, redirect, send_file
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

import speech_recognition as sr
import re
import json
import os
import csv

from datetime import datetime

from reportlab.pdfgen import canvas

# ---------------- APP ----------------

app = Flask(__name__)

app.secret_key = "secret123"

login_manager = LoginManager()

login_manager.init_app(app)

login_manager.login_view = "login"

# ---------------- FILES ----------------

FILE = "expenses.json"

USERS_FILE = "users.json"

# ---------------- USER CLASS ----------------

class User(UserMixin):

    def __init__(self, id):

        self.id = id

@login_manager.user_loader
def load_user(user_id):

    return User(user_id)

# ---------------- LOAD USERS ----------------

def load_users():

    if not os.path.exists(USERS_FILE):

        return []

    with open(USERS_FILE, "r") as f:

        try:
            return json.load(f)

        except:
            return []

# ---------------- SAVE USERS ----------------

def save_users(users):

    with open(USERS_FILE, "w") as f:

        json.dump(users, f, indent=4)

# ---------------- LOAD DATA ----------------

def load_data():

    if not os.path.exists(FILE):

        return []

    with open(FILE, "r") as f:

        try:
            return json.load(f)

        except:
            return []

# ---------------- SAVE DATA ----------------

def save_data(data):

    with open(FILE, "w") as f:

        json.dump(data, f, indent=4)

# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        users = load_users()

        username = request.form.get("username")

        password = request.form.get("password")

        for user in users:

            if user["username"] == username:

                return "User already exists"

        hashed_password = generate_password_hash(password)

        users.append({

            "username": username,

            "password": hashed_password

        })

        save_users(users)

        return redirect("/login")

    return render_template("register.html")

# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        users = load_users()

        username = request.form.get("username")

        password = request.form.get("password")

        for user in users:

            if (
                user["username"] == username
                and check_password_hash(
                    user["password"],
                    password
                )
            ):

                login_user(User(username))

                return redirect("/")

        return "Invalid username or password"

    return render_template("login.html")

# ---------------- LOGOUT ----------------

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect("/login")

# ---------------- HOME ----------------

@app.route("/")
@login_required
def index():

    all_data = load_data()

    # CURRENT USER DATA

    data = [

        d for d in all_data

        if d.get("user") == current_user.id
    ]

    # SEARCH

    search = request.args.get("search")

    if search:

        data = [

            d for d in data

            if search.lower() in d["name"].lower()
        ]

    # MONTH FILTER

    selected_month = request.args.get("month")

    if selected_month:

        data = [

            d for d in data

            if d["date"].startswith(selected_month)
        ]

    # TOTAL EXPENSE

    total = sum(

        float(i["amount"])

        for i in data
    )

    # MONTHLY ANALYTICS

    monthly_data = {}

    for item in data:

        month = item["date"][:7]

        monthly_data[month] = (

            monthly_data.get(month, 0)

            + float(item["amount"])
        )

    # CATEGORY ANALYTICS

    category_data = {}

    for item in data:

        category = item["category"]

        category_data[category] = (

            category_data.get(category, 0)

            + float(item["amount"])
        )

    # SMART ADVICE

    advice = "No expenses added yet"

    if category_data:

        max_cat = max(

            category_data,

            key=category_data.get
        )

        advice = f"You spend most on {max_cat}"

    # USER INCOME

    income_file = f"{current_user.id}_income.txt"

    income = 0

    if os.path.exists(income_file):

        with open(income_file, "r") as f:

            try:

                income = float(f.read())

            except:

                income = 0

    # SAVINGS

    savings = income - total

    # WARNING

    budget = 10000

    warning = ""

    if total > budget:

        warning = "⚠ Budget exceeded!"

    return render_template(

        "index.html",

        data=data,

        total=total,

        monthly_data=monthly_data,

        category_data=category_data,

        advice=advice,

        income=income,

        savings=savings,

        warning=warning,

        username=current_user.id
    )

# ---------------- ADD ----------------

@app.route("/add", methods=["GET", "POST"])
@login_required
def add():

    if request.method == "POST":

        data = load_data()

        data.append({

            "user": current_user.id,

            "name": request.form.get("name"),

            "amount": float(
                request.form.get("amount")
            ),

            "category": request.form.get("category"),

            "date": request.form.get("date")
        })

        save_data(data)

        return redirect("/")

    today = datetime.now().strftime("%Y-%m-%d")

    return render_template(

        "add.html",

        today=today
    )

# ---------------- VOICE EXPENSE ----------------

@app.route("/voice")
@login_required
def voice():

    recognizer = sr.Recognizer()

    try:

        with sr.Microphone() as source:

            print("Listening...")

            audio = recognizer.listen(source)

            text = recognizer.recognize_google(audio)

            text = text.lower()

            print(text)

            # AMOUNT

            amount_match = re.search(r'\d+', text)

            amount = 0

            if amount_match:

                amount = float(amount_match.group())

            # CATEGORY

            category = "Other"

            if "food" in text:
                category = "Food"

            elif "travel" in text:
                category = "Travel"

            elif "shopping" in text:
                category = "Shopping"

            elif "bill" in text:
                category = "Bills"

            # SAVE

            data = load_data()

            data.append({

                "user": current_user.id,

                "name": text,

                "amount": amount,

                "category": category,

                "date": datetime.now().strftime("%Y-%m-%d")

            })

            save_data(data)

            return redirect("/")

    except Exception as e:

        return f"Voice Error: {e}"

# ---------------- DELETE ----------------

@app.route("/delete/<int:index>")
@login_required
def delete(index):

    all_data = load_data()

    user_data = [

        d for d in all_data

        if d.get("user") == current_user.id
    ]

    if 0 <= index < len(user_data):

        item_to_delete = user_data[index]

        all_data.remove(item_to_delete)

        save_data(all_data)

    return redirect("/")

# ---------------- EDIT ----------------

@app.route("/edit/<int:index>", methods=["GET", "POST"])
@login_required
def edit(index):

    all_data = load_data()

    user_data = [

        d for d in all_data

        if d.get("user") == current_user.id
    ]

    if index >= len(user_data):

        return redirect("/")

    expense = user_data[index]

    if request.method == "POST":

        expense["name"] = request.form.get("name")

        expense["amount"] = float(
            request.form.get("amount")
        )

        expense["category"] = request.form.get("category")

        expense["date"] = request.form.get("date")

        save_data(all_data)

        return redirect("/")

    return render_template(

        "edit.html",

        expense=expense
    )

# ---------------- EXPORT CSV ----------------

@app.route("/export")
@login_required
def export():

    data = [

        d for d in load_data()

        if d.get("user") == current_user.id
    ]

    filename = "expenses.csv"

    with open(filename, "w", newline="") as f:

        writer = csv.DictWriter(

            f,

            fieldnames=[
                "name",
                "amount",
                "category",
                "date"
            ]
        )

        writer.writeheader()

        writer.writerows(data)

    return send_file(

        filename,

        as_attachment=True
    )

# ---------------- PDF REPORT ----------------

@app.route("/pdf")
@login_required
def pdf():

    data = [

        d for d in load_data()

        if d.get("user") == current_user.id
    ]

    filename = "report.pdf"

    c = canvas.Canvas(filename)

    c.setFont("Helvetica-Bold", 18)

    c.drawString(

        180,

        800,

        "Expense Report"
    )

    y = 750

    total = 0

    for item in data:

        line = (

            f'{item["name"]} | '

            f'₹{item["amount"]} | '

            f'{item["category"]} | '

            f'{item["date"]}'
        )

        c.drawString(50, y, line)

        y -= 25

        total += float(item["amount"])

    c.drawString(

        50,

        y - 20,

        f"Total Expense: ₹{total}"
    )

    c.save()

    return send_file(

        filename,

        as_attachment=True
    )

# ---------------- INCOME ----------------

@app.route("/income", methods=["GET", "POST"])
@login_required
def income():

    income_file = f"{current_user.id}_income.txt"

    if request.method == "POST":

        income = request.form.get("income")

        with open(income_file, "w") as f:

            f.write(income)

        return redirect("/")

    return render_template("income.html")

# ---------------- RUN ----------------

if __name__ == "__main__":

    app.run(debug=True)