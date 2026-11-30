from tkinter import simpledialog, ttk


class DuplicateDialog(simpledialog.Dialog):
    def __init__(self, parent, groups, excluded):
        self.groups = groups
        self.excluded = excluded.copy()
        self.paths_by_row = {}
        super().__init__(parent, "Archivos idénticos")

    def body(self, body):
        ttk.Label(
            body, text="Elige qué archivos incluir en el lote. Los archivos originales se conservan.",
            wraplength=530,
        ).pack(anchor="w", pady=(4, 8))

        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.rows = ttk.Treeview(table, columns=("status", "folder"), selectmode="browse", height=10)
        for column, title, width in (
            ("#0", "Grupo / Archivo", 185), ("status", "En el lote", 82), ("folder", "Carpeta", 240),
        ):
            self.rows.heading(column, text=title, anchor="w")
            self.rows.column(column, width=width, minwidth=width)
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.rows.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.rows.xview)
        self.rows.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.rows.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        for number, paths in enumerate(self.groups, start=1):
            group = self.rows.insert("", "end", text=f"Grupo {number}", open=True)
            for path in paths:
                row = self.rows.insert(group, "end", text=path.name, values=("", str(path.parent)))
                self.paths_by_row[row] = path
            self.update_group(group)

        self.selected_path = ttk.Label(body, wraplength=500)
        self.selected_path.pack(anchor="w", pady=(6, 0))
        choices = ttk.Frame(body)
        choices.pack(fill="x", pady=(8, 0))
        self.keep_only_button = ttk.Button(
            choices, text="Incluir solo el archivo seleccionado", command=self.keep_only,
        )
        self.keep_only_button.pack(side="left", padx=(0, 8))
        self.keep_all_button = ttk.Button(choices, text="Incluir todo el grupo", command=self.keep_all)
        self.keep_all_button.pack(side="left")
        self.rows.bind("<<TreeviewSelect>>", self.update_choices)
        first_group = self.rows.get_children()[0]
        self.rows.selection_set(first_group)
        self.rows.focus(first_group)
        self.update_choices()
        return self.rows

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Decidir después", command=self.cancel).pack(side="right")
        ttk.Button(actions, text="Confirmar decisiones", command=self.ok).pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Escape>", self.cancel)

    def update_choices(self, _event=None):
        selection = self.rows.selection()
        path = self.paths_by_row.get(selection[0]) if selection else None
        self.selected_path.configure(text=str(path) if path else "Selecciona un archivo para ver su ruta.")
        self.keep_only_button.state(["!disabled"] if path else ["disabled"])
        self.keep_all_button.state(["!disabled"] if selection else ["disabled"])

    def keep_only(self):
        row = self.rows.selection()[0]
        group = self.rows.parent(row)
        for other in self.rows.get_children(group):
            path = self.paths_by_row[other]
            if other == row:
                self.excluded.discard(path)
            else:
                self.excluded.add(path)
        self.update_group(group)

    def keep_all(self):
        row = self.rows.selection()[0]
        group = self.rows.parent(row) or row
        self.excluded.difference_update(self.paths_by_row[child] for child in self.rows.get_children(group))
        self.update_group(group)

    def update_group(self, group):
        children = self.rows.get_children(group)
        included = 0
        for row in children:
            keep = self.paths_by_row[row] not in self.excluded
            included += keep
            self.rows.set(row, "status", "Incluido" if keep else "Excluido")
        self.rows.set(group, "status", f"{included} de {len(children)}")

    def apply(self):
        self.result = self.excluded
