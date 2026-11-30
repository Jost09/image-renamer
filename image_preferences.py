import json
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from image_ids import MAX_ID, IdRegistry
from image_names import NameFormat


DEFAULT_OPTIONS = (
    "non-private", "full-private", "semi-private",
    "semi-private recessed grip", "semi-private t handle",
    "black", "grey", "white",
)
TRANSFER_FORMAT = "image-renamer-config"
TRANSFER_VERSION = 1


def preferences_path():
    local_data = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    return local_data / "ImageRenamer" / "distintivos.json"


@dataclass(frozen=True)
class AppPreferences:
    options: tuple[str, ...] = DEFAULT_OPTIONS
    suggestions: dict[str, str] = field(default_factory=dict)
    name_format: NameFormat = NameFormat()

    @classmethod
    def load_legacy(cls, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()
        return cls.from_data(data, legacy=True)

    @classmethod
    def from_data(cls, data, *, legacy=False):
        if not isinstance(data, dict):
            raise ValueError("Configuración inválida")
        options = data.get("options", list(DEFAULT_OPTIONS) if legacy else None)
        suggestions = data.get("suggestions", {} if legacy else None)
        if not isinstance(options, list) or not all(isinstance(value, str) for value in options):
            raise ValueError("Lista de distintivos inválida")
        if not isinstance(suggestions, dict) or not all(
            isinstance(value, str) for value in suggestions.values()
        ):
            raise ValueError("Equivalencias de distintivos inválidas")

        name_format = NameFormat()
        saved_format = data.get("name_format")
        try:
            if not isinstance(saved_format, dict):
                raise ValueError("Formato del nombre inválido")
            name_format = NameFormat(
                saved_format.get("separator", name_format.separator if legacy else None),
                saved_format.get("case", name_format.case if legacy else None),
            )
        except ValueError:
            if not legacy:
                raise
        return cls(tuple(options), suggestions, name_format)

    def to_data(self):
        return {
            "options": self.options,
            "suggestions": self.suggestions,
            "name_format": {"separator": self.name_format.separator, "case": self.name_format.case},
        }


class SettingsStore:
    def __init__(self, legacy_path):
        self.legacy_path = legacy_path
        self.id_registry = IdRegistry(legacy_path.with_name("ids.sqlite3"))

    @contextmanager
    def _transaction(self):
        with self.id_registry.transaction() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS preferences ("
                "slot INTEGER PRIMARY KEY CHECK (slot = 1), data TEXT NOT NULL)"
            )
            yield connection

    def load(self):
        if self.id_registry.path.exists():
            with self._transaction() as connection:
                row = connection.execute("SELECT data FROM preferences WHERE slot = 1").fetchone()
            if row is not None:
                return AppPreferences.from_data(json.loads(row[0]))
        return AppPreferences.load_legacy(self.legacy_path)

    def save(self, preferences):
        with self._transaction() as connection:
            self._save(connection, preferences)

    @staticmethod
    def _save(connection, preferences):
        connection.execute(
            "INSERT INTO preferences (slot, data) VALUES (1, ?) "
            "ON CONFLICT(slot) DO UPDATE SET data = excluded.data",
            (json.dumps(preferences.to_data(), ensure_ascii=False),),
        )

    def export_to(self, path, preferences):
        if path.resolve() in (self.legacy_path.resolve(), self.id_registry.path.resolve()):
            raise ValueError("Elige otro archivo para guardar la configuración exportada.")
        data = {
            "format": TRANSFER_FORMAT,
            "version": TRANSFER_VERSION,
            "preferences": preferences.to_data(),
            "registered_ids": sorted(self.id_registry.registered_ids()),
        }
        temporary = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False)
        temporary_path = Path(temporary.name)
        try:
            with temporary:
                json.dump(data, temporary, ensure_ascii=False, indent=2)
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)

    @staticmethod
    def read_transfer(path):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (ValueError, RecursionError) as error:
            raise ValueError("El archivo no contiene una configuración JSON válida.") from error
        if not isinstance(data, dict) or data.get("format") != TRANSFER_FORMAT:
            raise ValueError("El archivo no es una configuración exportada de Image Renamer.")
        version = data.get("version")
        if type(version) is not int or version != TRANSFER_VERSION:
            raise ValueError("La versión del archivo de configuración no es compatible.")
        preferences = AppPreferences.from_data(data.get("preferences"))
        try:
            json.dumps(preferences.to_data(), ensure_ascii=False).encode("utf-8")
        except UnicodeError as error:
            raise ValueError("La configuración contiene texto Unicode inválido.") from error
        ids = data.get("registered_ids")
        if not isinstance(ids, list) or any(type(value) is not int or not 1 <= value <= MAX_ID for value in ids):
            raise ValueError("El archivo contiene un registro de IDs inválido.")
        return preferences, ids

    def import_settings(self, preferences, ids):
        with self._transaction() as connection:
            self._save(connection, preferences)
            connection.executemany(
                "INSERT INTO design_ids (id) VALUES (?) ON CONFLICT(id) DO NOTHING",
                ((value,) for value in ids),
            )
