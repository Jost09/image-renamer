from collections.abc import Iterable
from os import walk
from pathlib import Path


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def select_images(paths: Iterable[str | Path]) -> list[Path]:
    return sorted(
        {
            path for path in map(Path, paths)
            if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()
        },
        key=lambda path: (str(path).casefold(), str(path)),
    )


def _raise_scan_error(error):
    raise error


def images_in_folder(folder: Path, include_subfolders: bool = False) -> list[Path]:
    if not include_subfolders:
        return select_images(folder.iterdir())

    paths = []
    for directory, subfolders, files in walk(folder, onerror=_raise_scan_error):
        current = Path(directory)
        # Windows junctions can point to folders outside the selected tree or back into it.
        subfolders[:] = [name for name in subfolders if not (current / name).is_junction()]
        paths.extend(current / name for name in files)
    return select_images(paths)
