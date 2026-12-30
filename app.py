import os
import uuid
from datetime import date

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, abort, send_from_directory
)
from werkzeug.utils import secure_filename
from auth import register_user, verify_user

from config import SECRET_KEY
from database import (
    get_db_connection, initialize_database
)

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
MAX_PATIENT_PHOTO_BYTES = 5 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_PATIENT_PHOTO_BYTES + 1024 * 1024
PATIENT_PHOTO_DIRECTORY = os.path.join(
    app.instance_path,
    "patient_photos"
)

APPOINTMENT_FEE = 200.00
DEPARTMENTS = ("General Medicine", "Cardiology", "Dermatology")
DOCTORS = ("Dr. Rao", "Dr. Kumar", "Dr. Priya")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")


def _store_patient_photo(upload):
    if upload is None or not upload.filename:
        return None

    extension = os.path.splitext(secure_filename(upload.filename))[1].lower()
    extension_formats = {
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".png": "png",
        ".webp": "webp"
    }
    expected_format = extension_formats.get(extension)
    if expected_format is None:
        raise ValueError("Upload a JPG, PNG, or WebP patient photo.")

    image_data = upload.read(MAX_PATIENT_PHOTO_BYTES + 1)
    if len(image_data) > MAX_PATIENT_PHOTO_BYTES:
        raise ValueError("Patient photos must be 5 MB or smaller.")

    if image_data.startswith(b"\x89PNG\r\n\x1a\n"):
        actual_format = "png"
    elif image_data.startswith(b"\xff\xd8\xff"):
        actual_format = "jpeg"
    elif (
        len(image_data) >= 12
        and image_data[:4] == b"RIFF"
        and image_data[8:12] == b"WEBP"
    ):
        actual_format = "webp"
    else:
        raise ValueError("The uploaded file is not a supported image.")

    if actual_format != expected_format:
        raise ValueError("The photo extension does not match its image format.")

    os.makedirs(PATIENT_PHOTO_DIRECTORY, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}{extension}"
    photo_path = os.path.join(PATIENT_PHOTO_DIRECTORY, stored_filename)
    with open(photo_path, "xb") as photo_file:
        photo_file.write(image_data)

    return stored_filename


def _render_registration_form():
    return render_template(
        "register.html",
        max_birth_date=date.today().isoformat(),
        blood_groups=BLOOD_GROUPS
    )


def _get_booking(appointment_id):
    connection = get_db_connection()
    try:
        return connection.execute(
            """
            SELECT a.id, a.user_id, u.patient_id, u.name, u.email, a.department,
                   a.doctor, a.appointment_date, a.fee,
                   COALESCE(p.status, 'Pending') AS payment_status,
                   p.transaction_reference,
                   NULL AS verification_hash
            FROM appointments AS a
            JOIN users AS u ON u.id = a.user_id
            LEFT JOIN payments AS p ON p.appointment_id = a.id
            WHERE a.id = ? AND a.user_id = ?
            ORDER BY p.id DESC
            LIMIT 1
            """,
            (appointment_id, session["user_id"])
        ).fetchone()
    finally:
        connection.close()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        date_of_birth = request.form.get("date_of_birth", "").strip()
        address = request.form.get("address", "").strip()
        emergency_contact = request.form.get(
            "emergency_contact", ""
        ).strip()
        blood_group = request.form.get("blood_group", "").strip()
        father_name = request.form.get("father_name", "").strip()
        mother_name = request.form.get("mother_name", "").strip()

        if not all((
            name, email, password, phone, date_of_birth, address,
            emergency_contact, blood_group
        )):
            flash("Complete all required patient details.", "error")
            return _render_registration_form()

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return _render_registration_form()

        if (
            len(name) > 100
            or len(email) > 254
            or len(phone) > 30
            or len(address) > 500
            or len(emergency_contact) > 30
            or len(father_name) > 100
            or len(mother_name) > 100
        ):
            flash("One or more patient details exceed the allowed length.", "error")
            return _render_registration_form()

        if blood_group not in BLOOD_GROUPS:
            flash("Select a valid blood group.", "error")
            return _render_registration_form()

        try:
            birth_date = date.fromisoformat(date_of_birth)
        except ValueError:
            flash("Enter a valid date of birth.", "error")
            return _render_registration_form()

        if birth_date > date.today():
            flash("Date of birth cannot be in the future.", "error")
            return _render_registration_form()

        try:
            photo_filename = _store_patient_photo(
                request.files.get("photo")
            )
        except ValueError as error:
            flash(str(error), "error")
            return _render_registration_form()

        registration_succeeded = False
        try:
            success, message = register_user(
                name,
                email,
                password,
                phone,
                date_of_birth,
                address,
                emergency_contact,
                blood_group,
                father_name,
                mother_name,
                photo_filename
            )
            registration_succeeded = success
        finally:
            if not registration_succeeded and photo_filename:
                os.remove(
                    os.path.join(
                        PATIENT_PHOTO_DIRECTORY,
                        photo_filename
                    )
                )

        if success:
            flash(message, "success")
            return redirect(url_for("login"))

        flash(message, "error")

    return _render_registration_form()


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get(
            "identifier",
            request.form.get("email", "")
        ).strip()
        password = request.form.get("password", "")

        user = verify_user(identifier, password)

        if user:
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["patient_id"] = user["patient_id"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()
    try:
        patient = connection.execute(
            """
            SELECT patient_id, name, email, phone, date_of_birth, address,
                   emergency_contact, blood_group, father_name, mother_name,
                   photo_filename
            FROM users
            WHERE id = ?
            """,
            (session["user_id"],)
        ).fetchone()
        appointments = connection.execute(
            """
            SELECT a.id, a.department, a.doctor, a.appointment_date,
                   a.fee, COALESCE(p.status, 'Pending') AS payment_status
            FROM appointments AS a
            LEFT JOIN payments AS p
                ON p.id = (
                    SELECT MAX(latest.id)
                    FROM payments AS latest
                    WHERE latest.appointment_id = a.id
                )
            WHERE a.user_id = ?
            ORDER BY a.appointment_date DESC, a.id DESC
            """,
            (session["user_id"],)
        ).fetchall()
        transactions = connection.execute(
            """
            SELECT p.appointment_id, p.amount, p.status,
                   p.transaction_reference, p.created_at,
                   a.department, a.appointment_date
            FROM payments AS p
            JOIN appointments AS a ON a.id = p.appointment_id
            WHERE a.user_id = ?
            ORDER BY p.id DESC
            """,
            (session["user_id"],)
        ).fetchall()
    finally:
        connection.close()

    if patient is None:
        abort(404)

    return render_template(
        "dashboard.html",
        patient=patient,
        appointments=appointments,
        transactions=transactions
    )


@app.route("/patient/photo")
def patient_photo():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()
    try:
        patient = connection.execute(
            "SELECT photo_filename FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()
    finally:
        connection.close()

    if patient is None or not patient["photo_filename"]:
        abort(404)

    response = send_from_directory(
        PATIENT_PHOTO_DIRECTORY,
        patient["photo_filename"],
        max_age=0
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.route("/appointment", methods=["GET", "POST"])
def appointment():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        department = request.form.get("department", "")
        doctor = request.form.get("doctor", "")
        appointment_date = request.form.get("appointment_date", "")

        if department not in DEPARTMENTS or doctor not in DOCTORS:
            flash("Select a valid department and doctor.", "error")
            return redirect(url_for("appointment"))

        try:
            selected_date = date.fromisoformat(appointment_date)
        except ValueError:
            flash("Enter a valid appointment date.", "error")
            return redirect(url_for("appointment"))

        if selected_date < date.today():
            flash("Appointment date cannot be in the past.", "error")
            return redirect(url_for("appointment"))

        connection = get_db_connection()
        try:
            cursor = connection.execute(
                """
                INSERT INTO appointments
                    (user_id, department, doctor, appointment_date, fee)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session["user_id"],
                    department,
                    doctor,
                    appointment_date,
                    APPOINTMENT_FEE
                )
            )
            appointment_id = cursor.lastrowid
            connection.execute(
                """
                INSERT INTO payments (appointment_id, amount, status)
                VALUES (?, ?, 'Pending')
                """,
                (appointment_id, APPOINTMENT_FEE)
            )
            connection.commit()
        finally:
            connection.close()

        return redirect(url_for("payment", appointment_id=appointment_id))

    return render_template(
        "appointment.html",
        patient_name=session.get("user_name", "Patient"),
        departments=DEPARTMENTS,
        doctors=DOCTORS,
        min_appointment_date=date.today().isoformat()
    )


@app.route("/payment/<int:appointment_id>", methods=["GET", "POST"])
def payment(appointment_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    booking = _get_booking(appointment_id)
    if booking is None:
        abort(404)

    if request.method == "POST":
        outcome = request.form.get("outcome")
        if outcome not in ("success", "failure"):
            flash("Choose a valid demo payment outcome.", "error")
            return redirect(
                url_for("payment", appointment_id=appointment_id)
            )

        payment_status = "Paid" if outcome == "success" else "Failed"
        transaction_reference = f"DEMO-{uuid.uuid4().hex.upper()}"
        connection = get_db_connection()
        try:
            connection.execute(
                """
                INSERT INTO payments (
                    appointment_id, amount, status, transaction_reference
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    appointment_id,
                    booking["fee"],
                    payment_status,
                    transaction_reference
                )
            )
            connection.commit()
        finally:
            connection.close()

        return redirect(
            url_for("receipt", appointment_id=appointment_id)
        )

    return render_template("payment.html", booking=booking)


@app.route("/receipt/<int:appointment_id>")
def receipt(appointment_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    booking = _get_booking(appointment_id)
    if booking is None:
        abort(404)

    return render_template("receipt.html", booking=booking)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)