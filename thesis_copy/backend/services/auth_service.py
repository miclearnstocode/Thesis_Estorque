"""Account authentication and registration for the desktop application."""

import hashlib
import hmac
import os
import re
import sys

from backend.data.database import DatabaseHandler, read_database_config


PBKDF2_ROUNDS = 600_000


def hash_password(password, salt=None):
    if salt is None:
        salt = os.urandom(32).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS).hex()
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${digest}", salt


def verify_password(password, stored_hash, salt):
    if stored_hash.startswith("pbkdf2_sha256$"):
        _, rounds, expected = stored_hash.split("$", 2)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
        return hmac.compare_digest(digest, expected)
    return hmac.compare_digest(hashlib.sha256((password + salt).encode()).hexdigest(), stored_hash)


def authenticate(email, password):
    if not getattr(sys, "frozen", False):
        configuration = read_database_config()
        admin = configuration["development_admin"] if configuration.has_section("development_admin") else {}
        if admin.get("email") == email and hmac.compare_digest(password.encode(), admin.get("password", "").encode()):
            return "admin"

    database = DatabaseHandler()
    try:
        user = database.get_user_by_email(email)
        if not user:
            return "invalid"
        if not verify_password(password, user["password"], user["salt"]):
            return "invalid"
        if not user["is_active"]:
            return "inactive"
        database.record_user_login(user["id"])
        return "admin" if user["role"].casefold() == "admin" else "user"
    finally:
        database.close_db_connection()


def register_account(name, email, password, confirmation):
    if not name:
        raise ValueError("Name is required")
    if not all(character.isalpha() or character.isspace() for character in name):
        raise ValueError("Name can only contain letters and spaces")
    if len(name.split()) < 2:
        raise ValueError("Please enter your full name")
    if not all((email, password, confirmation)):
        raise ValueError("All fields are required")
    if password != confirmation:
        raise ValueError("Passwords do not match")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Invalid email format")
    if not any(character.isupper() for character in password):
        raise ValueError("Password must contain at least one uppercase letter")
    if not any(character.isdigit() for character in password):
        raise ValueError("Password must contain at least one number")
    if not password.isalnum():
        raise ValueError("Password must not contain special characters")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")

    database = DatabaseHandler()
    try:
        if database.get_user_by_email(email):
            raise ValueError("Email already registered")
        hashed_password, salt = hash_password(password)
        if not database.save_user(
            id=None,  # MySQL assigns the account ID.
            email=email,
            hashed_password=hashed_password,
            salt=salt,
            username=name,
        ):
            raise RuntimeError("Could not save the account")
    finally:
        database.close_db_connection()
