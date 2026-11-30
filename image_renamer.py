import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from image_selection import images_in_folder, select_images


class ImageRenamer(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=20)
        self.root = root
        self.folder = None
        self.images = []
        self.include_subfolders = tk.BooleanVar(self, False)
        self.source = tk.StringVar(self, "Abre una carpeta o selecciona archivos JPG o JPEG.")
        self.count = tk.StringVar(self, "0 imágenes")

        root.title("Image Renamer")
        root.geometry("820x500")
        root.minsize(520, 350)
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        ttk.Label(self, text="Selección de imágenes", font=("Segoe UI", 18, "bold")).grid(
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

        table = ttk.Frame(self)
        table.grid(row=3, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.image_list = ttk.Treeview(table, columns=("name", "folder"), show="headings")
        self.image_list.heading("name", text="Archivo", anchor="w")
        self.image_list.heading("folder", text="Carpeta", anchor="w")
        self.image_list.column("name", width=210, stretch=False)
        self.image_list.column("folder", width=450)
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.image_list.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.image_list.xview)
        self.image_list.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.image_list.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        ttk.Label(self, textvariable=self.count).grid(row=4, column=0, sticky="w", pady=(10, 0))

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
        self.images = images
        self.image_list.delete(*self.image_list.get_children())
        for path in images:
            folder = path.parent
            if self.folder is not None:
                folder = folder.relative_to(self.folder)
            location = str(folder) if folder.parts else "Carpeta principal"
            self.image_list.insert("", "end", values=(path.name, location))

        if not images:
            self.count.set("No se encontraron imágenes JPG o JPEG.")
        elif len(images) == 1:
            self.count.set("1 imagen")
        else:
            self.count.set(f"{len(images)} imágenes")


def main():
    root = tk.Tk()
    ImageRenamer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
