import sqlite3
import tkinter as tk
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from duplicate_dialog import DuplicateDialog
from image_copy import copy_images
from image_detection import SpecialRules, design_title, detect_designs
from image_duplicates import scan_duplicates
from image_ids import BatchIdsDialog, IdRegistry, format_id
from image_labels import BatchLabelsDialog, LabelOptionsDialog
from image_names import INVALID_NAME_CHARACTERS, NameFormatDialog, is_reserved_name
from image_preferences import AppPreferences, preferences_path
from image_selection import images_in_folder, select_images
from special_rules_dialog import SpecialRulesDialog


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
        self.paths_by_row = {}
        self.special_rules = SpecialRules()
        self.batch_labels = {}
        self.label_overrides = {}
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
        self.destination = None
        self.destination_names = None
        self.copied_names = {}
        self.copying = False
        self.destination_status = tk.StringVar(self, "Elige una carpeta de salida para comprobar los nombres.")
        self.preview_status = tk.StringVar(self, "")
        self.selecting_source = False
        self.closed = False

        root.title("Image Renamer")
        root.geometry("1000x620")
        root.minsize(560, 450)
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)

        ttk.Label(self, text="Vista previa del lote", font=("Segoe UI", 18, "bold")).grid(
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
        self.rules_button = ttk.Button(naming, text="Funciones especiales…", command=self.edit_special_rules)
        self.rules_button.state(["disabled"])
        self.rules_button.grid(row=0, column=3, padx=(8, 0))

        output = ttk.Frame(self)
        output.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        output.columnconfigure(2, weight=1)
        self.destination_button = ttk.Button(output, text="Carpeta de salida…", command=self.choose_destination)
        self.destination_button.state(["disabled"])
        self.destination_button.grid(row=0, column=0, sticky="nw")
        self.new_destination_button = ttk.Button(output, text="Nueva carpeta…", command=self.create_destination)
        self.new_destination_button.state(["disabled"])
        self.new_destination_button.grid(row=0, column=1, sticky="nw", padx=(8, 0))
        self.check_destination_button = ttk.Button(output, text="Comprobar", command=self.check_destination)
        self.check_destination_button.state(["disabled"])
        self.check_destination_button.grid(row=0, column=2, sticky="nw", padx=8)
        destination_label = ttk.Label(output, textvariable=self.destination_status)
        destination_label.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        destination_label.bind("<Configure>", lambda event: destination_label.configure(wraplength=event.width))

        table = ttk.Frame(self)
        table.grid(row=5, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.image_list = ttk.Treeview(
            table, columns=("id", "name", "output", "label", "duplicate", "suffix", "review", "folder"),
            selectmode="browse",
        )
        for column, title, width in (
            ("#0", "Diseño / Original", 185), ("id", "ID", 70), ("name", "Nombre de salida", 300),
            ("output", "Estado de salida", 225), ("label", "Distintivo", 185),
            ("duplicate", "Archivos idénticos", 145), ("suffix", "Sufijo", 95),
            ("review", "Revisión", 195), ("folder", "Carpeta de origen", 160),
        ):
            self.image_list.heading(column, text=title, anchor="w")
            self.image_list.column(column, width=width, minwidth=width, stretch=False)
        self.image_list.tag_configure("conflict", background="#ffe4d9")
        self.image_list.tag_configure("excluded", foreground="#595959")
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.image_list.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.image_list.xview)
        self.image_list.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.image_list.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        preview = ttk.Frame(self)
        preview.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        preview.columnconfigure(0, weight=1)
        preview_status_label = ttk.Label(preview, textvariable=self.preview_status)
        preview_status_label.grid(row=0, column=0, sticky="ew")
        preview_status_label.bind(
            "<Configure>", lambda event: preview_status_label.configure(wraplength=event.width),
        )
        self.override_button = ttk.Button(preview, text="Corregir distintivo…", command=self.edit_image_label)
        self.override_button.grid(row=0, column=1, padx=(8, 8))
        self.exclude_button = ttk.Button(preview, text="Excluir foto", command=self.toggle_image_exclusion)
        self.exclude_button.grid(row=0, column=2, sticky="e")
        self.copy_button = ttk.Button(preview, text="Copiar imágenes…", command=self.copy_preview)
        self.copy_button.state(["disabled"])
        self.copy_button.grid(row=0, column=3, sticky="e", padx=(8, 0))
        self.image_list.bind("<<TreeviewSelect>>", self.update_preview_actions)
        self.update_preview_actions()

        summary = ttk.Frame(self)
        summary.grid(row=7, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(summary, textvariable=self.count).pack(side="left")
        self.id_button = ttk.Button(summary, text="Asignar IDs…", command=self.edit_batch_ids)
        self.id_button.state(["disabled"])
        self.id_button.pack(side="right")
        ttk.Label(summary, textvariable=self.id_status).pack(side="right", padx=(8, 8))

        labels = ttk.Frame(self)
        labels.grid(row=8, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(labels, text="Configurar lista…", command=self.edit_label_options).pack(side="right")
        self.label_button = ttk.Button(labels, text="Distintivos…", command=self.edit_batch_labels)
        self.label_button.state(["disabled"])
        self.label_button.pack(side="right", padx=(8, 8))
        ttk.Label(labels, textvariable=self.label_status).pack(side="left")
        duplicates = ttk.Frame(self)
        duplicates.grid(row=9, column=0, sticky="ew", pady=(6, 0))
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

    def choose_destination(self):
        options = {"initialdir": str(self.destination)} if self.destination is not None else {}
        folder = self.select_source(
            filedialog.askdirectory, title="Carpeta de salida", mustexist=True, **options,
        )
        if folder:
            self.set_destination(Path(folder))

    def create_destination(self):
        options = {"initialdir": str(self.destination.parent)} if self.destination is not None else {}
        parent = self.select_source(
            filedialog.askdirectory, title="Dónde crear la carpeta de salida", mustexist=True, **options,
        )
        if not parent:
            return

        name = self.select_source(
            simpledialog.askstring, title="Nueva carpeta de salida", prompt=f"Nombre de la carpeta en:\n{parent}",
        )
        if name is None:
            return
        name = name.strip()
        if not name or name.endswith(".") or INVALID_NAME_CHARACTERS.search(name) or is_reserved_name(name):
            messagebox.showerror("Nueva carpeta de salida", "Escribe un nombre de carpeta válido.", parent=self.root)
            return

        folder = Path(parent) / name
        try:
            folder.mkdir()
        except OSError as error:
            messagebox.showerror(
                "Nueva carpeta de salida", f"No se pudo crear la carpeta.\n\n{folder}\n\n{error}", parent=self.root,
            )
            return
        self.set_destination(folder)

    def set_destination(self, folder):
        if folder != self.destination:
            self.copied_names.clear()
        self.destination = folder
        self.check_destination_button.state(["!disabled"])
        self.check_destination()

    def check_destination(self):
        if self.destination is None:
            return {}

        try:
            self.destination_names = {entry.name.casefold() for entry in self.destination.iterdir()}
        except OSError:
            self.destination_names = None
            self.destination_status.set(f"No se pudo comprobar {self.destination}")
        else:
            self.destination_status.set(str(self.destination))
        return self.update_final_names()

    def copy_preview(self):
        if self.copying or self.duplicate_scan is not None or self.destination is None:
            return

        destination = self.destination
        names = self.check_destination()
        if not names:
            messagebox.showwarning(
                "Copiar imágenes", "Revisa el destino y resuelve los conflictos y pendientes de la vista previa.",
                parent=self.root,
            )
            return
        quantity = "1 imagen" if len(names) == 1 else f"{len(names)} imágenes"
        if not messagebox.askokcancel(
            "Copiar imágenes", f"¿Copiar {quantity} con los nombres de la vista previa?\n\n{destination}",
            parent=self.root,
        ):
            return

        if self.check_destination() != names:
            messagebox.showwarning(
                "Copiar imágenes", "La vista previa cambió. Revísala antes de copiar.", parent=self.root,
            )
            return

        self.copying = True
        self.copy_button.state(["disabled"])
        dialog = tk.Toplevel(self.root, padx=16, pady=16)
        dialog.title("Copiar imágenes")
        dialog.transient(self.root)
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        status = ttk.Label(dialog, text="Copiando imágenes…")
        status.pack(anchor="w")
        progress = ttk.Progressbar(dialog, mode="indeterminate", length=300)
        progress.pack(fill="x", pady=(8, 0))
        progress.start()
        dialog.grab_set()

        results = SimpleQueue()
        Thread(target=lambda: results.put(copy_images(destination, names))).start()

        def show_result():
            try:
                failures = results.get_nowait()
            except Empty:
                self.after(50, show_result)
                return

            copied = {path: name for path, name in names.items() if path not in failures}
            self.copied_names.update(copied)
            self.copying = False
            self.check_destination()
            progress.stop()
            progress.destroy()
            if not failures:
                dialog.destroy()
                messagebox.showinfo(
                    "Copiar imágenes", f"Imágenes copiadas: {len(copied)}\n\n{destination}", parent=self.root,
                )
                return

            status.configure(text=f"Copiadas: {len(copied)} · Fallidas: {len(failures)}")
            report = ScrolledText(dialog, width=70, height=min(18, 4 * len(failures)), wrap="word")
            report.insert("1.0", "\n\n".join(
                f"{path}\n→ {destination / names[path]}\n{error}" for path, error in failures.items()
            ))
            report.configure(state="disabled")
            report.pack(fill="both", expand=True, pady=8)
            close = ttk.Button(dialog, text="Cerrar", command=dialog.destroy)
            close.pack(anchor="e")
            close.focus_set()
            dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
            dialog.bind("<Escape>", lambda _event: dialog.destroy())

        self.after(50, show_result)

    def selected_image(self):
        selection = self.image_list.selection()
        return self.paths_by_row.get(selection[0]) if selection else None

    def update_preview_actions(self, _event=None):
        path = self.selected_image()
        excluded = path in self.excluded_images
        editable = path is not None and not excluded and self.image_rows[path][1] is not None
        self.override_button.state(["!disabled"] if editable else ["disabled"])
        self.exclude_button.state(["!disabled"] if path is not None else ["disabled"])
        self.exclude_button.configure(text="Volver a incluir" if excluded else "Excluir foto")

    def photo_label(self, image):
        if image.path in self.label_overrides:
            return self.label_overrides[image.path]
        values = []
        for part in image.label_parts:
            value = part.replacement if part.replacement is not None else self.batch_labels.get(part.source.casefold())
            if not value:
                return ""
            values.append(value)
        return " ".join(values)

    def edit_image_label(self):
        path = self.selected_image()
        if path is None or path in self.excluded_images:
            return

        _, _, image = self.image_rows[path]
        if image.suffix is None:
            return

        label = simpledialog.askstring(
            "Corregir distintivo", f"{path.name}\n\nDeja el campo vacío para usar el distintivo del lote.",
            initialvalue=self.photo_label(image), parent=self.root,
        )
        if label is None or self.closed:
            return

        label = label.strip()
        if label:
            self.label_overrides[path] = label
        else:
            self.label_overrides.pop(path, None)
        self.update_batch_details()

    def toggle_image_exclusion(self):
        path = self.selected_image()
        if path is None:
            return

        if path in self.excluded_images:
            self.excluded_images.remove(path)
        else:
            self.excluded_images.add(path)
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

    def preview_name(self, image, design, title):
        path = image.path
        if path in self.excluded_images:
            return "", "Excluida"
        if design is None:
            return "", "Revisa el grupo" if self.special_rules.enabled else "Falta número de diseño"
        if not title:
            return "", "Falta título común"
        design_id = self.batch_ids.get(design)
        if design_id is None:
            return "", "Falta asignar ID"
        label = self.photo_label(image)
        if not label:
            return "", "Falta confirmar distintivo"

        try:
            return self.preferences.name_format.filename(title, design_id, label, path.suffix), ""
        except ValueError as error:
            return "", str(error)

    def update_final_names(self, *_):
        title = self.batch_title.get().strip()
        candidates = {
            path: self.preview_name(image, design, title)
            for path, (_, design, image) in self.image_rows.items()
        }
        counts = Counter(name.casefold() for name, _ in candidates.values() if name)
        ready = {}
        copied = conflicts = pending = 0
        for path, (name, issue) in candidates.items():
            row, _, _ = self.image_rows[path]
            tag = ""
            if path in self.excluded_images:
                tag = "excluded"
            elif name:
                key = name.casefold()
                problems = []
                if counts[key] > 1:
                    problems.append("Nombre repetido")
                exists = self.destination_names is not None and key in self.destination_names
                already_copied = exists and self.copied_names.get(path) == name
                if exists and not already_copied:
                    problems.append("Ya existe en destino")
                if problems:
                    issue = " · ".join(problems)
                    tag = "conflict"
                    conflicts += 1
                elif self.destination_names is None:
                    issue = "Falta carpeta de salida" if self.destination is None else "Destino sin comprobar"
                    pending += 1
                elif already_copied:
                    issue = "Copiada"
                    copied += 1
                else:
                    issue = "Lista"
                    ready[path] = name
            else:
                pending += 1
            self.image_list.set(row, "name", name)
            self.image_list.set(row, "output", issue)
            self.image_list.item(row, tags=(tag,) if tag else ())

        summary = f"{len(ready)} listas · {conflicts} con conflicto · {pending} pendientes"
        if copied:
            summary += f" · {copied} copiadas"
        if self.excluded_images:
            summary += f" · {len(self.excluded_images)} excluidas"
        self.preview_status.set(summary if candidates else "")
        can_copy = bool(ready) and not (conflicts or pending or self.copying or self.duplicate_scan is not None)
        self.copy_button.state(["!disabled"] if can_copy else ["disabled"])
        return ready if can_copy else {}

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

    def edit_special_rules(self):
        dialog = SpecialRulesDialog(self.root, self.special_rules)
        if self.closed or dialog.result is None or dialog.result == self.special_rules:
            return

        self.special_rules = dialog.result
        self.rules_button.configure(
            text="Funciones especiales activas…" if self.special_rules.enabled else "Funciones especiales…",
        )
        groups = detect_designs(self.images, self.special_rules)
        previous_members = defaultdict(set)
        for path, (_, design, _) in self.image_rows.items():
            previous_members[design].add(path)
        self.batch_ids = {
            design: value for design, value in self.batch_ids.items()
            if design in groups and previous_members[design] == {image.path for image in groups[design]}
        }
        self.render_detection(groups)
        if self.update_batch_details():
            self.edit_batch_labels()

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
        self.special_rules = SpecialRules()
        self.rules_button.configure(text="Funciones especiales…")
        self.rules_button.state(["!disabled"] if images else ["disabled"])
        self.duplicate_groups = []
        self.excluded_images = set()
        self.duplicate_button.state(["disabled"])
        self.destination = None
        self.destination_names = None
        self.copied_names.clear()
        self.destination_status.set("Elige una carpeta de salida para comprobar los nombres.")
        self.destination_button.state(["!disabled"] if images else ["disabled"])
        self.new_destination_button.state(["!disabled"] if images else ["disabled"])
        self.check_destination_button.state(["disabled"])
        self.image_rows = {}
        self.paths_by_row = {}
        self.batch_labels = {}
        self.label_overrides = {}
        self.batch_ids = {}
        self.batch_title.set("")

        self.render_detection(detect_designs(images))
        self.start_duplicate_scan()
        self.update_batch_details()

    def render_detection(self, groups):
        selected = self.selected_image()
        duplicate_statuses = {
            path: self.image_list.set(row, "duplicate") for path, (row, _, _) in self.image_rows.items()
        }
        self.image_rows.clear()
        self.paths_by_row.clear()
        self.design_rows.clear()
        self.image_list.delete(*self.image_list.get_children())
        unassigned = "Sin diseño asignado" if self.special_rules.enabled else "Sin número de diseño"
        for design, group in groups.items():
            label = design_title(design) if design is not None else unassigned
            parent = self.image_list.insert("", "end", text=label, open=True)
            if design is not None:
                self.design_rows[design] = parent
            for image in group:
                folder = image.path.parent
                if self.folder is not None:
                    folder = folder.relative_to(self.folder)
                location = str(folder) if folder.parts else "Carpeta principal"
                suffix = "" if image.suffix is None else image.suffix or "Sin sufijo"
                row = self.image_list.insert(
                    parent, "end", text=image.path.name,
                    values=("", "", "", "", duplicate_statuses.get(image.path, ""), suffix, image.review_reason, location),
                )
                self.image_rows[image.path] = (row, design, image)
                self.paths_by_row[row] = image.path

        if selected in self.image_rows:
            row, _, _ = self.image_rows[selected]
            self.image_list.selection_set(row)
            self.image_list.focus(row)
            self.image_list.see(row)

    def update_batch_details(self):
        self.active_designs = set()
        self.suffixes = {}
        pending_labels = False
        needs_review = 0
        for path, (row, design, image) in self.image_rows.items():
            label = ""
            design_id = None
            if path not in self.excluded_images:
                needs_review += bool(image.review_reason)
                if design is not None:
                    self.active_designs.add(design)
                    for part in image.label_parts:
                        if part.replacement is None:
                            self.suffixes.setdefault(part.source.casefold(), part.source)
                    label = self.photo_label(image)
                    pending_labels |= not label
                    design_id = self.batch_ids.get(design)
            self.image_list.set(row, "label", label)
            self.image_list.set(row, "id", "" if design_id is None else format_id(design_id))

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
        if designs:
            label_status = "Distintivos pendientes de confirmar" if pending_labels else "Distintivos confirmados"
        self.label_status.set(label_status)

        if not self.images:
            self.count.set("No se encontraron imágenes JPG o JPEG.")
        else:
            included = len(self.images) - len(self.excluded_images)
            image_count = "1 imagen" if included == 1 else f"{included} imágenes"
            design_count = "1 diseño" if designs == 1 else f"{designs} diseños"
            self.count.set(f"{image_count} · {design_count} · {needs_review} por revisar")

        self.update_final_names()
        self.update_preview_actions()
        return pending_labels


def main():
    root = tk.Tk()
    ImageRenamer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
