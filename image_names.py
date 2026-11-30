import re
import unicodedata
from dataclasses import dataclass
from tkinter import messagebox, simpledialog, ttk

from image_ids import format_id


CASE_OPTIONS = {
    "Minúsculas": str.lower,
    "Mayúsculas": str.upper,
    "Capitalización por palabra": str.title,
}
INVALID_NAME_CHARACTERS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"{prefix}{digit}" for prefix in ("COM", "LPT") for digit in "123456789¹²³"),
}


def is_reserved_name(name: str) -> bool:
    return name.partition(".")[0].rstrip(" ").upper() in RESERVED_NAMES


@dataclass(frozen=True)
class NameFormat:
    separator: str = "-"
    case: str = "Minúsculas"

    def __post_init__(self):
        if (
            not isinstance(self.separator, str)
            or len(self.separator) != 1
            or INVALID_NAME_CHARACTERS.search(self.separator)
            or (self.separator.isspace() and self.separator != " ")
        ):
            raise ValueError("Escribe un solo carácter válido para el separador.")
        if not isinstance(self.case, str) or self.case not in CASE_OPTIONS:
            raise ValueError("Elige una opción de capitalización.")

    def format_words(self, text: str) -> str:
        decomposed = unicodedata.normalize("NFD", text)
        without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
        words = CASE_OPTIONS[self.case](unicodedata.normalize("NFC", without_accents)).split()
        return self.separator.join(words)

    def filename(self, title: str, design_id: int, label: str, extension: str) -> str:
        formatted_title = self.format_words(title)
        formatted_label = self.format_words(label)
        if not formatted_title or not formatted_label:
            raise ValueError("El título y el distintivo deben contener texto.")

        stem = self.separator.join((formatted_title, format_id(design_id), formatted_label))
        name = stem + extension
        if INVALID_NAME_CHARACTERS.search(name):
            raise ValueError("El título o el distintivo contiene caracteres no válidos en Windows.")
        if is_reserved_name(name):
            raise ValueError("El nombre está reservado en Windows.")
        if len(name.encode("utf-16-le")) > 510:
            raise ValueError("El nombre supera el límite de 255 caracteres de Windows.")
        return name


class NameFormatDialog(simpledialog.Dialog):
    def __init__(self, parent, name_format):
        self.name_format = name_format
        super().__init__(parent, "Formato del nombre")

    def body(self, body):
        ttk.Label(body, text="Separador").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        self.separator = ttk.Entry(body, width=5)
        self.separator.insert(0, self.name_format.separator)
        self.separator.select_range(0, "end")
        self.separator.grid(row=0, column=1, sticky="w")

        ttk.Label(body, text="Capitalización").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
        self.case = ttk.Combobox(body, values=tuple(CASE_OPTIONS), state="readonly", width=26)
        self.case.set(self.name_format.case)
        self.case.grid(row=1, column=1, sticky="ew")
        return self.separator

    def buttonbox(self):
        actions = ttk.Frame(self, padding=(5, 4, 5, 10))
        ttk.Button(actions, text="Cancelar", command=self.cancel).pack(side="right")
        ttk.Button(actions, text="Guardar formato", command=self.ok).pack(side="right", padx=(0, 8))
        actions.pack(fill="x")
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        try:
            self.result = NameFormat(self.separator.get(), self.case.get())
        except ValueError as error:
            messagebox.showwarning("Formato del nombre", str(error), parent=self)
            return False
        return True
