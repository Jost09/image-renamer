from tkinter import simpledialog, ttk

from image_theme import checkbox_row_at_click, tree_checkboxes


class DuplicateDialog(simpledialog.Dialog):
    def __init__(self, parent, groups, excluded):
        self.groups = groups
        self.excluded = excluded.copy()
        self.paths_by_row = {}
        self.checked_rows = set()
        super().__init__(parent, "Archivos idénticos")

    def body(self, body):
        ttk.Label(
            body,
            text="Marca los archivos o grupos que quieras cambiar. "
            "Luego pulsa Incluir selección o Excluir selección.",
            wraplength=530,
        ).pack(anchor="w", pady=(4, 8))

        selection_actions = ttk.Frame(body)
        selection_actions.pack(fill="x", pady=(0, 6))
        ttk.Button(selection_actions, text="Seleccionar todo", command=self.select_all).pack(
            side="left", padx=(0, 8),
        )
        self.clear_selection_button = ttk.Button(
            selection_actions, text="Deseleccionar todo",
            command=lambda: self.set_checked_rows(set()),
        )
        self.clear_selection_button.pack(side="left")

        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.rows = ttk.Treeview(table, columns=("status", "folder"), selectmode="none", height=10)
        self.checkboxes = tree_checkboxes(self.rows, with_mixed=True)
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
            group = self.rows.insert("", "end", text=f"Grupo {number}", open=True, image=self.checkboxes[False])
            for path in paths:
                row = self.rows.insert(
                    group, "end", text=path.name, values=("", str(path.parent)), image=self.checkboxes[False],
                )
                self.paths_by_row[row] = path
            self.update_group(group)

        self.selected_path = ttk.Label(body, wraplength=500)
        self.selected_path.pack(anchor="w", pady=(6, 0))
        choices = ttk.Frame(body)
        choices.pack(fill="x", pady=(8, 0))
        self.include_button = ttk.Button(
            choices, text="Incluir selección",
            command=lambda: self.set_inclusion(self.checked_rows, included=True),
        )
        self.exclude_button = ttk.Button(
            choices, text="Excluir selección",
            command=lambda: self.set_inclusion(self.checked_rows, included=False),
        )
        for button in (self.include_button, self.exclude_button):
            button.pack(side="left", padx=(0, 8))

        group_choices = ttk.Frame(body)
        group_choices.pack(fill="x", pady=(6, 0))
        self.keep_only_button = ttk.Button(
            group_choices, text="Incluir solo el archivo seleccionado", command=self.keep_only,
        )
        self.keep_only_button.pack(side="left", padx=(0, 8))
        self.keep_all_button = ttk.Button(group_choices, text="Incluir todo el grupo", command=self.keep_all)
        self.keep_all_button.pack(side="left")
        self.rows.bind("<Button-1>", self.on_checkbox_click)
        self.rows.bind("<space>", self.toggle_focused_checkbox)
        self.rows.bind("<Control-a>", self.select_all)
        self.rows.focus(self.rows.get_children()[0])
        self.update_choices()
        return self.rows

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Decidir después", command=self.cancel).pack(side="right")
        ttk.Button(actions, text="Confirmar decisiones", command=self.ok).pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Escape>", self.cancel)

    def update_choices(self):
        count = len(self.checked_rows)
        if count == 1:
            selection_text = str(self.paths_by_row[next(iter(self.checked_rows))])
        elif count:
            selection_text = f"{count} archivos marcados"
        else:
            selection_text = "Ningún archivo marcado."
        self.selected_path.configure(text=selection_text)
        for button in (self.include_button, self.exclude_button, self.clear_selection_button):
            button.state(["!disabled"] if count else ["disabled"])
        self.keep_only_button.state(["!disabled"] if count == 1 else ["disabled"])
        self.keep_all_button.state(["!disabled"] if len(self.checked_groups()) == 1 else ["disabled"])

    def select_all(self, _event=None):
        self.set_checked_rows(set(self.paths_by_row))
        return "break"

    def checked_groups(self):
        return {self.rows.parent(row) for row in self.checked_rows}

    def on_checkbox_click(self, event):
        row = checkbox_row_at_click(event)
        if row:
            self.rows.focus(row)
            self.rows.focus_set()
            self.toggle_checkbox(row)
            return "break"

    def toggle_focused_checkbox(self, _event):
        row = self.rows.focus()
        if row:
            self.toggle_checkbox(row)
            return "break"

    def toggle_checkbox(self, row):
        rows = {row} if row in self.paths_by_row else set(self.rows.get_children(row))
        if rows <= self.checked_rows:
            self.set_checked_rows(self.checked_rows - rows)
        else:
            self.set_checked_rows(self.checked_rows | rows)

    def set_checked_rows(self, checked):
        changed = self.checked_rows ^ checked
        self.checked_rows = checked
        for row in changed:
            self.rows.item(row, image=self.checkboxes[row in checked])
        for group in {self.rows.parent(row) for row in changed}:
            children = self.rows.get_children(group)
            count = sum(row in checked for row in children)
            group_state = None if 0 < count < len(children) else bool(count)
            self.rows.item(group, image=self.checkboxes[group_state])
        self.update_choices()

    def set_inclusion(self, rows, *, included):
        paths = {self.paths_by_row[row] for row in rows}
        if included:
            self.excluded.difference_update(paths)
        else:
            self.excluded.update(paths)
        for group in {self.rows.parent(row) for row in rows}:
            self.update_group(group)

    def keep_only(self):
        row, = self.checked_rows
        group = self.rows.parent(row)
        for other in self.rows.get_children(group):
            path = self.paths_by_row[other]
            if other == row:
                self.excluded.discard(path)
            else:
                self.excluded.add(path)
        self.update_group(group)

    def keep_all(self):
        group, = self.checked_groups()
        self.set_inclusion(self.rows.get_children(group), included=True)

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
