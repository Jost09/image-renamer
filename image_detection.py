import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


DESIGN_NUMBER = re.compile(r"[0-9]+")
KNOWN_SUFFIXES = {"n", "o", "s", "black", "grey", "white"}


@dataclass(frozen=True)
class DetectedImage:
    path: Path
    suffix: str | None
    review_reason: str = ""


def detect_designs(images: Iterable[Path]) -> dict[int | None, list[DetectedImage]]:
    groups: dict[int | None, list[DetectedImage]] = {}

    for path in images:
        stem = path.stem
        number = DESIGN_NUMBER.match(stem)
        if number is None:
            groups.setdefault(None, []).append(DetectedImage(path, None, "Falta el número inicial"))
            continue

        remainder = stem[number.end():]
        suffix = remainder.strip()
        review_reason = ""
        if suffix and not remainder[0].isspace():
            review_reason = "Falta un espacio tras el número"
        elif suffix and suffix.casefold() not in KNOWN_SUFFIXES:
            review_reason = "Sufijo desconocido"

        groups.setdefault(int(number[0]), []).append(DetectedImage(path, suffix, review_reason))

    return dict(sorted(groups.items(), key=lambda group: (group[0] is None, group[0] or 0)))
