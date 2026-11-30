import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


DESIGN_NUMBER = re.compile(r"[0-9]+")
KNOWN_SUFFIXES = {"n", "o", "s", "black", "grey", "white"}
Design = int | str


@dataclass(frozen=True)
class LabelPart:
    source: str
    replacement: str | None = None


@dataclass(frozen=True)
class SpecialRules:
    enabled: bool = False
    groups: tuple[str, ...] = ()
    labels: tuple[LabelPart, ...] = ()


@dataclass(frozen=True)
class DetectedImage:
    path: Path
    suffix: str | None
    review_reason: str = ""
    special_labels: tuple[LabelPart, ...] = ()

    @property
    def label_parts(self) -> tuple[LabelPart, ...]:
        if self.special_labels:
            return self.special_labels
        return () if self.suffix is None else (LabelPart(self.suffix),)


def design_sort_key(design: Design) -> tuple[bool, int | str]:
    return (False, design) if isinstance(design, int) else (True, design.casefold())


def design_title(design: Design) -> str:
    return f"Diseño {design}"


def _whole_text(value: str) -> re.Pattern[str]:
    # Underscores, hyphens and spaces can separate parts of a filename.
    return re.compile(r"(?<![^\W_])" + re.escape(value) + r"(?![^\W_])", re.IGNORECASE)


def _special_labels(
    stem: str, marker: re.Match[str], patterns: list[tuple[re.Pattern[str], LabelPart]],
) -> tuple[tuple[LabelPart, ...], bool]:
    matches = [
        (match, rule)
        for pattern, rule in patterns
        for match in pattern.finditer(stem)
        if match.end() <= marker.start() or match.start() >= marker.end()
    ]
    if not matches:
        return (), False

    parts = []
    seen = set()
    unknown_suffix = False
    previous_end = 0
    for match, rule in sorted(matches, key=lambda item: (item[0].start(), -len(item[0][0]))):
        if match.start() < previous_end:
            continue
        gap = stem[max(marker.end(), previous_end):match.start()].strip(" \t_.-")
        if gap:
            parts.append(LabelPart(gap))
            unknown_suffix |= gap.casefold() not in KNOWN_SUFFIXES
        key = rule.source.casefold()
        if key not in seen:
            parts.append(LabelPart(match[0], rule.replacement))
            seen.add(key)
        previous_end = match.end()
    gap = stem[max(marker.end(), previous_end):].strip(" \t_.-")
    if gap:
        parts.append(LabelPart(gap))
        unknown_suffix |= gap.casefold() not in KNOWN_SUFFIXES
    return tuple(parts), unknown_suffix


def detect_designs(
    images: Iterable[Path], rules: SpecialRules = SpecialRules(),
) -> dict[Design | None, list[DetectedImage]]:
    groups: dict[Design | None, list[DetectedImage]] = {}
    group_patterns = [(_whole_text(text), text) for text in rules.groups] if rules.enabled else []
    label_patterns = [(_whole_text(rule.source), rule) for rule in rules.labels] if rules.enabled else []

    for path in images:
        stem = path.stem
        matches = [(match, text) for pattern, text in group_patterns if (match := pattern.search(stem))]
        if len(matches) > 1:
            reason = "Coincide con varios grupos: " + ", ".join(text for _, text in matches)
            groups.setdefault(None, []).append(DetectedImage(path, None, reason))
            continue

        if matches:
            marker, text = matches[0]
            design = int(text) if DESIGN_NUMBER.fullmatch(text) else text
        elif marker := DESIGN_NUMBER.match(stem):
            design = int(marker[0])
        else:
            groups.setdefault(None, []).append(DetectedImage(path, None, "Falta el número inicial"))
            continue

        remainder = stem[marker.end():]
        suffix = remainder.strip(" \t_.-") if matches else remainder.strip()
        labels, unknown_suffix = _special_labels(stem, marker, label_patterns)
        review_reason = ""
        if labels:
            suffix = " · ".join(part.source for part in labels)
            if unknown_suffix:
                review_reason = "Sufijo desconocido"
        elif suffix and not matches and not remainder[0].isspace():
            review_reason = "Falta un espacio tras el número"
        elif suffix and suffix.casefold() not in KNOWN_SUFFIXES:
            review_reason = "Sufijo desconocido"

        groups.setdefault(design, []).append(DetectedImage(path, suffix, review_reason, labels))

    ordered = {key: groups[key] for key in sorted((key for key in groups if key is not None), key=design_sort_key)}
    if None in groups:
        ordered[None] = groups[None]
    return ordered
