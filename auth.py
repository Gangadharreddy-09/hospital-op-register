import sqlite3

from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection


def register_user(
    name,
    email,
    password,
    phone="",
    date_of_birth="",
    address="",
    emergency_contact="",
    blood_group="",
    father_name="",
    mother_name="",
    photo_filename=None
):
    connection = get_db_connection()

    try:
        password_hash = generate_password_hash(password)

        cursor = connection.execute(
            """
            INSERT INTO users (
                name, email, password_hash, phone, date_of_birth, address,
                emergency_contact, blood_group, father_name, mother_name,
                photo_filename
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                email.lower(),
                password_hash,
                phone,
                date_of_birth,
                address,
                emergency_contact,
                blood_group,
                father_name,
                mother_name,
                photo_filename
            )
        )

        user_id = cursor.lastrowid
        if user_id is None:
            raise RuntimeError("Could not create the patient record.")
        connection.execute(
            "UPDATE users SET patient_id = ? WHERE id = ?",
            (f"PAT-{user_id:08d}", user_id)
        )
        connection.commit()
        return True, "Registration successful."

    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed: users.email" in str(error):
            return False, "This email is already registered."
        raise

    finally:
        connection.close()


def verify_user(identifier, password):
    connection = get_db_connection()

    try:
        email_user = connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (identifier.lower(),)
        ).fetchone()

        if email_user:
            if check_password_hash(email_user["password_hash"], password):
                return email_user
            return None

        phone_users = connection.execute(
            "SELECT * FROM users WHERE phone = ?",
            (identifier,)
        ).fetchall()
        matching_users = [
            user for user in phone_users
            if check_password_hash(user["password_hash"], password)
        ]
        return matching_users[0] if len(matching_users) == 1 else None

    finally:
        connection.close()