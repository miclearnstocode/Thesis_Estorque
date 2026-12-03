"""Show database readiness progress on the Tk event loop."""

from concurrent.futures import Future
from threading import Thread
from tkinter import messagebox

import customtkinter as ctk

from backend.startup_checks import check_database


class StartupView(ctk.CTkFrame):
    def __init__(self, master, on_success, on_error):
        super().__init__(master)
        self.on_success = on_success
        self.on_error = on_error
        self.pack(expand=True, fill="both")

        ctk.CTkLabel(self, text="Checking database connection…").place(
            relx=0.5, rely=0.46, anchor="center"
        )
        self.progress = ctk.CTkProgressBar(self, mode="indeterminate")
        self.progress.place(relx=0.5, rely=0.52, anchor="center")
        self.progress.start()

        self.check = Future()
        Thread(target=self.run_check, daemon=True).start()
        self.poll_id = self.after(100, self.poll_check)

    def run_check(self):
        try:
            check_database()
        except Exception as error:
            self.check.set_exception(error)
        else:
            self.check.set_result(None)

    def poll_check(self):
        self.poll_id = None
        if not self.check.done():
            self.poll_id = self.after(100, self.poll_check)
            return

        error = self.check.exception()
        self.destroy()
        if error is None:
            self.on_success()
        else:
            messagebox.showerror("System Initialization Error", str(error), parent=self.master)
            self.on_error()

    def destroy(self):
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None
        self.progress.stop()
        super().destroy()
