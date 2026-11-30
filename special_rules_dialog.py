import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from image_detection import LabelPart, SpecialRules


class SpecialRulesDialog(simpledialog.Dialog):
    def __init__(self, parent, rules):
        self.rules = rules
        self.enabled = tk.BooleanVar(parent, rules.enabled)
        super().__init__(parent, "Funciones especiales")

    def body(self, body):
        body.columnconfigure(0, weight=1)
        checkbox = ttk.Checkbutton(body, text="Activar reglas para este lote", variable=self.enabled)
        checkbox.grid(row=0, column=0, sticky="w", pady=(4, 12))
        ttk.Label(body, text="Las reglas buscan palabras o frases completas en el nombre original.").grid(
            row=1, column=0, sticky="w", pady=(0, 12),
        )
        ttk.Label(body, text="Agrupar por texto · Un texto por línea, por ejemplo 4 o Modelo Roma.").grid(
            row=2, column=0, sticky="w",
        )
        self.groups = ScrolledText(body, width=58, height=4, wrap="word")
        self.groups.insert("1.0", "\n".join(self.rules.groups))
        self.groups.grid(row=3, column=0, sticky="ew", pady=(4, 12))
        ttk.Label(
            body,
            text="Buscar o reemplazar distintivos · Una regla por línea.",
        ).grid(row=4, column=0, sticky="w")
        ttk.Label(body, text="Escribe N = non-private para reemplazar o solo N para pedir un valor.").grid(
            row=5, column=0, sticky="w",
        )
        self.labels = ScrolledText(body, width=58, height=6, wrap="word")
        self.labels.insert("1.0", "\n".join(
            rule.source if rule.replacement is None else f"{rule.source} = {rule.replacement}"
            for rule in self.rules.labels
        ))
        self.labels.grid(row=6, column=0, sticky="ew", pady=(4, 0))
        return checkbox

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Cancelar", command=self.cancel).pack(side="right")
        ttk.Button(actions, text="Aplicar al lote", command=self.ok).pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Escape>", self.cancel)

    def validate(self):
        groups = tuple(line.strip() for line in self.groups.get("1.0", "end-1c").splitlines() if line.strip())
        labels = []
        error = ""
        for line in self.labels.get("1.0", "end-1c").splitlines():
            if not line.strip():
                continue
            source, separator, target = line.partition("=")
            source, target = source.strip(), target.strip()
            if not source or (separator and not target):
                error = "Escribe un texto de búsqueda y, si usas =, un reemplazo."
                break
            labels.append(LabelPart(source, target if separator else None))

        sources = [rule.source.casefold() for rule in labels]
        if not error and len(sources) != len(set(sources)):
            error = "Hay distintivos con el mismo texto de búsqueda."
        if not error and len(groups) != len({group.casefold() for group in groups}):
            error = "Hay reglas de grupo con el mismo texto."
        if not error and self.enabled.get() and not (groups or labels):
            error = "Escribe al menos una regla para activar las funciones especiales."
        if error:
            messagebox.showwarning("Funciones especiales", error, parent=self)
            return False
        self.result = SpecialRules(self.enabled.get(), groups, tuple(labels))
        return True
