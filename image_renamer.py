import ctypes
import sqlite3
import tkinter as tk
from collections import Counter, defaultdict
from ctypes import wintypes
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
from image_ids import BatchIdsDialog, format_id
from image_labels import BatchLabelsDialog, LabelOptionsDialog
from image_names import INVALID_NAME_CHARACTERS, NameFormatDialog, is_reserved_name
from image_preferences import AppPreferences, SettingsStore, preferences_path
from image_selection import IMAGE_EXTENSIONS, images_in_folder, select_images
from image_theme import apply_theme, checkbox_row_at_click, tree_checkboxes
from special_rules_dialog import SpecialRulesDialog


EMPTY_SOURCE = "Abre una carpeta o selecciona archivos JPG, JPEG, PNG o WebP."
INSTANCE_MUTEX = r"Local\ImageRenamer-8DB5BE69-DF2C-4628-8B4D-C327BFA7284B"
ERROR_ALREADY_EXISTS = 183
CONFIG_FILE_TYPES = (("Configuración de Image Renamer", "*.json"),)
RENAME_ACTION = "Renombrar imágenes"
ASSETS = Path(__file__).resolve().with_name("assets")
PREVIEW_COLUMNS = (
    ("#0", "Diseño / original", 165, 115),
    ("id", "ID", 65, 54),
    ("name", "Nombre de salida", 265, 155),
    ("output", "Estado de salida", 195, 140),
)


class ImageRenamer(ttk.Frame):
    def __init__(self, root, settings_path=None):
        apply_theme(root)
        super().__init__(root, padding=(18, 10, 18, 18), style="Shell.TFrame")
        self.root = root
        self.folder = None
        self.images = []
        self.removed_images = set()
        self.settings = SettingsStore(settings_path if settings_path is not None else preferences_path())
        self.id_registry = self.settings.id_registry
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
        self.source = tk.StringVar(self, EMPTY_SOURCE)
        self.count = tk.StringVar(self, "0 imágenes")
        self.duplicate_status = tk.StringVar(self, "")
        self.duplicate_scan = None
        self.duplicate_groups = []
        self.unreadable_images = set()
        self.excluded_images = set()
        self.destination = None
        self.destination_names = None
        self.copied_names = {}
        self.copying = False
        self.destination_status = tk.StringVar(self, "")
        self.preview_status = tk.StringVar(self, "")
        self.copy_status = tk.StringVar(self, "")
        self.review_path = None
        self.selecting_source = False
        self.closed = False

        root.title("Image Renamer")
        root.geometry("1200x710")
        root.minsize(900, 625)
        root.iconbitmap(default=str(ASSETS / "image-renamer.ico"))
        self.brand_icon = tk.PhotoImage(master=root, file=str(ASSETS / "image-renamer.png"))
        menu = tk.Menu(root)
        settings_menu = tk.Menu(menu, tearoff=False)
        settings_menu.add_command(label="Formato del nombre…", command=self.edit_name_format)
        settings_menu.add_command(label="Configurar lista de distintivos…", command=self.edit_label_options)
        settings_menu.add_separator()
        settings_menu.add_command(label="Exportar configuración…", command=self.export_settings)
        settings_menu.add_command(label="Importar configuración…", command=self.import_settings)
        menu.add_cascade(label="Configuración", menu=settings_menu)
        root.configure(menu=menu)
        self.pack(fill="both", expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        brand = ttk.Frame(self, style="Shell.TFrame", padding=(0, 3, 0, 8))
        brand.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(brand, image=self.brand_icon, style="Brand.TLabel").pack(side="left", padx=(0, 8))
        ttk.Label(brand, text="Image Renamer", style="Brand.TLabel").pack(side="left")
        self.build_workflow()
        self.build_preview()
        self.required_controls = {
            "source": (self.folder_button, self.files_button),
            "title": (self.title_field,),
            "label": (self.label_button,),
            "ids": (self.id_button,),
            "destination": (self.destination_button, self.new_destination_button),
            "destination_check": (self.check_destination_button, self.destination_button),
            "review": (self.review_button,),
        }

        try:
            self.preferences = self.settings.load()
        except (OSError, ValueError, sqlite3.Error):
            self.preferences = AppPreferences()
            messagebox.showwarning(
                "Configuración", "No se pudo leer la configuración. Se usaron los valores iniciales.", parent=root,
            )

        self.batch_title.trace_add("write", self.update_final_names)
        self.update_batch_details()

    def build_workflow(self):
        workflow = ttk.Frame(self, style="Panel.TFrame", padding=(15, 12))
        workflow.grid(row=1, column=0, padx=(0, 14), sticky="ns")
        workflow.columnconfigure(0, weight=1, minsize=300)
        ttk.Label(workflow, text="Preparar lote", style="Heading.TLabel").grid(row=0, column=0, sticky="w")

        source = self.workflow_step(workflow, 1, "Imágenes de origen")
        source.columnconfigure((0, 1), weight=1)
        self.folder_button = ttk.Button(source, text="Abrir carpeta…", style="Action.TButton", command=self.open_folder)
        self.folder_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.files_button = ttk.Button(source, text="Seleccionar archivos…", command=self.open_files)
        self.files_button.grid(row=0, column=1, sticky="ew")
        self.subfolder_checkbox = ttk.Checkbutton(
            source, text="Incluir subcarpetas", variable=self.include_subfolders, command=self.refresh_folder,
        )
        self.subfolder_checkbox.grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 0))

        naming = self.workflow_step(workflow, 2, "Título común")
        self.title_field = ttk.Entry(naming, textvariable=self.batch_title, style="Workflow.TEntry", width=20)
        self.title_field.pack(fill="x")

        labels = self.workflow_step(workflow, 3, "Distintivos")
        self.label_button = ttk.Button(
            labels, text="Confirmar distintivos…", style="Action.TButton", command=self.edit_batch_labels,
        )
        self.label_button.pack(fill="x")

        ids = self.workflow_step(workflow, 4, "IDs de diseño")
        self.id_button = ttk.Button(ids, text="Asignar IDs…", style="Action.TButton", command=self.edit_batch_ids)
        self.id_button.pack(fill="x")

        output = self.workflow_step(workflow, 5, "Carpeta de salida")
        output.columnconfigure((0, 1), weight=1)
        self.destination_button = ttk.Button(
            output, text="Elegir carpeta…", style="Action.TButton", command=self.choose_destination,
        )
        self.destination_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.new_destination_button = ttk.Button(output, text="Nueva carpeta…", command=self.create_destination)
        self.new_destination_button.grid(row=0, column=1, sticky="ew")
        self.destination_status_label = ttk.Label(
            output, textvariable=self.destination_status, style="Muted.TLabel", width=1,
        )
        self.destination_status_label.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.destination_status_label.grid_remove()

        completion = ttk.Frame(workflow)
        completion.grid(row=6, column=0, sticky="ew", pady=(16, 0))
        self.copy_button = ttk.Button(
            completion, text=f"{RENAME_ACTION}…", style="Primary.TButton", command=self.copy_preview,
        )
        self.copy_button.pack(fill="x")
        self.copy_status_label = ttk.Label(completion, textvariable=self.copy_status, wraplength=280, justify="left")
        self.copy_status_label.pack(fill="x", pady=(7, 0))

    @staticmethod
    def workflow_step(parent, number, title):
        step = ttk.Frame(parent)
        step.grid(row=number, column=0, sticky="ew", pady=(7, 0))
        ttk.Label(step, text=f"{number}.  {title}", style="Step.TLabel").pack(anchor="w", pady=(0, 4))
        controls = ttk.Frame(step)
        controls.pack(fill="x")
        return controls

    def build_preview(self):
        preview = ttk.Frame(self, style="Panel.TFrame", padding=(15, 13))
        preview.grid(row=1, column=1, sticky="nsew")
        preview.columnconfigure(0, weight=1)
        preview.rowconfigure(3, weight=1)
        header = ttk.Frame(preview)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text="Vista previa", style="Heading.TLabel").pack(side="left")
        ttk.Label(header, textvariable=self.count, style="Count.TLabel").pack(side="right")
        source_label = ttk.Label(preview, textvariable=self.source, style="Muted.TLabel", width=1)
        source_label.grid(row=1, column=0, sticky="ew", pady=(4, 8))
        source_label.bind("<Configure>", lambda event: source_label.configure(wraplength=event.width))

        tools = ttk.Frame(preview)
        tools.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.rules_button = ttk.Button(tools, text="Funciones especiales…", command=self.edit_special_rules)
        self.duplicate_button = ttk.Button(tools, text="Duplicados…", command=self.edit_duplicate_choices)
        self.check_destination_button = ttk.Button(tools, text="Comprobar destino", command=self.check_destination)
        for button in (self.rules_button, self.duplicate_button, self.check_destination_button):
            button.pack(side="left", padx=(0, 6))
            button.state(["disabled"])

        table = ttk.Frame(preview)
        table.grid(row=3, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.image_list = ttk.Treeview(
            table, columns=("id", "name", "output", "label", "duplicate", "suffix", "review", "folder"),
            selectmode="extended", style="Preview.Treeview", height=5,
        )
        self.checkboxes = tree_checkboxes(self.image_list)
        for column, title, width, minimum in (
            *PREVIEW_COLUMNS,
            ("label", "Distintivo", 170, 170), ("duplicate", "Archivos idénticos", 145, 145),
            ("suffix", "Sufijo", 95, 95), ("review", "Revisión", 195, 195),
            ("folder", "Carpeta de origen", 160, 160),
        ):
            self.image_list.heading(column, text=title, anchor="w")
            self.image_list.column(column, width=width, minwidth=minimum, stretch=False)
        self.image_list.bind("<Configure>", self.resize_preview_columns)
        self.image_list.tag_configure("conflict", background="#ffe4d9")
        self.image_list.tag_configure("pending", background="#fff5dc")
        self.image_list.tag_configure("excluded", foreground="#65748b")
        self.image_list.tag_configure("design", background="#f2f6ff", font=("Segoe UI", 10, "bold"))
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.image_list.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.image_list.xview)
        self.image_list.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.image_list.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        selection_hint = ttk.Label(
            preview, text="Las casillas marcadas se incluyen. Usa Ctrl o Mayús para seleccionar varias filas.",
            style="Muted.TLabel", width=1,
        )
        selection_hint.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        selection_hint.bind("<Configure>", lambda event: selection_hint.configure(wraplength=event.width))
        photo_actions = ttk.Frame(preview)
        photo_actions.grid(row=5, column=0, sticky="ew", pady=(6, 0))
        self.review_button = ttk.Button(photo_actions, text="Ver foto pendiente", command=self.show_pending_photo)
        self.override_button = ttk.Button(photo_actions, text="Corregir distintivo…", command=self.edit_image_label)
        for button in (self.review_button, self.override_button):
            button.pack(side="left", padx=(0, 6))
        batch_actions = ttk.Frame(preview)
        batch_actions.grid(row=6, column=0, sticky="ew", pady=(6, 0))
        self.include_button = ttk.Button(
            batch_actions, text="Incluir selección",
            command=lambda: self.set_image_inclusion(self.selected_images(), included=True),
        )
        self.exclude_button = ttk.Button(
            batch_actions, text="Excluir selección",
            command=lambda: self.set_image_inclusion(self.selected_images(), included=False),
        )
        self.remove_button = ttk.Button(batch_actions, text="Quitar selección", command=self.remove_selected_images)
        self.clear_button = ttk.Button(batch_actions, text="Limpiar lote", command=self.clear_images)
        for button in (self.include_button, self.exclude_button, self.remove_button, self.clear_button):
            button.pack(side="left", padx=(0, 6))
        ttk.Label(preview, textvariable=self.preview_status, style="Muted.TLabel").grid(
            row=7, column=0, sticky="ew", pady=(9, 0),
        )
        ttk.Label(preview, textvariable=self.duplicate_status, style="Muted.TLabel").grid(
            row=8, column=0, sticky="ew", pady=(2, 0),
        )
        self.image_list.bind("<<TreeviewSelect>>", self.update_preview_actions)
        self.image_list.bind("<Button-1>", self.on_checkbox_click)
        self.image_list.bind("<space>", self.toggle_selected_checkboxes)

    def resize_preview_columns(self, event):
        preferred = sum(width for _, _, width, _ in PREVIEW_COLUMNS)
        minimum = sum(width for _, _, _, width in PREVIEW_COLUMNS)
        space = max(0, min(preferred - minimum, event.width - minimum - 4))
        for column, _, width, limit in PREVIEW_COLUMNS:
            self.image_list.column(column, width=limit + (width - limit) * space // (preferred - minimum))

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
            self.unreadable_images = set(result.unreadable)
            self.update_duplicate_status()

            if result.groups:
                self.edit_duplicate_choices()
            else:
                self.update_batch_details()

        self.duplicate_scan = cancelled, self.after(50, show_results)

    def update_duplicate_status(self):
        group_count = len(self.duplicate_groups)
        group_label = "grupo" if group_count == 1 else "grupos"
        status = f"{group_count} {group_label} de archivos idénticos"
        error_count = len(self.unreadable_images)
        if error_count:
            file_label = "archivo" if error_count == 1 else "archivos"
            status += f" · {error_count} {file_label} sin analizar"
        self.duplicate_status.set(status)
        self.duplicate_button.state(["!disabled"] if group_count else ["disabled"])
        for path, (row, _, _) in self.image_rows.items():
            self.image_list.set(row, "duplicate", "No se pudo leer" if path in self.unreadable_images else "")
        self.update_duplicate_rows()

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
        self.destination_status.set(f"Destino: {folder.name or folder}")
        self.destination_status_label.grid()
        self.check_destination_button.state(["!disabled"])
        self.check_destination()

    def check_destination(self):
        if self.destination is None:
            return {}

        try:
            self.destination_names = {entry.name.casefold() for entry in self.destination.iterdir()}
        except OSError:
            self.destination_names = None
        return self.update_final_names()

    def copy_preview(self):
        if self.copying or self.duplicate_scan is not None or self.destination is None:
            return

        destination = self.destination
        names = self.check_destination()
        if not names:
            messagebox.showwarning(
                RENAME_ACTION, self.copy_status.get(), parent=self.root,
            )
            return
        quantity = "1 imagen" if len(names) == 1 else f"{len(names)} imágenes"
        if not messagebox.askokcancel(
            RENAME_ACTION, f"¿Guardar {quantity} con los nombres de la vista previa? Se crearán copias en:\n\n{destination}",
            parent=self.root,
        ):
            return

        if self.check_destination() != names:
            messagebox.showwarning(
                RENAME_ACTION, f"La vista previa cambió. {self.copy_status.get()}", parent=self.root,
            )
            return

        self.copying = True
        self.update_final_names()
        dialog = tk.Toplevel(self.root, padx=16, pady=16)
        dialog.title(RENAME_ACTION)
        dialog.transient(self.root)
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        status = ttk.Label(dialog, text="Renombrando imágenes…")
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
                    RENAME_ACTION, f"Imágenes copiadas: {len(copied)}\n\n{destination}", parent=self.root,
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

    def selected_images(self):
        return [self.paths_by_row[row] for row in self.image_list.selection() if row in self.paths_by_row]

    def selected_image(self):
        paths = self.selected_images()
        return paths[0] if len(paths) == 1 else None

    def show_pending_photo(self):
        if self.review_path is None:
            return
        row, _, _ = self.image_rows[self.review_path]
        self.image_list.selection_set(row)
        self.image_list.focus(row)
        self.image_list.see(row)
        self.image_list.focus_set()

    def update_preview_actions(self, _event=None):
        paths = self.selected_images()
        path = paths[0] if len(paths) == 1 else None
        excluded = path in self.excluded_images
        editable = path is not None and not excluded and self.image_rows[path][1] is not None
        self.override_button.state(["!disabled"] if editable else ["disabled"])
        can_include = not self.copying and any(photo in self.excluded_images for photo in paths)
        can_exclude = not self.copying and any(photo not in self.excluded_images for photo in paths)
        self.include_button.state(["!disabled"] if can_include else ["disabled"])
        self.exclude_button.state(["!disabled"] if can_exclude else ["disabled"])
        reviewing = path is not None and path == self.review_path
        self.override_button.state(["alternate"] if reviewing and editable else ["!alternate"])
        self.include_button.state(["alternate"] if reviewing and excluded else ["!alternate"])
        self.exclude_button.state(["alternate"] if reviewing and not excluded else ["!alternate"])
        self.remove_button.state(["!disabled"] if paths and not self.copying else ["disabled"])
        self.clear_button.state(["!disabled"] if self.images and not self.copying else ["disabled"])

    def clear_images(self):
        if self.copying:
            return

        self.folder = None
        self.removed_images.clear()
        self.subfolder_checkbox.state(["!disabled"])
        self.source.set(EMPTY_SOURCE)
        self.show_images([])

    def remove_selected_images(self):
        if self.copying:
            return
        removed = set(self.selected_images())
        if not removed:
            return

        if self.folder is not None:
            self.removed_images.update(removed)
        remaining = [path for path in self.images if path not in removed]
        if not remaining:
            self.show_images([])
            return

        was_scanning = self.duplicate_scan is not None
        self.cancel_duplicate_scan()
        self.images = remaining
        self.excluded_images.difference_update(removed)
        parents = set()
        for path in removed:
            row, design, _ = self.image_rows.pop(path)
            parents.add((self.image_list.parent(row), design))
            self.paths_by_row.pop(row)
            self.label_overrides.pop(path, None)
            self.copied_names.pop(path, None)
            self.image_list.delete(row)

        for parent, design in parents:
            if not self.image_list.get_children(parent):
                self.image_list.delete(parent)
                self.design_rows.pop(design, None)
                self.batch_ids.pop(design, None)

        if was_scanning:
            self.start_duplicate_scan()
        else:
            self.duplicate_groups = [
                kept for group in self.duplicate_groups
                if len(kept := [path for path in group if path not in removed]) > 1
            ]
            self.unreadable_images.difference_update(removed)
            self.update_duplicate_status()
        self.update_batch_details()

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

    def on_checkbox_click(self, event):
        if event.state & 0x0005:  # Shift or Ctrl selects preview rows without changing inclusion.
            return
        path = self.paths_by_row.get(checkbox_row_at_click(event))
        if path is not None:
            self.set_image_inclusion((path,), included=path in self.excluded_images)
            return "break"

    def toggle_selected_checkboxes(self, _event):
        paths = self.selected_images()
        if paths:
            self.set_image_inclusion(paths, included=all(path in self.excluded_images for path in paths))
            return "break"

    def set_image_inclusion(self, paths, *, included):
        if self.copying or not paths:
            return
        if included:
            self.excluded_images.difference_update(paths)
        else:
            self.excluded_images.update(paths)
        self.update_duplicate_rows()
        self.update_batch_details()

    def edit_name_format(self):
        dialog = NameFormatDialog(self.root, self.preferences.name_format)
        if dialog.result is None or dialog.result == self.preferences.name_format:
            return

        preferences = replace(self.preferences, name_format=dialog.result)
        try:
            self.settings.save(preferences)
        except (OSError, sqlite3.Error):
            messagebox.showerror("Formato del nombre", "No se pudo guardar el formato.", parent=self.root)
            return

        self.preferences = preferences
        self.update_final_names()

    def export_settings(self):
        title = "Exportar configuración"
        path = filedialog.asksaveasfilename(
            title=title, parent=self.root, filetypes=CONFIG_FILE_TYPES,
            defaultextension=".json", initialfile="ImageRenamer-config.json",
        )
        if not path:
            return
        try:
            self.settings.export_to(Path(path), self.preferences)
        except ValueError as error:
            messagebox.showerror(title, str(error), parent=self.root)
            return
        except (OSError, sqlite3.Error):
            messagebox.showerror(title, "No se pudo exportar la configuración.", parent=self.root)
            return
        messagebox.showinfo(title, "Se exportaron los ajustes y el registro de IDs.", parent=self.root)

    def import_settings(self):
        title = "Importar configuración"
        path = filedialog.askopenfilename(title=title, parent=self.root, filetypes=CONFIG_FILE_TYPES)
        if not path:
            return
        try:
            preferences, ids = self.settings.read_transfer(Path(path))
        except ValueError as error:
            messagebox.showerror(title, str(error), parent=self.root)
            return
        except OSError:
            messagebox.showerror(title, "No se pudo leer el archivo de configuración.", parent=self.root)
            return
        if not messagebox.askokcancel(
            title,
            "Se reemplazarán la lista de distintivos, las equivalencias y el formato del nombre. "
            "Los IDs del archivo se añadirán al registro actual. ¿Importar la configuración?",
            parent=self.root,
        ):
            return
        try:
            self.settings.import_settings(preferences, ids)
        except (OSError, sqlite3.Error):
            messagebox.showerror(title, "No se pudo guardar la configuración importada.", parent=self.root)
            return
        self.preferences = preferences
        self.update_final_names()
        messagebox.showinfo(title, "Se importaron los ajustes y el registro de IDs.", parent=self.root)

    def preview_name(self, image, design, title, title_issue):
        path = image.path
        if path in self.excluded_images:
            return "", "Excluida", "excluded"
        if design is None:
            issue = "Revisa el grupo" if self.special_rules.enabled else "Falta número de diseño"
            return "", issue, "design"
        if title_issue:
            return "", title_issue, "title"
        label = self.photo_label(image)
        if not label:
            return "", "Falta confirmar distintivo", "label"
        design_id = self.batch_ids.get(design)
        if design_id is None:
            return "", "Falta asignar ID", "ids"

        try:
            return self.preferences.name_format.filename(title, design_id, label, path.suffix), "", None
        except ValueError as error:
            return "", str(error), "name"

    def update_final_names(self, *_):
        title = self.batch_title.get().strip()
        formatted_title = self.preferences.name_format.format_words(title)
        title_issue = ""
        if not formatted_title:
            title_issue = "Escribe el título común del lote."
        elif INVALID_NAME_CHARACTERS.search(formatted_title):
            title_issue = "Quita del título común los caracteres que Windows no admite."
        candidates = {
            path: self.preview_name(image, design, title, title_issue)
            for path, (_, design, image) in self.image_rows.items()
        }
        counts = Counter(name.casefold() for name, _, _ in candidates.values() if name)
        ready = {}
        blockers = {}
        copied = conflicts = pending = 0
        for path, (name, issue, blocker) in candidates.items():
            row, _, _ = self.image_rows[path]
            tag = ""
            if blocker == "excluded":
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
                    blocker = "conflict"
                    conflicts += 1
                elif self.destination_names is None:
                    if self.destination is None:
                        issue, blocker = "Falta carpeta de salida", "destination"
                    else:
                        issue, blocker = "Destino sin comprobar", "destination_check"
                    pending += 1
                elif already_copied:
                    issue = "Copiada"
                    copied += 1
                else:
                    issue = "Lista"
                    ready[path] = name
            else:
                if blocker in ("design", "name"):
                    tag = "pending"
                pending += 1
            if blocker:
                blockers.setdefault(blocker, (path, issue))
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
        self.update_copy_status(blockers, copied, can_copy)
        return ready if can_copy else {}

    def update_copy_status(self, blockers, copied, can_copy):
        self.review_path = None
        control = None
        style = "Warning.TLabel"
        if self.copying:
            status, style = "Renombrando imágenes…", "Info.TLabel"
        elif not self.image_rows:
            status, control = "Abre una carpeta o selecciona archivos para empezar.", "source"
        elif self.duplicate_scan is not None:
            status, style = "Buscando archivos idénticos. Espera a que termine la revisión.", "Info.TLabel"
        elif can_copy:
            status, style = f"Revisa la vista previa y pulsa {RENAME_ACTION}.", "Success.TLabel"
        else:
            status, control = self.next_copy_step(blockers, copied)
            if control is None:
                style = "Success.TLabel"

        self.copy_status.set(status)
        self.copy_status_label.configure(style=style)
        self.review_button.state(["!disabled"] if self.review_path is not None else ["disabled"])
        self.review_button.configure(
            text="Ver foto excluida" if self.review_path in self.excluded_images else "Ver foto pendiente",
        )
        highlighted = self.required_controls.get(control, ())
        for widget in {widget for widgets in self.required_controls.values() for widget in widgets}:
            widget.state(["alternate"] if widget in highlighted else ["!alternate"])
        self.update_preview_actions()

    def next_copy_step(self, blockers, copied):
        if "excluded" in blockers and len(self.excluded_images) == len(self.image_rows):
            self.review_path = blockers["excluded"][0]
            return "Todas las fotos están excluidas. Marca una casilla o pulsa Incluir selección.", "review"
        if "design" in blockers:
            self.review_path, issue = blockers["design"]
            return f"{issue}. Revisa el grupo con Funciones especiales o excluye la foto.", "review"
        if "title" in blockers:
            return blockers["title"][1], "title"
        if "label" in blockers:
            return "Confirma los distintivos que faltan.", "label"
        if "ids" in blockers:
            return "Asigna o reutiliza un ID para cada diseño pendiente.", "ids"
        if "name" in blockers:
            self.review_path, issue = blockers["name"]
            return issue + " Revisa el título o el distintivo de la foto.", "review"
        if "destination" in blockers:
            return "Elige o crea una carpeta de salida.", "destination"
        if "destination_check" in blockers:
            return "No se puede comprobar la carpeta de salida. Elige otra o comprueba el destino de nuevo.", "destination_check"
        if "conflict" in blockers:
            self.review_path, issue = blockers["conflict"]
            return f"{issue}. Revisa la foto y corrige su distintivo o exclúyela.", "review"
        return f"Copia completada. {copied} {'imagen copiada' if copied == 1 else 'imágenes copiadas'}.", None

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
            self.root, "Lista de distintivos", self.preferences, self.settings,
        )
        self.preferences = dialog.preferences

    def edit_batch_labels(self):
        if self.duplicate_scan is not None or not self.suffixes:
            return

        dialog = BatchLabelsDialog(self.root, self.suffixes, self.preferences, self.settings)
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
            filetypes=[("Imágenes JPG, JPEG, PNG y WebP", tuple(f"*{extension}" for extension in IMAGE_EXTENSIONS))],
        )
        if not paths:
            return

        images = select_images(paths)
        if not images:
            messagebox.showwarning(
                "Selección de imágenes", "Selecciona archivos JPG, JPEG, PNG o WebP disponibles.",
                parent=self.root,
            )
            return

        self.folder = None
        self.removed_images.clear()
        self.subfolder_checkbox.state(["disabled"])
        self.source.set("Archivos seleccionados")
        self.show_images(images)

    def refresh_folder(self):
        if self.folder is not None and not self.load_folder(self.folder, refresh=True):
            self.include_subfolders.set(not self.include_subfolders.get())

    def load_folder(self, folder, *, refresh=False):
        try:
            images = images_in_folder(folder, self.include_subfolders.get())
        except OSError:
            messagebox.showerror(
                "Abrir carpeta", f"No se pudo leer la carpeta seleccionada.\n\n{folder}",
                parent=self.root,
            )
            return False

        if not refresh:
            self.removed_images.clear()
        self.folder = folder
        self.subfolder_checkbox.state(["!disabled"])
        self.source.set(str(folder))
        self.show_images([path for path in images if path not in self.removed_images])
        return True

    def show_images(self, images):
        self.cancel_duplicate_scan()
        self.images = images
        self.special_rules = SpecialRules()
        self.rules_button.configure(text="Funciones especiales…")
        self.rules_button.state(["!disabled"] if images else ["disabled"])
        self.duplicate_groups = []
        self.unreadable_images.clear()
        self.excluded_images = set()
        self.duplicate_button.state(["disabled"])
        self.destination = None
        self.destination_names = None
        self.copied_names.clear()
        self.destination_status.set("")
        self.destination_status_label.grid_remove()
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
        selected = self.selected_images()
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
            parent = self.image_list.insert("", "end", text=label, open=True, tags=("design",))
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

        selected_rows = [self.image_rows[path][0] for path in selected if path in self.image_rows]
        if selected_rows:
            self.image_list.selection_set(*selected_rows)
            self.image_list.focus(selected_rows[0])
            self.image_list.see(selected_rows[0])

    def update_batch_details(self):
        self.active_designs = set()
        self.suffixes = {}
        pending_labels = False
        needs_review = 0
        for path, (row, design, image) in self.image_rows.items():
            label = ""
            design_id = None
            included = path not in self.excluded_images
            self.image_list.item(row, image=self.checkboxes[included])
            if included:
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
        for button in (self.destination_button, self.new_destination_button):
            button.state(["!disabled"] if self.images else ["disabled"])
        self.id_button.state(["!disabled"] if designs and self.duplicate_scan is None else ["disabled"])
        ids_confirmed = designs and self.active_designs <= self.batch_ids.keys()
        self.id_button.configure(text="Editar IDs…" if ids_confirmed else "Asignar IDs…")
        self.label_button.state(["!disabled"] if self.suffixes and self.duplicate_scan is None else ["disabled"])
        self.label_button.configure(
            text="Editar distintivos…" if self.suffixes and not pending_labels else "Confirmar distintivos…",
        )

        if not self.images:
            self.count.set(
                "No se encontraron imágenes JPG, JPEG, PNG o WebP."
                if self.folder is not None and not self.removed_images else "0 imágenes",
            )
        else:
            included = len(self.images) - len(self.excluded_images)
            image_count = "1 imagen" if included == 1 else f"{included} imágenes"
            design_count = "1 diseño" if designs == 1 else f"{designs} diseños"
            self.count.set(f"{image_count} · {design_count} · {needs_review} por revisar")

        self.update_final_names()


def main():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_mutex = kernel32.CreateMutexW
    create_mutex.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    create_mutex.restype = wintypes.HANDLE
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL

    ctypes.set_last_error(0)
    mutex = create_mutex(None, False, INSTANCE_MUTEX)
    error = ctypes.get_last_error()
    if not mutex:
        raise ctypes.WinError(error)
    try:
        if error == ERROR_ALREADY_EXISTS:
            return
        root = tk.Tk()
        ImageRenamer(root)
        root.mainloop()
    finally:
        close_handle(mutex)


if __name__ == "__main__":
    main()
