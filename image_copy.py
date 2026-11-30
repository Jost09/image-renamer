from pathlib import Path
from shutil import copyfileobj


def copy_images(destination: Path, names: dict[Path, str]) -> dict[Path, str]:
    failures = {}
    for source, name in names.items():
        try:
            _copy_image(source, destination / name)
        except OSError as error:
            failures[source] = str(error)
    return failures


def _copy_image(source: Path, target: Path) -> None:
    with source.open("rb") as original:
        # Exclusive creation protects files that appear after the preview check.
        output = target.open("xb")
        try:
            with output:
                copyfileobj(original, output)
        except OSError as error:
            try:
                target.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise OSError(f"{error}\nNo se pudo quitar la copia incompleta. {cleanup_error}") from error
            raise
