import sqlite3
from config import DATABASE_PATH


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    connection = get_db_connection()

    try:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT UNIQUE,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                phone TEXT NOT NULL DEFAULT '',
                date_of_birth TEXT NOT NULL DEFAULT '',
                address TEXT NOT NULL DEFAULT '',
                emergency_contact TEXT NOT NULL DEFAULT '',
                blood_group TEXT NOT NULL DEFAULT '',
                father_name TEXT NOT NULL DEFAULT '',
                mother_name TEXT NOT NULL DEFAULT '',
                photo_filename TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                department TEXT NOT NULL,
                doctor TEXT NOT NULL DEFAULT 'Unassigned',
                appointment_date TEXT NOT NULL,
                fee REAL NOT NULL DEFAULT 200,
                status TEXT NOT NULL DEFAULT 'Registered',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                transaction_reference TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (appointment_id)
                    REFERENCES appointments(id)
            );
        """)

        user_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(users)")
        }
        user_migrations = (
            ("patient_id", "TEXT"),
            ("phone", "TEXT NOT NULL DEFAULT ''"),
            ("date_of_birth", "TEXT NOT NULL DEFAULT ''"),
            ("address", "TEXT NOT NULL DEFAULT ''"),
            ("emergency_contact", "TEXT NOT NULL DEFAULT ''"),
            ("blood_group", "TEXT NOT NULL DEFAULT ''"),
            ("father_name", "TEXT NOT NULL DEFAULT ''"),
            ("mother_name", "TEXT NOT NULL DEFAULT ''"),
            ("photo_filename", "TEXT"),
        )
        for column, definition in user_migrations:
            if column not in user_columns:
                connection.execute(
                    f"ALTER TABLE users ADD COLUMN {column} {definition}"
                )

        legacy_users = connection.execute(
            """
            SELECT id FROM users
            WHERE patient_id IS NULL OR patient_id = ''
            """
        ).fetchall()
        for user in legacy_users:
            connection.execute(
                "UPDATE users SET patient_id = ? WHERE id = ?",
                (f"PAT-{user['id']:08d}", user["id"])
            )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS users_patient_id_unique
            ON users(patient_id)
            """
        )

        appointment_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(appointments)"
            )
        }
        if "doctor" not in appointment_columns:
            connection.execute(
                "ALTER TABLE appointments "
                "ADD COLUMN doctor TEXT NOT NULL DEFAULT 'Unassigned'"
            )
        if "fee" not in appointment_columns:
            connection.execute(
                "ALTER TABLE appointments "
                "ADD COLUMN fee REAL NOT NULL DEFAULT 200"
            )

        payment_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(payments)")
        }
        if "transaction_reference" not in payment_columns:
            connection.execute(
                "ALTER TABLE payments ADD COLUMN transaction_reference TEXT"
            )

        connection.commit()
    finally:
        connection.close()