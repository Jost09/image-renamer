from tkinter import PhotoImage, ttk


BACKGROUND = "#f1f5fb"
SURFACE = "#ffffff"
INK = "#162744"
MUTED = "#536581"
BORDER = "#dbe4f0"
BLUE = "#164dd8"
PALE_BLUE = "#edf3ff"
AMBER = "#9a5600"
AMBER_FILL = "#fff1d0"
AMBER_LINE = "#d58a22"


def tree_checkboxes(parent, *, with_mixed=False):
    unchecked = PhotoImage(master=parent, width=16, height=16)
    unchecked.put(MUTED, to=(1, 1, 15, 15))
    unchecked.put(SURFACE, to=(2, 2, 14, 14))

    checked = PhotoImage(master=parent, width=16, height=16)
    checked.put(BLUE, to=(1, 1, 15, 15))
    for x, y in enumerate((7, 8, 9, 8, 7, 6, 5), start=4):
        checked.put(SURFACE, to=(x, y, x + 1, y + 2))
    images = {False: unchecked, True: checked}
    if with_mixed:
        mixed = PhotoImage(master=parent, width=16, height=16)
        mixed.put(BLUE, to=(1, 1, 15, 15))
        mixed.put(SURFACE, to=(4, 7, 12, 9))
        images[None] = mixed
    return images


def checkbox_row_at_click(event):
    tree = event.widget
    if tree.identify_element(event.x, event.y) == "image":
        return tree.identify_row(event.y)
    return None


def apply_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), foreground=INK, background=SURFACE)
    style.configure("Shell.TFrame", background=BACKGROUND)
    style.configure("Brand.TLabel", background=BACKGROUND, font=("Segoe UI", 22, "bold"))
    style.configure("Panel.TFrame", relief="solid", borderwidth=1, bordercolor=BORDER)
    style.configure("Heading.TLabel", font=("Segoe UI", 15, "bold"))
    style.configure("Step.TLabel", font=("Segoe UI", 10, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 9))
    style.configure("Count.TLabel", foreground=BLUE, background=PALE_BLUE, padding=(9, 4))
    style.configure("Info.TLabel", foreground="#254792", background=PALE_BLUE, padding=(10, 8))
    style.configure("Warning.TLabel", foreground="#754300", background=AMBER_FILL, padding=(10, 8))
    style.configure("Success.TLabel", foreground="#176044", background="#e7f7ef", padding=(10, 8))
    style.configure(
        "TButton", padding=(10, 4), relief="solid", borderwidth=1,
        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, background=SURFACE,
    )
    style.configure(
        "Action.TButton", foreground=BLUE, background=PALE_BLUE, bordercolor="#cfdefd",
        lightcolor="#cfdefd", darkcolor="#cfdefd",
    )
    style.map(
        "TButton",
        background=[("disabled", "#f1f4f8"), ("alternate", AMBER_FILL), ("pressed", "#dce8ff"), ("active", PALE_BLUE)],
        foreground=[("disabled", "#65748b"), ("alternate", AMBER)],
        bordercolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
        lightcolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
        darkcolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
    )
    style.configure(
        "Primary.TButton", background=BLUE, foreground=SURFACE, bordercolor=BLUE, lightcolor=BLUE,
        darkcolor=BLUE, padding=(12, 8), font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "Primary.TButton",
        background=[("disabled", "#e6ecf5"), ("pressed", "#123797"), ("active", "#1944ab")],
        foreground=[("disabled", MUTED)],
        bordercolor=[("disabled", "#e6ecf5"), ("focus", "#152d69")],
        lightcolor=[("disabled", "#e6ecf5"), ("focus", "#152d69")],
        darkcolor=[("disabled", "#e6ecf5"), ("focus", "#152d69")],
    )
    style.configure(
        "Workflow.TEntry", padding=(8, 5), bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
    )
    style.map(
        "Workflow.TEntry",
        fieldbackground=[("disabled", "#f1f4f8"), ("alternate", "#fff9eb")],
        bordercolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
        lightcolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
        darkcolor=[("alternate", AMBER_LINE), ("focus", BLUE)],
    )
    style.configure(
        "Preview.Treeview", rowheight=29, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
        fieldbackground=SURFACE,
    )
    style.configure(
        "Preview.Treeview.Heading", background="#e9f0fc", foreground=INK,
        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, font=("Segoe UI", 9, "bold"),
    )
    style.map("Preview.Treeview", background=[("selected", "#dce8ff")], foreground=[("selected", INK)])
    style.configure(
        "TScrollbar", background="#dae5f5", troughcolor="#f1f5fb", bordercolor=BORDER,
        lightcolor="#dae5f5", darkcolor="#dae5f5", arrowcolor=MUTED, arrowsize=12, gripcount=0,
    )
    style.map("TScrollbar", background=[("active", "#c4d5ee")])
    root.configure(background=BACKGROUND)
