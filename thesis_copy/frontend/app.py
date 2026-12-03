"""Desktop window, session navigation, and screen presentation."""

import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from PIL import Image
from tkinter import Canvas, messagebox

from frontend.pages import admin_screen
from frontend.pages import appraisal_screen
from frontend.pages import archive_screen
from frontend.pages import curriculum_screen
from frontend.pages import deans_list_screen
from frontend.pages import grade_screen
from frontend.pages import monitoring_screen
from frontend.pages import student_screen
from frontend.pages.loginform import LoginForm
from frontend.components.startup_view import StartupView
from frontend.components.window_lifecycle import ManagedWindow


MENU_BG = "#EEF4F3"
MENU_PAPER = "#FFFFFF"
MENU_INK = "#173337"
MENU_MUTED = "#49666A"
MENU_LINE = "#CDDFDA"
MENU_NAVY = "#102F37"
MENU_TEAL = "#086858"


class Application(ManagedWindow):
    def __init__(self):
        super().__init__()
        self.title("Computer Science • Capiz State University")
        scale = self._get_window_scaling()
        screen_width = int(self.winfo_screenwidth() / scale)
        screen_height = int(self.winfo_screenheight() / scale)
        width = min(1200, int(screen_width * 0.9))
        height = min(780, int(screen_height * 0.86))
        self.geometry(f"{width}x{height}")
        self.minsize(min(760, width), min(540, height))
        self.resizable(True, True)
        self.bind("<Escape>", self.exit_fullscreen)
        self.bind("<F11>", self.toggle_fullscreen)
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.current_screen = None
        self.load_images()
        self.show_login()

    def show_login(self):
        self.current_screen = None
        for widget in self.winfo_children():
            widget.destroy()
        self.login_frame = ctk.CTkFrame(self)
        self.login_frame.pack(expand=True, fill="both")
        self.login_form = LoginForm(
            self.login_frame,
            login_success_callback=self.login_success,
            admin_login_callback=self.admin_login_success,
        )

    def exit_fullscreen(self, event=None):
        if self.attributes("-fullscreen"):
            self.toggle_fullscreen()

    def load_images(self):
        """Load and store all images used in the application"""
        try:
            with Image.open(LoginForm.resource_path("pictures/department_logo.jpg")) as logo:
                self.dept_logo_image = ctk.CTkImage(light_image=logo.copy(), size=(82, 82))

        except Exception as e:
            print(f"Error loading images: {e}")

    def admin_login_success(self):
        """Handle successful admin login"""
        try:
            # Clear any existing widgets
            for widget in self.winfo_children():
                widget.destroy()
            
            # Create and show new admin screen
            self.admin_screen = admin_screen.AdminScreen(self, self)
            self.admin_screen.pack(fill="both", expand=True)
        except Exception as e:
            print(f"Error creating admin screen: {e}")
            messagebox.showerror("Error", f"Failed to load admin screen: {e}", parent=self)
            self.show_login()

    def login_success(self):
        self.login_frame.destroy()
        StartupView(self, on_success=self.show_main_menu, on_error=self.show_login)

    def show_main_menu(self):
        """Initialize and show the main menu."""
        self.current_screen = None
        try:
            # Clear any existing widgets
            for widget in self.winfo_children():
                widget.destroy()

            self.build_main_menu()
        except Exception as error:
            messagebox.showerror("Main menu", f"Could not open the main menu: {error}", parent=self)
            self.show_login()

    def build_main_menu(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.menu = ctk.CTkFrame(self, fg_color=MENU_BG, corner_radius=0)
        self.menu.grid(row=0, column=0, sticky="nsew")

        toolbar = ctk.CTkFrame(self.menu, fg_color=MENU_PAPER, corner_radius=17)
        toolbar.pack(fill="x", padx=20, pady=(14, 8))
        ctk.CTkLabel(
            toolbar, text="Capiz State University", text_color=MENU_INK,
            font=("Segoe UI", 17, "bold"),
        ).pack(side="left", padx=16, pady=9)
        self.create_window_controls(toolbar)

        body = ctk.CTkScrollableFrame(
            self.menu, fg_color=MENU_BG, corner_radius=0,
            scrollbar_button_color=MENU_LINE, scrollbar_button_hover_color="#A6C2B9",
        )
        body.pack(fill="both", expand=True, padx=(20, 11), pady=(0, 12))
        hero = ctk.CTkFrame(body, fg_color=MENU_NAVY, corner_radius=20, height=138)
        hero.pack(fill="x", pady=(3, 8))
        hero.pack_propagate(False)
        decoration = Canvas(hero, bg=MENU_NAVY, highlightthickness=0, borderwidth=0)
        decoration.place(relx=0.65, rely=0.10, relwidth=0.32, relheight=0.80)
        decoration.bind("<Configure>", self.draw_hero_art)
        if hasattr(self, "dept_logo_image"):
            logo_tile = ctk.CTkFrame(hero, fg_color=MENU_PAPER, corner_radius=15)
            logo_tile.pack(side="left", padx=(20, 14))
            ctk.CTkLabel(logo_tile, text="", image=self.dept_logo_image).pack(padx=7, pady=7)
        brand = ctk.CTkFrame(hero, fg_color=MENU_NAVY, corner_radius=0)
        brand.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(
            brand, text="Computer Studies Department", anchor="w",
            text_color="#9DD2CA", font=("Segoe UI", 13, "bold"),
        ).pack(fill="x")
        ctk.CTkLabel(
            brand, text="Bachelor of Science\nin Computer Science", justify="left", anchor="w",
            text_color=MENU_PAPER, font=("Segoe UI", 28, "bold"),
        ).pack(fill="x", pady=(1, 0))

        ctk.CTkLabel(
            body, text="Modules", anchor="w", text_color=MENU_INK,
            font=("Segoe UI", 21, "bold"),
        ).pack(fill="x", pady=(6, 4))
        self.navigation = ctk.CTkFrame(body, fg_color="transparent", corner_radius=0)
        self.navigation.pack(fill="x")
        self.menu_cards = []
        modules = (
            ("Students", "Student", "Search records and review enrollment", student_screen.StudentScreen, "student.png"),
            ("Grades", "Grade", "Encode, import, and review grades", grade_screen.GradeScreen, "grade.png"),
            ("Curriculum", "Curriculum", "View courses and prerequisites", curriculum_screen.CurriculumScreen, "curriculum2.png"),
            ("Appraisal", "Appraisal", "Review credits and course equivalencies", appraisal_screen.AppraisalScreen, "appraisal.png"),
            ("Archive", "Archive", "Find archived student records", archive_screen.ArchiveScreen, "archives.png"),
            ("Monitoring", "Monitoring", "Appraise students and export enrollment reports", monitoring_screen.MonitoringScreen, "summary.png"),
            ("Dean’s List", "Dean’s List", "View honors by school year and period", deans_list_screen.DeansListScreen, "summary.png"),
        )
        for label, screen_name, description, screen_class, icon_name in modules:
            self.add_module_card(label, screen_name, description, screen_class, icon_name)
        self.menu_columns = 0
        self.navigation.bind("<Configure>", self.layout_module_cards)
        self.layout_module_cards()

    @staticmethod
    def draw_hero_art(event):
        canvas = event.widget
        canvas.delete("pattern")
        x = event.width * 0.85
        y = event.height * 0.55
        for radius in range(18, max(19, int(event.width * 0.55)), 17):
            canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                outline="#28505A", width=1, tags="pattern",
            )

    def add_module_card(self, label, screen_name, description, screen_class, icon_name):
        card = ctk.CTkFrame(self.navigation, fg_color=MENU_PAPER, corner_radius=16,
                            border_width=1, border_color=MENU_LINE, height=92)
        card.grid_columnconfigure(1, weight=1)
        card.grid_rowconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)
        badge = ctk.CTkFrame(card, fg_color="#E4F1ED", corner_radius=11)
        badge.grid(row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
        try:
            with Image.open(LoginForm.resource_path(f"icons/{icon_name}")) as source:
                icon = ctk.CTkImage(light_image=source.copy(), size=(27, 27))
        except OSError:
            icon = None
        ctk.CTkLabel(
            badge, image=icon, text="" if icon else label[0],
            width=42, height=42, text_color=MENU_TEAL, font=("Segoe UI", 18, "bold"),
        ).pack()
        title = ctk.CTkLabel(
            card, text=label, text_color=MENU_INK, font=("Segoe UI", 16, "bold"), anchor="w",
        )
        title.grid(row=0, column=1, sticky="sw", pady=(9, 0))
        subtitle = ctk.CTkLabel(
            card, text=description, text_color=MENU_MUTED, font=("Segoe UI", 12),
            anchor="w", justify="left", wraplength=160,
        )
        subtitle.grid(row=1, column=1, sticky="nw", pady=(0, 8))

        def open_module(event=None):
            self.show_screen(screen_class, screen_name)

        arrow = ctk.CTkButton(
            card, text="›", command=open_module, width=28, height=31, corner_radius=8,
            font=("Segoe UI", 22), fg_color="#E4F1ED", hover_color="#CCE4DD", text_color=MENU_TEAL,
        )
        arrow.grid(row=0, column=2, rowspan=2, padx=(6, 11))
        for widget in (card, badge, title, subtitle, *badge.winfo_children()):
            widget.bind("<Button-1>", open_module)
        self.menu_cards.append((card, subtitle))

    def layout_module_cards(self, event=None):
        width = self.navigation.winfo_width() / self.navigation._get_widget_scaling()
        columns = 3 if width >= 890 else 2
        if columns != self.menu_columns:
            self.menu_columns = columns
            for column in range(3):
                self.navigation.grid_columnconfigure(
                    column, weight=int(column < columns), uniform="modules" if column < columns else "",
                )
            for index, (card, _) in enumerate(self.menu_cards):
                row, column = divmod(index, columns)
                card.grid(row=row, column=column, sticky="nsew", padx=(0, 8), pady=(0, 8))
        wrap = max(120, int(width / columns) - 128)
        for _, subtitle in self.menu_cards:
            if subtitle.cget("wraplength") != wrap:
                subtitle.configure(wraplength=wrap)

    def show_screen(self, screen_class, screen_name):
        if self.current_screen is not None:
            self.current_screen.destroy()
            self.current_screen = None

        self.menu.grid_remove()
        loading = None
        if screen_name == "Grade":
            loading = ctk.CTkFrame(self, fg_color="white")
            loading.grid(row=0, column=0, sticky="nsew")
            label = ctk.CTkLabel(loading, text="Loading Grades Module")
            label.place(relx=0.5, rely=0.5, anchor="center")

        def mount_screen():
            existing_widgets = set(self.winfo_children())
            try:
                screen = screen_class(self)
                screen.grid(row=0, column=0, sticky="nsew")
                self.current_screen = screen
            except Exception as error:
                for widget in set(self.winfo_children()) - existing_widgets:
                    widget.destroy()
                self.menu.grid()
                messagebox.showerror("Loading Error", f"Could not open {screen_name}: {error}", parent=self)
            finally:
                if loading is not None and loading.winfo_exists():
                    loading.destroy()

        if loading is None:
            mount_screen()
        else:
            loading.after(30, mount_screen)

    def create_window_controls(self, toolbar):
        ctk.CTkButton(
            toolbar, text="Log out", command=self.logout, width=76, height=31, corner_radius=10,
            font=("Segoe UI", 13, "bold"), fg_color="#E4F1ED", text_color=MENU_NAVY,
            hover_color="#CCE4DD",
        ).pack(side="right", padx=(0, 9), pady=8)

    def logout(self):
        dialog = CTkMessagebox(
            title="Logout", message="Are you sure you want to logout?",
            icon="question", option_1="Yes", option_2="No",
        )
        if dialog.get() == "Yes":
            self.show_login()

    def toggle_fullscreen(self, event=None):
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))
