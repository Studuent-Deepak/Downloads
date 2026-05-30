from flask import Flask, render_template, request, jsonify, session, redirect
import os
import uuid
from qr_generator import generate_qr
import mysql.connector
import cv2
import face_recognition
import numpy as np
import base64
import pickle
from datetime import datetime, date
import math
from flask import send_file
import pandas as pd
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font
import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",   
        database="proxy_attendance"
    )


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = "supersecretkey123"

# CLASSROOM LOCATION (CHANGE THIS)
CLASS_LAT = 19.384157
CLASS_LNG = 72.828733

# DISTANCE FUNCTION
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000  # meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    return R * c

# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect("/login")

# ---------------- LOAD FACE DATA ----------------
with open("trainer/encodings.pickle", "rb") as f:
    data_pickle = pickle.load(f)

@app.route("/attendance/<session_id>")
def attendance_page(session_id):
    print("OPENING CAMERA WITH SESSION:", session_id)

    return render_template(
        "camera.html",
        session_id=session_id
    )   

# ---------------- VERIFY ATTENDANCE ----------------

@app.route("/verify", methods=["POST"])
def verify():
    print("verify called")


    data = request.get_json(force=True)
    print("FULL DATA:", data)

    session_id = data.get("session_id")
    image_data = data.get("image")

    # 🔥 GPS DATA
    lat = data.get("lat")
    lng = data.get("lng")

    print("User Location:", lat, lng)

    # Decode image
    img_data = base64.b64decode(image_data.split(',')[1])
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    boxes = face_recognition.face_locations(rgb)
    encodings = face_recognition.face_encodings(rgb, boxes)

    name = "Unknown"

    for encoding in encodings:
        matches = face_recognition.compare_faces(data_pickle["encodings"], encoding)
        face_distances = face_recognition.face_distance(data_pickle["encodings"], encoding)

        best_match_index = np.argmin(face_distances)

        if matches[best_match_index]:
            name = data_pickle["names"][best_match_index]

    if name == "Unknown":
        return jsonify({"message": "Face not recognized"})

    # DB CONNECTION
    import mysql.connector

    try:
        conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",
        database="proxy_attendance",
        port=3306
        )
        print("✅ DB Connected")

    except Exception as e:
        print("❌ DB ERROR:", e)
        return str(e)
    cursor = conn.cursor()

    # CHECK SESSION
    cursor.execute(
        "SELECT subject, branch, division, time_slot FROM sessions WHERE session_id=%s",
        (session_id,)
    )
    session_data = cursor.fetchone()

    if session_data is None:
        return jsonify({"message": "Session not found!"})

    subject, branch, division, time_slot = session_data

    # 🔥 DUPLICATE CHECK
    cursor.execute("""
    SELECT * FROM attendance 
    WHERE session_id=%s AND name=%s
    """, (session_id, name))

    already = cursor.fetchone()

    if already:
        return jsonify({"message": "Attendance already marked"})

    # 🔥 GPS CHECK
    if lat is None or lng is None:
        return jsonify({"message": "Location not available"})

    distance = calculate_distance(float(lat), float(lng), CLASS_LAT, CLASS_LNG)

    print("Distance:", distance)

    if distance > 50:
        return jsonify({"message": "You are not in classroom"})

    # INSERT ATTENDANCE
    cursor.execute("""
        INSERT INTO attendance 
        (session_id, student_id, name, subject, branch, division, time_slot, date, time)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        session_id,
        1,
        name,
        subject,
        branch,
        division,
        time_slot,
        datetime.now().date(),
        datetime.now().time()
    ))

    conn.commit()
    conn.close()

    return jsonify({"message": f"Attendance marked for {name}"})


# ---------------- CREATE SESSION ----------------
@app.route("/create_session", methods=["POST"])
def create_session():
    teacher_id = session.get("teacher_id")

    if not teacher_id:
        return "Login first"

    subject = request.form.get("subject")
    branch = request.form.get("branch")
    division = request.form.get("division")
    time_slot = request.form.get("time_slot")

    session_id = str(uuid.uuid4())[:8]

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",
        database="proxy_attendance"
    )
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO sessions
        (session_id, subject, branch, division, time_slot, lecture_date, teacher_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        session_id,
        subject,
        branch,
        division,
        time_slot,
        date.today(),
        teacher_id
    ))

    conn.commit()

    qr_path = generate_qr(session_id)

    return render_template("session.html", qr_path=qr_path, session_id=session_id)

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        username = request.form.get("username").strip().lower()
        password = request.form.get("password").strip()

        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Pratham@1968",
            database="proxy_attendance"
        )
        cursor = conn.cursor()

        cursor.execute("""
        SELECT id, name
        FROM teachers
        WHERE LOWER(username)=%s AND password=%s
        """, (username, password))

        teacher = cursor.fetchone()

        if teacher:
            session["teacher_id"] = teacher[0]
            session["teacher_name"] = teacher[1]
            return redirect("/dashboard")
        else:
            return "Invalid Login"

    return render_template("login.html")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "teacher_name" not in session:
        return redirect("/login")

    return render_template("teacher_dashboard.html", teacher=session["teacher_name"])

# ---------------- VIEW LECTURES ----------------
@app.route("/sessions")
def sessions_page():
    teacher_id = session.get("teacher_id")

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",
        database="proxy_attendance"
    )
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
    SELECT * FROM sessions 
    WHERE teacher_id=%s 
    ORDER BY id DESC
    """, (teacher_id,))

    data = cursor.fetchall()

    return render_template("sessions.html", data=data)

# ---------------- VIEW ATTENDANCE ----------------
@app.route("/view_session/<session_id>")
def view_session(session_id):

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",
        database="proxy_attendance"
    )

    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, date, time FROM attendance
        WHERE session_id=%s
    """, (session_id,))

    data = cursor.fetchall()

    conn.close()

    return render_template("view_result.html", data=data, session_id = session_id)


@app.route("/download_subject_report/<subject>")
def download_subject_report(subject):
    import pandas as pd
    from flask import send_file
    import os

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Pratham@1968",
        database="proxy_attendance"
    )
    cursor = conn.cursor()

    # 🔥 total lectures for that subject
    cursor.execute("""
        SELECT COUNT(DISTINCT session_id)
        FROM sessions
        WHERE subject=%s
    """, (subject,))
    total_lectures = cursor.fetchone()[0]

    # 🔥 student attendance count for that subject
    cursor.execute("""
        SELECT name, COUNT(*) 
        FROM attendance
        WHERE subject=%s
        GROUP BY name
    """, (subject,))
    data = cursor.fetchall()

    if not data:
        return "No data found"

    # 🔥 calculate %
    report = []
    for row in data:
        name = row[0]
        present = row[1]

        percentage = (present / total_lectures) * 100 if total_lectures > 0 else 0
        status = "Defaulter" if percentage < 75 else "OK"

        report.append([name, present, total_lectures, round(percentage, 2), status])

    # 🔥 create dataframe
    df = pd.DataFrame(report, columns=["Name", "Present", "Total", "Percentage", "Status"])

    # 🔥 save file
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    export_folder = os.path.join(BASE_DIR, "exports")
    os.makedirs(export_folder, exist_ok=True)

    file_path = os.path.join(export_folder, f"{subject}_report.xlsx")

    df.to_excel(file_path, index=False)

    return send_file(file_path, as_attachment=True)

from openpyxl import Workbook
from openpyxl.styles import Font
from flask import send_file
import os

@app.route('/download_session/<session_id>')
def download_session(session_id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT name, time FROM attendance WHERE session_id=%s", (session_id,))
    data = cursor.fetchall()

    cursor.execute("""
        SELECT subject, branch, division, lecture_date
        FROM sessions WHERE session_id=%s
    """, (session_id,))
    session = cursor.fetchone()

    subject, branch, division, date = session

    # ✅ create folder
    export_folder = os.path.join(BASE_DIR, "exports")
    os.makedirs(export_folder, exist_ok=True)

    file_path = os.path.join(export_folder, f"session_{session_id}.xlsx")

    # ✅ create excel
    wb = Workbook()
    ws = wb.active

    ws["A1"] = "ATTENDANCE REPORT"
    ws["A3"] = f"Date: {date}"
    ws["A4"] = f"Subject: {subject}"
    ws["A5"] = f"Branch: {branch}"
    ws["A6"] = f"Division: {division}"

    ws.append(["Name", "Time", "Status"])

    for row in data:
        ws.append([row[0], row[1], "Present"])

    # 🔥 MOST IMPORTANT
    wb.save(file_path)

    return send_file(file_path, as_attachment=True)
# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)