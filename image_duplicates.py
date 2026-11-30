import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from threading import Event


@dataclass
class DuplicateScan:
    groups: list[list[Path]]
    unreadable: list[Path]


def scan_duplicates(images: Iterable[Path], cancelled: Event) -> DuplicateScan:
    by_digest: dict[bytes, list[Path]] = {}
    unreadable = []
    for path in images:
        if cancelled.is_set():
            break
        try:
            with path.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").digest()
        except OSError:
            unreadable.append(path)
            continue
        by_digest.setdefault(digest, []).append(path)

    return DuplicateScan([paths for paths in by_digest.values() if len(paths) > 1], unreadable)
