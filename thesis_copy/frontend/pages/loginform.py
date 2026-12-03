"""Desktop sign-in and account registration views."""

import logging
import math
import re
from time import monotonic
from tkinter import Canvas, messagebox

import customtkinter as ctk
from PIL import Image

from backend.services.auth_service import authenticate, register_account
from frontend.assets import resource_path


NAVY = "#102F37"
WHITE = "#FFFFFF"
INK = "#182E32"
MUTED = "#52676A"
TEAL = "#086858"
TEAL_HOVER = "#075447"
FIELD = "#F7FAF9"
BORDER = "#C4D2CE"
ERROR = "#AA302B"
FONT = "Segoe UI"


class LoginForm(ctk.CTkFrame):
    def __init__(self, master, login_success_callback=None, admin_login_callback=None):
        super().__init__(master, fg_color=WHITE, corner_radius=0)
        self.pack(fill="both", expand=True)
        self.login_success_callback = login_success_callback
        self.admin_login_callback = admin_login_callback
        self.failed_attempts = []
        self.lockout_until = 0
        self.countdown = None
        self.page = "login"

        self.brand = ctk.CTkFrame(self, fg_color=NAVY, corner_radius=0)
        self.brand_canvas = Canvas(self.brand, bg=NAVY, borderwidth=0, highlightthickness=0)
        self.brand_canvas.place(relwidth=1, relheight=1)
        self.brand_canvas.bind("<Configure>", self.draw_brand_art)
        self.build_brand()

        self.panel = ctk.CTkFrame(self, fg_color=WHITE, corner_radius=0)
        self.form = ctk.CTkScrollableFrame(
            self.panel, fg_color=WHITE, corner_radius=0, border_width=0,
            scrollbar_button_color=BORDER, scrollbar_button_hover_color=MUTED,
        )
        self.status = None
        self.subtitle = None
        self.form.bind("<Configure>", self.size_form)
        self.form.place(relx=0.5, rely=0.5, anchor="center")
        self.bind("<Configure>", self.layout)
        self.panel.bind("<Configure>", self.size_form)
        self.show_login()

    resource_path = staticmethod(resource_path)

    @staticmethod
    def font(size, weight="normal"):
        return ctk.CTkFont(family=FONT, size=size, weight=weight)

    def build_brand(self):
        identity = ctk.CTkFrame(self.brand, fg_color=NAVY, corner_radius=0)
        identity.place(x=44, y=34)
        with Image.open(self.resource_path("Image/Capiz_State_University 2.png")) as seal:
            self.seal = ctk.CTkImage(light_image=seal.convert("RGBA"), size=(34, 39))
        ctk.CTkLabel(identity, text="", image=self.seal).pack(side="left", padx=(0, 12))
        ctk.CTkLabel(
            identity, text="Capiz State University", font=self.font(17, "bold"),
            text_color=WHITE, anchor="w",
        ).pack(side="left")
        self.identity = identity

        self.brand_title = ctk.CTkFrame(self.brand, fg_color=NAVY, corner_radius=0)
        self.brand_title.place(relx=0, rely=0.46, x=44, anchor="w")
        ctk.CTkFrame(self.brand_title, width=32, height=3, fg_color="#F1C776").pack(anchor="w", pady=(0, 20))
        ctk.CTkLabel(
            self.brand_title, text="Student appraisal\nand monitoring",
            font=self.font(37, "bold"), text_color=WHITE, justify="left", anchor="w",
        ).pack(anchor="w")
        self.department = ctk.CTkLabel(
            self.brand, text="Computer Studies Department", fg_color=NAVY,
            text_color="#BFD4D0", font=self.font(14), anchor="w",
        )
        self.department.place(x=44, rely=1, y=-35, anchor="sw")

    def draw_brand_art(self, event):
        canvas = self.brand_canvas
        canvas.delete("brand_art")
        x = event.width * 0.92
        y = event.height * 0.9
        step = max(18, event.width / 17)
        for ring in range(1, 10):
            radius = step * ring
            canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                outline="#23515A", width=1, tags="brand_art",
            )

    def layout(self, event):
        compact = self.winfo_width() / self._get_widget_scaling() < 860
        if compact:
            brand_height = min(0.35, 72 * self._get_widget_scaling() / max(1, self.winfo_height()))
            self.brand.place(x=0, y=0, relwidth=1, relheight=brand_height)
            self.identity.place(x=22, rely=0.5, y=0, anchor="w")
            self.brand_title.place_forget()
            self.department.place_forget()
            self.panel.place(relx=0, rely=brand_height, relwidth=1, relheight=1 - brand_height)
        else:
            self.brand.place(relx=0, rely=0, relwidth=0.43, relheight=1)
            self.identity.place(x=44, y=34, rely=0, anchor="nw")
            self.brand_title.place(relx=0, rely=0.46, x=44, anchor="w")
            self.department.place(x=44, rely=1, y=-35, anchor="sw")
            self.panel.place(relx=0.43, rely=0, relwidth=0.57, relheight=1)
        self.size_form()

    def size_form(self, event=None):
        scale = self._get_widget_scaling()
        width = min(384, max(180, int(self.panel.winfo_width() / scale) - 44))
        available_height = max(120, int(self.panel.winfo_height() / scale) - 28)
        content_height = max(1, math.ceil(self.form.winfo_reqheight() / scale))
        scroll_color = BORDER if content_height > available_height else WHITE
        self.form.configure(
            width=width, height=min(content_height, available_height),
            scrollbar_button_color=scroll_color,
            scrollbar_button_hover_color=MUTED if scroll_color == BORDER else WHITE,
        )
        if self.status is not None:
            self.status.configure(wraplength=width - 12)
        if self.subtitle is not None:
            self.subtitle.configure(wraplength=width - 12)

    def reset_form(self, page):
        self.page = page
        self.status = None
        self.subtitle = None
        for widget in self.form.winfo_children():
            widget.destroy()
        self.form.master.yview_moveto(0)
        self.after_idle(self.size_form)

    def label(self, parent, text, size=14, color=INK, weight="normal", **kwargs):
        return ctk.CTkLabel(
            parent, text=text, font=self.font(size, weight), text_color=color,
            anchor="w", justify="left", **kwargs,
        )

    def header(self, title, subtitle):
        self.label(self.form, title, 35, weight="bold").pack(fill="x")
        self.subtitle = self.label(self.form, subtitle, 14, MUTED, wraplength=338)
        self.subtitle.pack(fill="x", pady=(4, 20))

    def field(self, title, placeholder, password=False):
        self.label(self.form, title, 14, weight="bold").pack(fill="x", pady=(0, 3))
        row = ctk.CTkFrame(self.form, fg_color="transparent")
        row.pack(fill="x", pady=(0, 10))
        entry = ctk.CTkEntry(
            row, height=42, corner_radius=8, border_width=1, border_color=BORDER,
            fg_color=FIELD, text_color=INK, placeholder_text_color=MUTED,
            font=self.font(14), placeholder_text=placeholder, show="•" if password else "",
        )
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<FocusIn>", lambda _: self.focus_field(row, entry))
        entry.bind("<FocusOut>", lambda _: entry.configure(border_color=BORDER))
        if password:
            def toggle():
                hidden = entry.cget("show") != ""
                entry.configure(show="" if hidden else "•")
                button.configure(text="Hide" if hidden else "Show")

            button = ctk.CTkButton(
                row, text="Show", command=toggle, width=60, height=42, corner_radius=8,
                fg_color=FIELD, hover_color="#E3EFEB", text_color=TEAL,
                border_width=1, border_color=BORDER, font=self.font(13, "bold"),
            )
            button.pack(side="right", padx=(8, 0))
        return entry

    def focus_field(self, row, entry):
        entry.configure(border_color=TEAL)
        canvas = self.form.master
        top = canvas.canvasy(0)
        bottom = top + canvas.winfo_height()
        y = row.winfo_y()
        if y < top or y + row.winfo_height() > bottom:
            canvas.yview_moveto(max(0, y - 30) / max(1, self.form.winfo_height()))

    def form_actions(self, text, command, prompt, link, switch):
        self.status = self.label(self.form, "", 13, ERROR, wraplength=350)
        self.status.pack(fill="x", pady=(0, 5))
        self.submit_button = ctk.CTkButton(
            self.form, text=text, command=command, height=44, corner_radius=8,
            fg_color=TEAL, hover_color=TEAL_HOVER, text_color=WHITE, font=self.font(15, "bold"),
        )
        self.submit_button.pack(fill="x")
        ctk.CTkFrame(self.form, height=1, fg_color="#DCE6E3").pack(fill="x", pady=(18, 8))
        footer = ctk.CTkFrame(self.form, fg_color="transparent")
        footer.pack(anchor="w")
        self.label(footer, prompt, 13, MUTED).pack(side="left")
        ctk.CTkButton(
            footer, text=link, command=switch, width=75, height=30, corner_radius=6,
            fg_color="transparent", hover_color="#E3EFEB", text_color=TEAL,
            font=self.font(13, "bold"),
        ).pack(side="left", padx=(6, 0))

    def show_login(self, email=""):
        self.reset_form("login")
        self.header("Sign in", "Use your account to access the system.")
        self.email_entry = self.field("Email", "name@example.com")
        self.password_entry = self.field("Password", "Enter your password", password=True)
        self.form_actions(
            "Sign in", self.validate_login, "New to the system?",
            "Create an account", self.show_registration,
        )
        if email:
            self.email_entry.insert(0, email)
        self.email_entry.bind("<Return>", lambda _: self.password_entry.focus_set())
        self.password_entry.bind("<Return>", lambda _: self.validate_login())
        self.email_entry.focus_set()
        if self.lockout_until > monotonic():
            self.update_countdown()

    def show_registration(self):
        email = self.email_entry.get().strip()
        if self.countdown is not None:
            self.after_cancel(self.countdown)
            self.countdown = None
        self.reset_form("registration")
        self.header("Create an account", "An administrator must approve new accounts.")
        self.name_entry = self.field("Full name", "Enter your full name")
        self.email_entry = self.field("Email", "name@example.com")
        self.password_entry = self.field("Password", "Create a password", password=True)
        self.label(
            self.form, "8+ letters or numbers, with an uppercase letter and a number.",
            12, MUTED, wraplength=345,
        ).pack(fill="x", pady=(0, 8))
        self.confirm_entry = self.field("Confirm password", "Repeat your password", password=True)
        self.form_actions(
            "Create account", self.register_user, "Already have an account?",
            "Sign in", lambda: self.show_login(self.email_entry.get().strip()),
        )
        if email:
            self.email_entry.insert(0, email)
        for entry, next_entry in (
            (self.name_entry, self.email_entry),
            (self.email_entry, self.password_entry),
            (self.password_entry, self.confirm_entry),
        ):
            entry.bind("<Return>", lambda _, target=next_entry: target.focus_set())
        self.confirm_entry.bind("<Return>", lambda _: self.register_user())
        self.name_entry.focus_set()

    def validate_login(self):
        if monotonic() < self.lockout_until:
            return
        email = self.email_entry.get().strip()
        password = self.password_entry.get()
        if not email or not password:
            self.status.configure(text="Enter your email and password.")
            (self.email_entry if not email else self.password_entry).focus_set()
            return
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            self.status.configure(text="Enter a valid email address.")
            self.email_entry.focus_set()
            return
        try:
            result = authenticate(email, password)
        except Exception:
            logging.exception("Login failed")
            self.status.configure(text="Could not connect to the account database.")
            return
        if result == "inactive":
            self.status.configure(text="Your account is awaiting administrator approval.")
            return
        if result in ("admin", "user"):
            self.failed_attempts.clear()
            self.lockout_until = 0
            callback = self.admin_login_callback if result == "admin" else self.login_success_callback
            if callback:
                callback()
            elif result == "user":
                self.master.destroy()
            return

        now = monotonic()
        self.failed_attempts = [attempt for attempt in self.failed_attempts if now - attempt < 60]
        self.failed_attempts.append(now)
        remaining = 5 - len(self.failed_attempts)
        if remaining > 0:
            self.status.configure(text=f"Invalid email or password. Attempts remaining: {remaining}.")
        else:
            self.lockout_until = now + 900
            self.update_countdown()

    def update_countdown(self):
        seconds_left = max(0, math.ceil(self.lockout_until - monotonic()))
        if seconds_left:
            minutes, seconds = divmod(seconds_left, 60)
            self.submit_button.configure(state="disabled")
            self.status.configure(text=f"Too many attempts. Try again in {minutes:02}:{seconds:02}.")
            self.countdown = self.after(1000, self.update_countdown)
        else:
            self.countdown = None
            self.submit_button.configure(state="normal")
            self.status.configure(text="You can try signing in again.")

    def register_user(self):
        email = self.email_entry.get().strip()
        try:
            register_account(
                self.name_entry.get().strip(), email, self.password_entry.get(), self.confirm_entry.get(),
            )
        except ValueError as error:
            self.status.configure(text=str(error))
            return
        except Exception:
            logging.exception("Registration failed")
            self.status.configure(text="Could not save the account. Please try again.")
            return
        messagebox.showinfo(
            "Account created", "You can sign in once an administrator approves your account.",
            parent=self.winfo_toplevel(),
        )
        self.show_login(email)

    def destroy(self):
        if self.countdown is not None:
            self.after_cancel(self.countdown)
        super().destroy()

