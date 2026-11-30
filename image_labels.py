import json
import os
import tkinter as tk
from dataclasses import dataclass, field, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from tkinter import messagebox, simpledialog, ttk


DEFAULT_OPTIONS = (
    "non-private", "full-private", "semi-private",
    "semi-private recessed grip", "semi-private t handle",
    "black", "grey", "white",
)


def label_settings_path():
    local_data = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    return local_data / "ImageRenamer" / "distintivos.json"


@dataclass(frozen=True)
class LabelPreferences:
    options: tuple[str, ...] = DEFAULT_OPTIONS
    suggestions: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()

        if not isinstance(data, dict):
            raise ValueError("Configuración de distintivos inválida")
        options = data.get("options", list(DEFAULT_OPTIONS))
        suggestions = data.get("suggestions", {})
        if not isinstance(options, list) or not all(isinstance(value, str) for value in options):
            raise ValueError("Lista de distintivos inválida")
        if not isinstance(suggestions, dict) or not all(
            isinstance(value, str) for value in suggestions.values()
        ):
            raise ValueError("Equivalencias de distintivos inválidas")
        return cls(tuple(options), suggestions)

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False)
        temporary_path = Path(temporary.name)
        try:
            with temporary:
                json.dump({"options": self.options, "suggestions": self.suggestions}, temporary,
                          ensure_ascii=False, indent=2)
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


class LabelDialog(simpledialog.Dialog):
    def __init__(self, parent, title, preferences, settings_path):
        self.preferences = preferences
        self.settings_path = settings_path
        super().__init__(parent, title)

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Cancelar", command=self.cancel).pack(side="right")
        ttk.Button(actions, text=self.accept_text, command=self.ok).pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Escape>", self.cancel)

    def save_preferences(self, preferences):
        if preferences != self.preferences:
            try:
                preferences.save(self.settings_path)
            except OSError:
                messagebox.showerror(
                    "Distintivos", "No se pudo guardar la configuración de distintivos.", parent=self,
                )
                return False
            self.preferences = preferences
        return True


class LabelOptionsDialog(LabelDialog):
    accept_text = "Guardar lista"

    def body(self, body):
        ttk.Label(body, text="Escribe un valor por línea para mostrarlo en la lista del lote.").pack(
            anchor="w", pady=(3, 8)
        )
        editor_frame = ttk.Frame(body)
        editor_frame.pack(fill="both", expand=True)
        self.editor = tk.Text(editor_frame, width=58, height=10, wrap="word", undo=True)
        scrollbar = ttk.Scrollbar(editor_frame, orient="vertical", command=self.editor.yview)
        self.editor.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.editor.pack(side="left", fill="both", expand=True)
        self.editor.insert("1.0", "\n".join(self.preferences.options))
        return self.editor

    def validate(self):
        lines = self.editor.get("1.0", "end-1c").splitlines()
        options = tuple(dict.fromkeys(line.strip() for line in lines if line.strip()))
        return self.save_preferences(replace(self.preferences, options=options))


class BatchLabelsDialog(LabelDialog):
    accept_text = "Confirmar distintivos"

    def __init__(self, parent, suffixes, preferences, settings_path):
        self.suffixes = suffixes
        self.fields = {}
        super().__init__(parent, "Distintivos del lote", preferences, settings_path)

    def body(self, body):
        header = ttk.Frame(body)
        header.pack(fill="x", pady=(4, 10))
        ttk.Label(header, text="Elige un valor o escribe un distintivo para cada sufijo.").pack(
            side="left", padx=(0, 12)
        )
        ttk.Button(header, text="Configurar lista…", command=self.edit_options).pack(side="right")

        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(table, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        rows = ttk.Frame(self.canvas)
        rows.columnconfigure(1, weight=1)
        window = self.canvas.create_window((0, 0), window=rows, anchor="nw")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(window, width=event.width))
        rows.bind("<Configure>", lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", self.scroll_rows)

        for row, (key, suffix) in enumerate(self.suffixes.items()):
            ttk.Label(rows, text=f"«{suffix}»" if suffix else "Sin sufijo", wraplength=180).grid(
                row=row, column=0, sticky="w", padx=(0, 16), pady=4,
            )
            field = ttk.Combobox(rows, values=self.preferences.options, width=34)
            field.set(self.preferences.suggestions.get(key, ""))
            field.grid(row=row, column=1, sticky="ew", pady=4, padx=(0, 4))
            field.bind("<FocusIn>", self.scroll_to_field)
            field.bind("<MouseWheel>", self.scroll_rows)
            self.fields[key] = field

        rows.update_idletasks()
        height = rows.winfo_reqheight()
        self.canvas.configure(height=min(height, 260))
        if height > 260:
            scrollbar.pack(side="right", fill="y")
        return next(iter(self.fields.values()))

    def scroll_rows(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def scroll_to_field(self, event):
        field = event.widget
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        y = field.winfo_y()
        height = field.master.winfo_height()
        if y < top:
            self.canvas.yview_moveto(y / height)
        elif y + field.winfo_height() > bottom:
            self.canvas.yview_moveto((top + y + field.winfo_height() - bottom) / height)

    def edit_options(self):
        dialog = LabelOptionsDialog(self, "Lista de distintivos", self.preferences, self.settings_path)
        self.grab_set()
        self.preferences = dialog.preferences
        for field in self.fields.values():
            field.configure(values=self.preferences.options)

    def validate(self):
        labels = {key: field.get().strip() for key, field in self.fields.items()}
        for key, label in labels.items():
            if not label:
                suffix = self.suffixes[key] or "Sin sufijo"
                messagebox.showwarning("Distintivos", f"Introduce un valor para «{suffix}».", parent=self)
                self.initial_focus = self.fields[key]
                return False

        suggestions = self.preferences.suggestions | labels
        if not self.save_preferences(replace(self.preferences, suggestions=suggestions)):
            return False
        self.result = labels
        return True
