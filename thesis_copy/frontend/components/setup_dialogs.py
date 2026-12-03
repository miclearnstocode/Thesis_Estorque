"""Administrator prompts for the Windows installer."""

import re

from backend.local_database_setup import provision_local_database, remove_local_service


def ask_for_first_admin(parent):
    from tkinter import simpledialog, messagebox

    email = simpledialog.askstring("Create administrator", "Enter the first administrator’s email address.", parent=parent)
    if email is None:
        raise RuntimeError("Administrator setup was cancelled. Run the installer again to finish setup.")
    email = email.strip()
    if len(email) > 100 or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is None:
        raise ValueError("Enter a valid administrator email address.")
    while True:
        password = simpledialog.askstring("Create administrator", "Choose a password of at least 12 characters.", show="*", parent=parent)
        if password is None:
            raise RuntimeError("Administrator setup was cancelled. Run the installer again to finish setup.")
        if len(password) < 12:
            messagebox.showwarning("Create administrator", "Use at least 12 characters.", parent=parent)
            continue
        confirmation = simpledialog.askstring("Create administrator", "Enter the password again.", show="*", parent=parent)
        if confirmation is None:
            raise RuntimeError("Administrator setup was cancelled. Run the installer again to finish setup.")
        if password == confirmation:
            return email, password
        messagebox.showwarning("Create administrator", "The passwords do not match.", parent=parent)


def run_setup_mode(mode, app_dir):
    from tkinter import Tk, messagebox

    root = Tk()
    root.withdraw()
    try:
        if mode == "--provision-local-database":
            provision_local_database(app_dir, lambda: ask_for_first_admin(root))
        else:
            remove_local_service()
    except Exception as error:
        messagebox.showerror("Computer Studies setup", str(error), parent=root)
        return 1
    finally:
        root.destroy()
    return 0

