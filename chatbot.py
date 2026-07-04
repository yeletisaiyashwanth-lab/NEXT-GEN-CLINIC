import pandas as pd
import random
import csv
import os
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, jsonify, redirect, session

app = Flask(__name__)
app.secret_key = "nextgen_secret"

# demo login
USERNAME = "admin"
PASSWORD = "1234"
USER_FILE = "users.csv"

# load CSV
hospitals_df = pd.read_csv("data/hospitals.csv")
doctors_df = pd.read_csv("data/doctors.csv")
slots_df = pd.read_csv("data/slots.csv")


# ======================
# ROUTES
# ======================

@app.route("/")
def login_page():
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        hashed_password = generate_password_hash(password)

        # Create file if not exists
        file_exists = os.path.isfile(USER_FILE)

        with open(USER_FILE, "a", newline="") as file:
            writer = csv.writer(file)

            # Write header if file is new
            if not file_exists:
                writer.writerow(["username", "password"])

            # Check if user already exists
            with open(USER_FILE, "r") as read_file:
                reader = csv.DictReader(read_file)
                for row in reader:
                    if row["username"] == username:
                        return render_template("login.html", error="User already exists")

            # Write new user
            writer.writerow([username, hashed_password])

        return redirect("/login")
    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login():
    username = request.form["username"]
    password = request.form["password"]

    user_found = False

    with open(USER_FILE, "r") as file:
        reader = csv.DictReader(file)

        for row in reader:
            if row["username"] == username:
                user_found = True

                # Check password
                if check_password_hash(row["password"], password):
                    session["user"] = username
                    return redirect("/home")
                else:
                    return render_template("login.html", error="Incorrect password")

    if not user_found:
        return render_template("login.html", error="Username does not exist")


@app.route("/home")
def home():

    if "user" not in session:
        return redirect("/")

    return render_template("index.html")


# ======================
# DATA APIs
# ======================

@app.route("/get_hospitals")
def hospitals():
    return jsonify(hospitals_df["Hospital"].tolist())


@app.route("/get_specialists")
def specialists():

    hospital = request.args.get("hospital")

    data = doctors_df[doctors_df["Hospital"] == hospital]

    return jsonify(data["Specialist"].unique().tolist())


@app.route("/get_doctors")
def doctors():

    hospital = request.args.get("hospital")
    specialist = request.args.get("specialist")

    data = doctors_df[
        (doctors_df["Hospital"] == hospital) &
        (doctors_df["Specialist"] == specialist)
    ]

    return jsonify(data["Doctor"].tolist())


@app.route("/get_slots")
def slots():

    doctor = request.args.get("doctor")
    date = request.args.get("date")

    data = slots_df[
        (slots_df["Doctor"] == doctor) &
        (slots_df["Date"] == date)
    ]

    return jsonify(data[["Slot", "Status"]].to_dict(orient="records"))


@app.route("/book", methods=["POST"])
def book():

    data = request.json

    return jsonify({
        "message": f"Appointment booked for {data['patient']} with {data['doctor']} at {data['slot']}",
        "id": random.randint(1000,9999)
    })


# ======================
# CHATBOT
# ======================

doctors_df = pd.read_csv("data/doctors_symptoms.csv")
disease_df = pd.read_csv("data/disease_medicine.csv")

user_state = {}

@app.route("/chatbot", methods=["POST"])
def chatbot():

    msg = request.json["message"].lower()

    session="default"

    if session not in user_state:
        user_state[session]={"symptom":None,"days":None}

    # detect symptom
    symptoms = doctors_df["Symptom"].unique()

    for s in symptoms:
        if s in msg:
            user_state[session]["symptom"]=s
            return jsonify({"response":"How many days have you been experiencing this symptom?"})

    # detect days
    if msg.isdigit():

        days=int(msg)
        symptom=user_state[session]["symptom"]

        if symptom is None:
            return jsonify({"response":"Please describe your symptom first."})

        # <=2 days
        if days<=2:

            data=disease_df[disease_df["Symptom"]==symptom]

            medicine=data["Medicine"].values[0]

            return jsonify({
            "response":f"It may be mild. You can take {medicine} and rest."
            })

        # 2<days<5
        elif days<5:

            data=disease_df[disease_df["Symptom"]==symptom]

            disease=data["Disease"].values[0]

            docs=doctors_df[
            (doctors_df["Specialist"]=="General Physician")
            ].head(5)

            result="Possible disease: "+disease+"\nConsult General Physicians:\n"

            for _,r in docs.iterrows():
                result+=f"{r['Doctor']} - {r['Hospital']}\n"

            return jsonify({"response":result})

        # >=5 days
        else:

            docs=doctors_df[
            doctors_df["Symptom"]==symptom
            ].head(5)

            result="You should consult a specialist:\n"

            for _,r in docs.iterrows():
                result+=f"{r['Doctor']} ({r['Specialist']}) - {r['Hospital']}\n"

            return jsonify({"response":result})

    # doctor search
    if "doctor" in msg or "hospital" in msg:

        docs=doctors_df.head(5)

        result="Here are some doctors available:\n"

        for _,r in docs.iterrows():
            result+=f"{r['Doctor']} ({r['Specialist']}) - {r['Hospital']}\n"

        return jsonify({"response":result})

    return jsonify({"response":"Please describe your symptoms so I can assist you."})


if __name__ == "__main__":
    app.run(debug=True)