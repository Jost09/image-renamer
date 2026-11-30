import sqlite3
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from tkinter import filedialog, messagebox, ttk

from duplicate_dialog import DuplicateDialog
from image_detection import detect_designs
from image_duplicates import scan_duplicates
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
        self.active_designs = set()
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
        self.duplicate_status = tk.StringVar(self, "")
        self.duplicate_scan = None
        self.duplicate_groups = []
        self.excluded_images = set()
        self.selecting_source = False
        self.closed = False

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
        self.image_list = ttk.Treeview(
            table, columns=("duplicate", "id", "name", "suffix", "label", "review", "folder"),
        )
        self.image_list.heading("#0", text="Diseño / Archivo", anchor="w")
        self.image_list.heading("duplicate", text="Archivos idénticos", anchor="w")
        self.image_list.heading("id", text="ID", anchor="w")
        self.image_list.heading("name", text="Nombre final", anchor="w")
        self.image_list.heading("suffix", text="Sufijo", anchor="w")
        self.image_list.heading("label", text="Distintivo", anchor="w")
        self.image_list.heading("review", text="Revisión", anchor="w")
        self.image_list.heading("folder", text="Carpeta", anchor="w")
        self.image_list.column("#0", width=185, stretch=False)
        self.image_list.column("duplicate", width=145, stretch=False)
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
        duplicates = ttk.Frame(self)
        duplicates.grid(row=7, column=0, sticky="ew", pady=(6, 0))
        duplicates.columnconfigure(0, weight=1)
        duplicate_summary = ttk.Label(duplicates, textvariable=self.duplicate_status)
        duplicate_summary.grid(row=0, column=0, sticky="ew")
        duplicate_summary.bind("<Configure>", lambda event: duplicate_summary.configure(wraplength=event.width))
        self.duplicate_button = ttk.Button(duplicates, text="Duplicados…", command=self.edit_duplicate_choices)
        self.duplicate_button.state(["disabled"])
        self.duplicate_button.grid(row=0, column=1, padx=(8, 0))

        try:
            self.preferences = AppPreferences.load(self.settings_path)
        except (OSError, ValueError):
            self.preferences = AppPreferences()
            messagebox.showwarning(
                "Configuración", "No se pudo leer la configuración. Se usaron los valores iniciales.", parent=root,
            )

        self.batch_title.trace_add("write", self.update_final_names)

    def destroy(self):
        self.closed = True
        self.cancel_duplicate_scan()
        super().destroy()

    def cancel_duplicate_scan(self):
        if self.duplicate_scan is not None:
            cancelled, check = self.duplicate_scan
            cancelled.set()
            self.after_cancel(check)
            self.duplicate_scan = None

    def start_duplicate_scan(self):
        if not self.images:
            self.duplicate_status.set("")
            return

        self.duplicate_status.set("Buscando archivos idénticos…")
        cancelled = Event()
        results = SimpleQueue()
        paths = tuple(self.images)
        Thread(target=lambda: results.put(scan_duplicates(paths, cancelled)), daemon=True).start()

        def show_results():
            if self.selecting_source or self.root.grab_current() is not None:
                self.duplicate_scan = cancelled, self.after(50, show_results)
                return
            try:
                result = results.get_nowait()
            except Empty:
                self.duplicate_scan = cancelled, self.after(50, show_results)
                return

            self.duplicate_scan = None
            self.duplicate_groups = result.groups
            for path in result.unreadable:
                row, _, _ = self.image_rows[path]
                self.image_list.set(row, "duplicate", "No se pudo leer")

            group_count = len(result.groups)
            group_label = "grupo" if group_count == 1 else "grupos"
            status = f"{group_count} {group_label} de archivos idénticos"
            error_count = len(result.unreadable)
            if error_count:
                file_label = "archivo" if error_count == 1 else "archivos"
                status += f" · {error_count} {file_label} sin analizar"
            self.duplicate_status.set(status)

            if result.groups:
                self.duplicate_button.state(["!disabled"])
                self.update_duplicate_rows()
                self.edit_duplicate_choices()
            else:
                self.update_batch_details()
            if not self.closed:
                self.edit_batch_labels()

        self.duplicate_scan = cancelled, self.after(50, show_results)

    def update_duplicate_rows(self):
        for group, paths in enumerate(self.duplicate_groups, start=1):
            for path in paths:
                row, _, _ = self.image_rows[path]
                status = f"Grupo {group}"
                if path in self.excluded_images:
                    status += " · Excluido"
                self.image_list.set(row, "duplicate", status)

    def edit_duplicate_choices(self):
        if not self.duplicate_groups:
            return
        dialog = DuplicateDialog(self.root, self.duplicate_groups, self.excluded_images)
        if self.closed:
            return
        if dialog.result is not None:
            self.excluded_images = dialog.result
            self.update_duplicate_rows()
        self.update_batch_details()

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
        for path, (row, design, image) in self.image_rows.items():
            name = ""
            if title and path not in self.excluded_images and image.suffix is not None:
                design_id = self.batch_ids.get(design)
                label = self.batch_labels.get(image.suffix.casefold())
                if design_id is not None and label is not None:
                    try:
                        name = name_format.filename(title, design_id, label, path.suffix)
                    except ValueError as error:
                        name = f"Revisar formato · {error}"
            self.image_list.set(row, "name", name)

    def edit_batch_ids(self):
        if self.duplicate_scan is not None or not self.active_designs:
            return

        try:
            registered = self.id_registry.registered_ids()
        except (OSError, sqlite3.Error):
            messagebox.showerror("IDs del lote", "No se pudo leer el registro de IDs.", parent=self.root)
            return

        assignments = {design: value for design, value in self.batch_ids.items() if design in self.active_designs}
        dialog = BatchIdsDialog(self.root, self.active_designs, assignments, self.id_registry, registered)
        if dialog.result is None:
            return

        confirmed = set(dialog.result.values())
        self.batch_ids = {
            design: value for design, value in self.batch_ids.items()
            if design not in self.active_designs and value not in confirmed
        } | dialog.result
        self.update_batch_details()

    def edit_label_options(self):
        dialog = LabelOptionsDialog(
            self.root, "Lista de distintivos", self.preferences, self.settings_path,
        )
        self.preferences = dialog.preferences

    def edit_batch_labels(self):
        if self.duplicate_scan is not None or not self.suffixes:
            return

        dialog = BatchLabelsDialog(self.root, self.suffixes, self.preferences, self.settings_path)
        self.preferences = dialog.preferences
        if dialog.result is None:
            return

        self.batch_labels.update(dialog.result)
        self.update_batch_details()

    def select_source(self, chooser, **options):
        self.selecting_source = True
        try:
            return chooser(parent=self.root, **options)
        finally:
            self.selecting_source = False

    def open_folder(self):
        path = self.select_source(filedialog.askdirectory, title="Abrir carpeta", mustexist=True)
        if path:
            self.load_folder(Path(path))

    def open_files(self):
        paths = self.select_source(
            filedialog.askopenfilenames, title="Seleccionar imágenes",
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
        return True

    def show_images(self, images):
        self.cancel_duplicate_scan()
        self.images = images
        groups = detect_designs(images)
        self.duplicate_groups = []
        self.excluded_images = set()
        self.duplicate_button.state(["disabled"])
        self.image_rows = {}
        self.batch_labels = {}
        self.design_rows.clear()
        self.batch_ids = {}
        self.batch_title.set("")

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
                    values=("", "", "", suffix, "", image.review_reason, location),
                )
                self.image_rows[image.path] = (row, number, image)

        self.start_duplicate_scan()
        self.update_batch_details()

    def update_batch_details(self):
        self.active_designs = set()
        self.suffixes = {}
        needs_review = 0
        for path, (row, design, image) in self.image_rows.items():
            label = ""
            if path not in self.excluded_images:
                needs_review += bool(image.review_reason)
                if image.suffix is not None:
                    self.active_designs.add(design)
                    key = image.suffix.casefold()
                    self.suffixes.setdefault(key, image.suffix)
                    label = self.batch_labels.get(key, "")
            self.image_list.set(row, "label", label)

        for design, row in self.design_rows.items():
            value = self.batch_ids.get(design) if design in self.active_designs else None
            self.image_list.set(row, "id", "" if value is None else format_id(value))

        designs = len(self.active_designs)
        self.title_field.state(["!disabled"] if designs else ["disabled"])
        self.id_button.state(["!disabled"] if designs and self.duplicate_scan is None else ["disabled"])
        if designs:
            ids_confirmed = self.active_designs <= self.batch_ids.keys()
            self.id_status.set("IDs confirmados" if ids_confirmed else "IDs pendientes")
            self.id_button.configure(text="Editar IDs…" if ids_confirmed else "Asignar IDs…")
        else:
            self.id_status.set("")
            self.id_button.configure(text="Asignar IDs…")

        self.label_button.state(["!disabled"] if self.suffixes and self.duplicate_scan is None else ["disabled"])
        label_status = ""
        if self.suffixes:
            confirmed = self.suffixes.keys() <= self.batch_labels.keys()
            label_status = "Distintivos confirmados" if confirmed else "Distintivos pendientes de confirmar"
        self.label_status.set(label_status)

        if not self.images:
            self.count.set("No se encontraron imágenes JPG o JPEG.")
        else:
            included = len(self.images) - len(self.excluded_images)
            image_count = "1 imagen" if included == 1 else f"{included} imágenes"
            design_count = "1 diseño" if designs == 1 else f"{designs} diseños"
            self.count.set(f"{image_count} · {design_count} · {needs_review} por revisar")

        self.update_final_names()


def main():
    root = tk.Tk()
    ImageRenamer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
