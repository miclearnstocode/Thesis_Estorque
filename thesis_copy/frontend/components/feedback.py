"""Route interactive database notices to the active desktop window."""

from threading import current_thread, main_thread
from tkinter import messagebox

from backend.feedback import set_feedback_handler


def connect_desktop_feedback(window):
    dialogs = {"error": messagebox.showerror, "warning": messagebox.showwarning, "info": messagebox.showinfo}

    def display(level, title, message):
        if current_thread() is not main_thread() or not window.winfo_exists():
            return False
        dialogs[level](title, message, parent=window)
        return True

    set_feedback_handler(display)

