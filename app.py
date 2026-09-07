from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
import os

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

db = mysql.connector.connect(
    host=os.environ.get("MYSQLHOST", "localhost"),
    user=os.environ.get("MYSQLUSER", "root"),
    password="campus@123",
    database=os.environ.get("MYSQLDATABASE", "campusconnect"),
    port=int(os.environ.get("MYSQLPORT", 3306))
)

cursor = db.cursor(buffered=True)

# Home Page
@app.route("/")
def home():
    return render_template("home.html")

# Admin Login
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        # Clear any previous student session
        session.pop("student_id", None)
        session.pop("student_name", None)

        username = request.form["username"]
        password = request.form["password"]

        cursor.execute(
            "SELECT * FROM admin WHERE username=%s AND password=%s",
            (username, password)
        )

        admin = cursor.fetchone()

        if admin:

            session["admin"] = username

            return redirect("/admin_dashboard")

        flash("Invalid Username or Password", "danger")
        return redirect("/admin_login")

    return render_template("admin_login.html")

@app.route("/admin_dashboard")
def admin_dashboard():

    if "admin" not in session:
        return redirect("/admin_login")

    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM events")
    total_events = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM registrations")
    total_registrations = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM events WHERE event_date < CURDATE()"
    )
    completed_events = cursor.fetchone()[0]

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_events=total_events,
        total_registrations=total_registrations,
        completed_events=completed_events
    )

@app.route("/add_event", methods=["GET", "POST"])
def add_event():

    if "admin" not in session:
        return redirect("/admin_login")

    if request.method == "POST":

        event_name = request.form["event_name"]
        event_type = request.form["event_type"]
        event_date = request.form["event_date"]
        venue = request.form["venue"]
        description = request.form["description"]

        sql = """
        INSERT INTO events
        (event_name,event_type,event_date,venue,description)
        VALUES(%s,%s,%s,%s,%s)
        """

        values = (
            event_name,
            event_type,
            event_date,
            venue,
            description
        )

        cursor.execute(sql, values)
        db.commit()

        return redirect("/admin_dashboard")

    return render_template("add_event.html")
@app.route("/delete_event/<int:event_id>")
def delete_event(event_id):

    try:

        cursor.execute(
            "DELETE FROM registrations WHERE event_id=%s",
            (event_id,)
        )

        cursor.execute(
            "DELETE FROM events WHERE event_id=%s",
            (event_id,)
        )

        db.commit()

    except Exception as e:

        db.rollback()
        print(e)

    return redirect("/events")

# Student Login
@app.route("/student_login", methods=["GET", "POST"])
def student_login():

    if request.method == "POST":

        # Clear any previous admin session
        session.pop("admin", None)

        email = request.form["email"]
        password = request.form["password"]

        sql = "SELECT * FROM students WHERE email=%s"

        cursor.execute(sql, (email,))
        student = cursor.fetchone()

        if student:

            stored_password = student[7]

            if check_password_hash(stored_password, password):

                session["student_id"] = student[0]
                session["student_name"] = student[1]

                return redirect("/dashboard")

        return "<h2>Invalid Email or Password</h2>"

    return render_template("student_login.html")

# Student Registration

@app.route("/student_register", methods=["GET", "POST"])
def student_register():

    if request.method == "POST":

        full_name = request.form["full_name"]
        register_number = request.form["register_number"]
        email = request.form["email"]
        department = request.form["department"]
        year = request.form["year"]
        mobile = request.form["mobile"]
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]
        
        if password != confirm_password:
             flash("Passwords do not match!", "danger")
             return redirect("/student_register")
        hashed_password = generate_password_hash(password)

        sql = """
        INSERT INTO students
        (full_name, register_number, email, department, year, mobile, password)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
        """

        values = (
            full_name,
            register_number,
            email,
            department,
            year,
            mobile,
            hashed_password
        )

        cursor.execute(sql, values)
        db.commit()

        flash("Registration Successful!", "success")
        return redirect("/student_login")

    return render_template("student_register.html")

# Dashboard
@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        return redirect("/student_login")

    # Total Students
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = cursor.fetchone()[0]

    # Total Events
    cursor.execute("SELECT COUNT(*) FROM events")
    total_events = cursor.fetchone()[0]

    # Total Registrations
    cursor.execute("SELECT COUNT(*) FROM registrations")
    total_registrations = cursor.fetchone()[0]

    # Completed Events
    cursor.execute("SELECT COUNT(*) FROM events WHERE event_date < CURDATE()")
    completed_events = cursor.fetchone()[0]

    return render_template(
        "dashboard.html",
        student_name=session["student_name"],
        total_students=total_students,
        total_events=total_events,
        total_registrations=total_registrations,
        completed_events=completed_events
    )

# Events
# Events
@app.route("/events")
def events():

    search = request.args.get("search")

    if search:

        cursor.execute(
            """
            SELECT * FROM events
            WHERE event_name LIKE %s
            """,
            ('%' + search + '%',)
        )

    else:

        cursor.execute("SELECT * FROM events")

    all_events = cursor.fetchall()

    return render_template(
        "events.html",
        events=all_events
    )
@app.route("/register_event/<int:event_id>")
def register_event(event_id):

    if "student_id" not in session:
        return redirect("/student_login")

    student_id = session["student_id"]

    cursor.execute(
        """
        SELECT * FROM registrations
        WHERE student_id=%s AND event_id=%s
        """,
        (student_id, event_id)
    )

    already = cursor.fetchone()

    if already:
        flash("You have already registered for this event.", "warning")
        return redirect("/events")

    cursor.execute(
        """
        INSERT INTO registrations(student_id,event_id)
        VALUES(%s,%s)
        """,
        (student_id, event_id)
    )

    db.commit()

    flash("Event Registered Successfully!", "success")

    return redirect("/my_events")

@app.route("/my_events")
def my_events():

    if "student_id" not in session:
        return redirect("/student_login")

    student_id = session["student_id"]

    sql = """
    SELECT
        events.event_name,
        events.event_type,
        events.event_date,
        events.venue
    FROM registrations
    JOIN events
    ON registrations.event_id = events.event_id
    WHERE registrations.student_id=%s
    """

    cursor.execute(sql, (student_id,))
    events = cursor.fetchall()

    return render_template(
        "my_events.html",
        events=events
    )
@app.route("/view_registrations")
def view_registrations():

    if "admin" not in session:
        return redirect("/admin_login")

    sql = """
    SELECT
        students.full_name,
        students.register_number,
        events.event_name,
        registrations.registration_date

    FROM registrations

    JOIN students
    ON registrations.student_id = students.student_id

    JOIN events
    ON registrations.event_id = events.event_id
    """

    cursor.execute(sql)

    registrations = cursor.fetchall()

    return render_template(
        "view_registrations.html",
        registrations=registrations
    )
@app.route("/profile")
def profile():

    if "student_id" not in session:
        return redirect("/student_login")

    cursor.execute(
        "SELECT * FROM students WHERE student_id=%s",
        (session["student_id"],)
    )

    student = cursor.fetchone()

    return render_template(
        "profile.html",
        student=student
    )
@app.route("/edit_event/<int:event_id>", methods=["GET", "POST"])
def edit_event(event_id):

    if "admin" not in session:
        return redirect("/admin_login")

    if request.method == "POST":

        event_name = request.form["event_name"]
        event_type = request.form["event_type"]
        event_date = request.form["event_date"]
        venue = request.form["venue"]
        description = request.form["description"]

        sql = """
        UPDATE events
        SET event_name=%s,
            event_type=%s,
            event_date=%s,
            venue=%s,
            description=%s
        WHERE event_id=%s
        """

        cursor.execute(
            sql,
            (
                event_name,
                event_type,
                event_date,
                venue,
                description,
                event_id
            )
        )

        db.commit()

        flash("Event Updated Successfully!", "success")

        return redirect("/events")

    cursor.execute(
        "SELECT * FROM events WHERE event_id=%s",
        (event_id,)
    )

    event = cursor.fetchone()

    return render_template(
        "edit_event.html",
        event=event
    )
# Contact
@app.route("/contact")
def contact():
    return render_template("contact.html")
@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out successfully.", "success")

    return redirect("/")
if __name__ == "__main__":
    app.run(debug=True)