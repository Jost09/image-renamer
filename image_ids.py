import sqlite3
import tkinter as tk
from contextlib import closing, contextmanager
from tkinter import messagebox, simpledialog, ttk

from image_detection import design_sort_key, design_title


MAX_ID = 999_999
NEW_ID = "Asignar nuevo"


def format_id(value):
    return f"{value:06d}"


def plan_design_ids(designs, start, reused, registered):
    previous_ids = set(reused.values())
    if len(previous_ids) != len(reused):
        raise ValueError("Elige un ID anterior distinto para cada diseño del lote.")
    if not previous_ids <= registered:
        raise ValueError("Elige un ID anterior del registro.")

    assignments = reused.copy()
    new_designs = sorted(set(designs) - reused.keys(), key=design_sort_key)
    if not new_designs:
        return assignments

    start = start.strip()
    if not (1 <= len(start) <= 6 and start.isascii() and start.isdecimal() and int(start) > 0):
        raise ValueError("Escribe un ID inicial entre 000001 y 999999.")
    next_id = int(start)

    for design in new_designs:
        while next_id in registered:
            next_id += 1
        if next_id > MAX_ID:
            raise ValueError("No quedan suficientes IDs libres desde el valor inicial.")
        assignments[design] = next_id
        next_id += 1

    return assignments


class IdRegistry:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                f"CREATE TABLE IF NOT EXISTS design_ids (id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND {MAX_ID}))"
            )
            yield connection

    def registered_ids(self):
        with self.transaction() as connection:
            return {row[0] for row in connection.execute("SELECT id FROM design_ids")}

    def register(self, new_ids):
        with self.transaction() as connection:
            connection.executemany("INSERT INTO design_ids (id) VALUES (?)", ((value,) for value in new_ids))


class BatchIdsDialog(simpledialog.Dialog):
    def __init__(self, parent, designs, assignments, registry, registered):
        self.designs = tuple(sorted(designs, key=design_sort_key))
        self.reused = assignments.copy()
        self.registry = registry
        self.registered = registered
        self.start = tk.StringVar(parent, "")
        super().__init__(parent, "IDs del lote")

    def body(self, body):
        start_row = ttk.Frame(body)
        start_row.pack(fill="x", pady=(4, 8))
        ttk.Label(start_row, text="ID inicial para diseños nuevos").pack(side="left", padx=(0, 10))
        start_field = ttk.Entry(start_row, textvariable=self.start, width=10)
        start_field.pack(side="left")
        self.suggestion_button = ttk.Button(
            start_row, command=lambda: self.start.set(self.suggested_start), style="Action.TButton",
        )
        self.suggestion_button.pack(side="left", padx=(10, 0))
        ttk.Label(body, text="Los diseños nuevos se numeran en el orden de la tabla y saltan los IDs registrados.").pack(
            anchor="w", pady=(0, 8),
        )

        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        self.rows = ttk.Treeview(
            table, columns=("source", "id"), selectmode="browse", height=min(len(self.designs), 9),
        )
        for column, title, width in (("#0", "Diseño", 150), ("source", "Asignación", 150), ("id", "ID", 110)):
            self.rows.heading(column, text=title, anchor="w")
            self.rows.column(column, width=width, stretch=False)
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.rows.yview)
        self.rows.configure(yscrollcommand=scrollbar.set)
        self.rows.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        for index, design in enumerate(self.designs):
            self.rows.insert("", "end", iid=str(index), text=design_title(design))

        reuse_row = ttk.Frame(body)
        reuse_row.pack(fill="x", pady=(8, 4))
        ttk.Label(reuse_row, text="ID del diseño seleccionado").pack(side="left", padx=(0, 10))
        self.choice = ttk.Combobox(reuse_row, state="readonly", width=17)
        self.choice.pack(side="left")
        self.refresh_registered_options()
        self.choice.bind("<<ComboboxSelected>>", self.choose_id)
        self.rows.bind("<<TreeviewSelect>>", self.select_design)
        self.rows.selection_set("0")
        self.rows.focus("0")
        self.select_design()

        self.status = ttk.Label(body, wraplength=410)
        self.status.pack(anchor="w")
        return start_field

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Cancelar", command=self.cancel).pack(side="right")
        self.confirm_button = ttk.Button(actions, text="Confirmar IDs", command=self.ok)
        self.confirm_button.pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Escape>", self.cancel)
        self.start_trace = self.start.trace_add("write", self.update_preview)
        self.update_preview()

    def destroy(self):
        self.start.trace_remove("write", self.start_trace)
        super().destroy()

    def refresh_registered_options(self):
        next_id = max(self.registered, default=0) + 1
        self.suggested_start = format_id(next_id) if next_id <= MAX_ID else ""
        self.suggestion_button.configure(
            text=f"Usar ID sugerido ({self.suggested_start})" if self.suggested_start else "Sin ID sugerido",
        )
        self.choice.configure(values=(NEW_ID, *(format_id(value) for value in sorted(self.registered))))

    def select_design(self, event=None):
        selection = self.rows.selection()
        if not selection:
            self.choice.set("")
            self.choice.state(["disabled"])
            return

        value = self.reused.get(self.designs[int(selection[0])])
        self.choice.set(NEW_ID if value is None else format_id(value))
        self.choice.state(["!disabled"])

    def choose_id(self, event):
        design = self.designs[int(self.rows.selection()[0])]
        choice = self.choice.get()
        if choice == NEW_ID:
            self.reused.pop(design, None)
        else:
            self.reused[design] = int(choice)
        self.update_preview()

    def update_preview(self, *_):
        can_use_suggestion = self.suggested_start and len(self.reused) < len(self.designs)
        self.suggestion_button.state(["!disabled"] if can_use_suggestion else ["disabled"])
        try:
            self.preview = plan_design_ids(self.designs, self.start.get(), self.reused, self.registered)
        except ValueError as error:
            self.preview = None
            self.status.configure(text=str(error))
            self.confirm_button.state(["disabled"])
        else:
            self.status.configure(text="")
            self.confirm_button.state(["!disabled"])

        for index, design in enumerate(self.designs):
            value = (self.preview or self.reused).get(design)
            source = "Anterior" if design in self.reused else "Nuevo"
            self.rows.item(str(index), values=(source, "" if value is None else format_id(value)))

    def validate(self):
        if self.preview is None:
            return False

        new_ids = set(self.preview.values()) - self.registered
        try:
            if new_ids:
                self.registry.register(new_ids)
        except sqlite3.IntegrityError:
            try:
                self.registered = self.registry.registered_ids()
            except (OSError, sqlite3.Error):
                self.status.configure(text="No se pudo actualizar el registro de IDs.")
                return False
            self.refresh_registered_options()
            self.update_preview()
            messagebox.showwarning(
                "IDs del lote", "Se registraron IDs en otra ventana. Revisa la asignación actualizada.", parent=self,
            )
            return False
        except (OSError, sqlite3.Error):
            self.status.configure(text="No se pudieron guardar los IDs. Vuelve a intentarlo.")
            return False

        self.result = self.preview
        return True
