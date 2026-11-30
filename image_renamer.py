import sqlite3
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from image_detection import detect_designs
from image_ids import BatchIdsDialog, IdRegistry, format_id
from image_labels import BatchLabelsDialog, LabelOptionsDialog
from image_names import NameFormatDialog
from image_preferences import AppPreferences, preferences_path
from image_selection import images_in_folder, select_images


class ImageRenamer(ttk.Frame):
    def __init__(self, root, settings_path=None):
        super().__init__(root, padding=20)
        self.root = root
        self.folder = None
        self.images = []
        self.settings_path = settings_path if settings_path is not None else preferences_path()
        self.id_registry = IdRegistry(self.settings_path.with_name("ids.sqlite3"))
        self.design_rows = {}
        self.batch_ids = {}
        self.suffixes = {}
        self.image_rows = {}
        self.batch_labels = {}
        self.batch_title = tk.StringVar(self, "")
        self.include_subfolders = tk.BooleanVar(self, False)
        self.source = tk.StringVar(self, "Abre una carpeta o selecciona archivos JPG o JPEG.")
        self.count = tk.StringVar(self, "0 imágenes")
        self.id_status = tk.StringVar(self, "")
        self.label_status = tk.StringVar(self, "")

        root.title("Image Renamer")
        root.geometry("1000x540")
        root.minsize(520, 350)
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        ttk.Label(self, text="Detección de diseños", font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 14)
        )

        actions = ttk.Frame(self)
        actions.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(actions, text="Abrir carpeta…", command=self.open_folder).pack(side="left")
        ttk.Button(actions, text="Seleccionar archivos…", command=self.open_files).pack(
            side="left", padx=(8, 16)
        )
        self.subfolder_checkbox = ttk.Checkbutton(
            actions, text="Incluir subcarpetas", variable=self.include_subfolders,
            command=self.refresh_folder,
        )
        self.subfolder_checkbox.pack(side="left")

        source_label = ttk.Label(self, textvariable=self.source, anchor="w")
        source_label.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        source_label.bind("<Configure>", lambda event: source_label.configure(wraplength=event.width))

        naming = ttk.Frame(self)
        naming.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        naming.columnconfigure(1, weight=1)
        ttk.Label(naming, text="Título común").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.title_field = ttk.Entry(naming, textvariable=self.batch_title, state="disabled")
        self.title_field.grid(row=0, column=1, sticky="ew")
        ttk.Button(naming, text="Formato del nombre…", command=self.edit_name_format).grid(
            row=0, column=2, padx=(8, 0),
        )

        table = ttk.Frame(self)
        table.grid(row=4, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.image_list = ttk.Treeview(table, columns=("id", "name", "suffix", "label", "review", "folder"))
        self.image_list.heading("#0", text="Diseño / Archivo", anchor="w")
        self.image_list.heading("id", text="ID", anchor="w")
        self.image_list.heading("name", text="Nombre final", anchor="w")
        self.image_list.heading("suffix", text="Sufijo", anchor="w")
        self.image_list.heading("label", text="Distintivo", anchor="w")
        self.image_list.heading("review", text="Revisión", anchor="w")
        self.image_list.heading("folder", text="Carpeta", anchor="w")
        self.image_list.column("#0", width=185, stretch=False)
        self.image_list.column("id", width=75, stretch=False)
        self.image_list.column("name", width=360, stretch=False)
        self.image_list.column("suffix", width=95, stretch=False)
        self.image_list.column("label", width=185, stretch=False)
        self.image_list.column("review", width=195, stretch=False)
        self.image_list.column("folder", width=160, minwidth=120)
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.image_list.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.image_list.xview)
        self.image_list.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.image_list.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        summary = ttk.Frame(self)
        summary.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(summary, textvariable=self.count).pack(side="left")
        self.id_button = ttk.Button(summary, text="Asignar IDs…", command=self.edit_batch_ids)
        self.id_button.state(["disabled"])
        self.id_button.pack(side="right")
        ttk.Label(summary, textvariable=self.id_status).pack(side="right", padx=(8, 8))

        labels = ttk.Frame(self)
        labels.grid(row=6, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(labels, text="Configurar lista…", command=self.edit_label_options).pack(side="right")
        self.label_button = ttk.Button(labels, text="Distintivos…", command=self.edit_batch_labels)
        self.label_button.state(["disabled"])
        self.label_button.pack(side="right", padx=(8, 8))
        ttk.Label(labels, textvariable=self.label_status).pack(side="left")

        try:
            self.preferences = AppPreferences.load(self.settings_path)
        except (OSError, ValueError):
            self.preferences = AppPreferences()
            messagebox.showwarning(
                "Configuración", "No se pudo leer la configuración. Se usaron los valores iniciales.", parent=root,
            )

        self.batch_title.trace_add("write", self.update_final_names)

    def edit_name_format(self):
        dialog = NameFormatDialog(self.root, self.preferences.name_format)
        if dialog.result is None or dialog.result == self.preferences.name_format:
            return

        preferences = replace(self.preferences, name_format=dialog.result)
        try:
            preferences.save(self.settings_path)
        except OSError:
            messagebox.showerror("Formato del nombre", "No se pudo guardar el formato.", parent=self.root)
            return

        self.preferences = preferences
        self.update_final_names()

    def update_final_names(self, *_):
        title = self.batch_title.get().strip()
        name_format = self.preferences.name_format
        for row, (design, suffix, extension) in self.image_rows.items():
            design_id = self.batch_ids.get(design)
            label = self.batch_labels.get(suffix)
            name = ""
            if title and design_id is not None and label is not None:
                try:
                    name = name_format.filename(title, design_id, label, extension)
                except ValueError as error:
                    name = f"Revisar formato · {error}"
            self.image_list.set(row, "name", name)

    def edit_batch_ids(self):
        if not self.design_rows:
            return

        try:
            registered = self.id_registry.registered_ids()
        except (OSError, sqlite3.Error):
            messagebox.showerror("IDs del lote", "No se pudo leer el registro de IDs.", parent=self.root)
            return

        dialog = BatchIdsDialog(self.root, self.design_rows, self.batch_ids, self.id_registry, registered)
        if dialog.result is None:
            return

        self.batch_ids = dialog.result
        for design, value in self.batch_ids.items():
            self.image_list.set(self.design_rows[design], "id", format_id(value))
        self.id_status.set("IDs confirmados")
        self.id_button.configure(text="Editar IDs…")
        self.update_final_names()

    def edit_label_options(self):
        dialog = LabelOptionsDialog(
            self.root, "Lista de distintivos", self.preferences, self.settings_path,
        )
        self.preferences = dialog.preferences

    def edit_batch_labels(self):
        if not self.suffixes:
            return

        dialog = BatchLabelsDialog(self.root, self.suffixes, self.preferences, self.settings_path)
        self.preferences = dialog.preferences
        if dialog.result is None:
            return

        self.batch_labels = dialog.result
        for row, (_, suffix, _) in self.image_rows.items():
            self.image_list.set(row, "label", self.batch_labels[suffix])
        self.label_status.set("Distintivos confirmados")
        self.update_final_names()

    def open_folder(self):
        path = filedialog.askdirectory(parent=self.root, title="Abrir carpeta", mustexist=True)
        if path:
            self.load_folder(Path(path))

    def open_files(self):
        paths = filedialog.askopenfilenames(
            parent=self.root, title="Seleccionar imágenes",
            filetypes=[("Imágenes JPG y JPEG", ("*.jpg", "*.jpeg"))],
        )
        if not paths:
            return

        images = select_images(paths)
        if not images:
            messagebox.showwarning(
                "Selección de imágenes", "Selecciona archivos JPG o JPEG disponibles.",
                parent=self.root,
            )
            return

        self.folder = None
        self.subfolder_checkbox.state(["disabled"])
        self.source.set("Archivos seleccionados")
        self.show_images(images)
        self.edit_batch_labels()

    def refresh_folder(self):
        if self.folder is not None and not self.load_folder(self.folder):
            self.include_subfolders.set(not self.include_subfolders.get())

    def load_folder(self, folder):
        try:
            images = images_in_folder(folder, self.include_subfolders.get())
        except OSError:
            messagebox.showerror(
                "Abrir carpeta", f"No se pudo leer la carpeta seleccionada.\n\n{folder}",
                parent=self.root,
            )
            return False

        self.folder = folder
        self.subfolder_checkbox.state(["!disabled"])
        self.source.set(str(folder))
        self.show_images(images)
        self.edit_batch_labels()
        return True

    def show_images(self, images):
        self.images = images
        groups = detect_designs(images)
        designs = len(groups) - (None in groups)
        needs_review = 0
        self.suffixes.clear()
        self.image_rows.clear()
        self.batch_labels = {}
        self.design_rows.clear()
        self.batch_ids = {}
        self.batch_title.set("")
        self.title_field.state(["!disabled"] if designs else ["disabled"])

        self.image_list.delete(*self.image_list.get_children())
        for number, group in groups.items():
            label = f"Diseño {number}" if number is not None else "Sin número de diseño"
            parent = self.image_list.insert("", "end", text=label, open=True)
            if number is not None:
                self.design_rows[number] = parent
            for image in group:
                folder = image.path.parent
                if self.folder is not None:
                    folder = folder.relative_to(self.folder)
                location = str(folder) if folder.parts else "Carpeta principal"
                suffix = "" if image.suffix is None else image.suffix or "Sin sufijo"
                row = self.image_list.insert(
                    parent, "end", text=image.path.name,
                    values=("", "", suffix, "", image.review_reason, location),
                )
                if image.suffix is not None:
                    key = image.suffix.casefold()
                    self.suffixes.setdefault(key, image.suffix)
                    self.image_rows[row] = (number, key, image.path.suffix)
                if image.review_reason:
                    needs_review += 1

        self.id_status.set("IDs pendientes" if self.design_rows else "")
        self.id_button.configure(text="Asignar IDs…")
        self.id_button.state(["!disabled"] if self.design_rows else ["disabled"])

        if self.suffixes:
            self.label_button.state(["!disabled"])
            self.label_status.set("Distintivos pendientes de confirmar")
        else:
            self.label_button.state(["disabled"])
            self.label_status.set("")

        if not images:
            self.count.set("No se encontraron imágenes JPG o JPEG.")
        else:
            image_count = "1 imagen" if len(images) == 1 else f"{len(images)} imágenes"
            design_count = "1 diseño" if designs == 1 else f"{designs} diseños"
            self.count.set(f"{image_count} · {design_count} · {needs_review} por revisar")


def main():
    root = tk.Tk()
    ImageRenamer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
