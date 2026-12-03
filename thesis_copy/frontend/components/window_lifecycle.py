"""Shared shutdown for the desktop and kiosk root windows."""

import customtkinter as ctk


class ManagedWindow(ctk.CTk):
    def destroy(self):
        if getattr(self, "_shutting_down", False):
            return
        self._shutting_down = True

        # Tk destroys Python callback commands with their widgets. Cancel the
        # pending schedules first, leaving each widget to remove its commands.
        for callback in self.tk.splitlist(self.tk.call("after", "info")):
            self.tk.call("after", "cancel", callback)

        super().destroy()
