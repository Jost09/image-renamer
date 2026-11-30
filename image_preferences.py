import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from image_names import NameFormat


DEFAULT_OPTIONS = (
    "non-private", "full-private", "semi-private",
    "semi-private recessed grip", "semi-private t handle",
    "black", "grey", "white",
)


def preferences_path():
    local_data = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    return local_data / "ImageRenamer" / "distintivos.json"


@dataclass(frozen=True)
class AppPreferences:
    options: tuple[str, ...] = DEFAULT_OPTIONS
    suggestions: dict[str, str] = field(default_factory=dict)
    name_format: NameFormat = NameFormat()

    @classmethod
    def load(cls, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()

        if not isinstance(data, dict):
            raise ValueError("Configuración inválida")
        options = data.get("options", list(DEFAULT_OPTIONS))
        suggestions = data.get("suggestions", {})
        if not isinstance(options, list) or not all(isinstance(value, str) for value in options):
            raise ValueError("Lista de distintivos inválida")
        if not isinstance(suggestions, dict) or not all(
            isinstance(value, str) for value in suggestions.values()
        ):
            raise ValueError("Equivalencias de distintivos inválidas")

        name_format = NameFormat()
        saved_format = data.get("name_format")
        if isinstance(saved_format, dict):
            try:
                name_format = NameFormat(
                    saved_format.get("separator", name_format.separator),
                    saved_format.get("case", name_format.case),
                )
            except ValueError:
                # A damaged format should not discard saved label choices.
                pass
        return cls(tuple(options), suggestions, name_format)

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False)
        temporary_path = Path(temporary.name)
        try:
            with temporary:
                data = {
                    "options": self.options,
                    "suggestions": self.suggestions,
                    "name_format": {"separator": self.name_format.separator, "case": self.name_format.case},
                }
                json.dump(data, temporary, ensure_ascii=False, indent=2)
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
