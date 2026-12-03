"""Visual building blocks for academic desktop modules."""

from tkinter import ttk

import customtkinter as ctk

BACKGROUND = "#EEF4F3"
SURFACE = "#FFFFFF"
NAVY = "#102F37"
INK = "#173337"
MUTED = "#49666A"
BORDER = "#CDDFDA"
TEAL = "#086858"


def label(parent, text, size=13, bold=False, color=INK, **kwargs):
    return ctk.CTkLabel(
        parent, text=text, font=("Segoe UI", size, "bold" if bold else "normal"),
        text_color=color, anchor="w", **kwargs,
    )


def button(parent, text, command, primary=False, **kwargs):
    return ctk.CTkButton(
        parent, text=text, command=command, height=34, corner_radius=10,
        font=("Segoe UI", 13, "bold"), fg_color=TEAL if primary else "#E4F1ED",
        hover_color="#07564B" if primary else "#CCE4DD",
        text_color=SURFACE if primary else INK, **kwargs,
    )


def card(parent, **kwargs):
    return ctk.CTkFrame(
        parent, fg_color=SURFACE, border_color=BORDER, border_width=1, corner_radius=17, **kwargs,
    )


def header(parent, title, back):
    strip = ctk.CTkFrame(parent, fg_color=NAVY, corner_radius=18)
    strip.pack(fill="x", padx=17, pady=(12, 10))
    label(strip, title, 26, True, SURFACE).pack(side="left", padx=18, pady=12)
    button(strip, "Main menu", back, width=96).pack(side="right", padx=14)


def table(parent, columns, heights=8):
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    frame.pack(fill="both", expand=True, padx=12, pady=9)
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    style = ttk.Style(parent)
    style.configure(
        "Academic.Treeview", background=SURFACE, fieldbackground=SURFACE,
        foreground=INK, rowheight=29, font=("Segoe UI", 10),
    )
    style.configure("Academic.Treeview.Heading", foreground=INK, font=("Segoe UI", 10, "bold"))
    style.map("Academic.Treeview", background=[("selected", TEAL)], foreground=[("selected", SURFACE)])
    tree = ttk.Treeview(
        frame, columns=[key for key, _, _ in columns], show="headings",
        height=heights, selectmode="browse", style="Academic.Treeview",
    )
    for key, title, width in columns:
        tree.heading(key, text=title, anchor="w")
        tree.column(key, width=width, minwidth=min(55, width), anchor="w")
    tree.tag_configure("oddrow", background="#F2F8F6")
    for tag in ("total", "total_row", "section_title"):
        tree.tag_configure(tag, background="#DCEEE9", font=("Segoe UI", 10, "bold"))
    vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    return tree

