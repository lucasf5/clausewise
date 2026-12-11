import re
from dataclasses import dataclass

_HEADING = re.compile(
    r"""^\s*(
        (cl[aá]usula|clause|section|se[cç][aã]o|article|artigo|art\.)\s+([0-9]+|[ivxlc]+|[a-z]+)\b.*
        | [0-9]{1,2}(\.[0-9]{1,2})?[.)]?\s+[A-ZÀ-Ý][^\n]{2,120}
        | [A-ZÀ-Ý][A-ZÀ-Ý0-9 ,;/&()-]{3,80}
    )\s*$""",
    re.IGNORECASE | re.VERBOSE,
)
_MAX_HEADING = 300


@dataclass(frozen=True, slots=True)
class Segment:
    heading: str
    text: str


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 140:
        return False
    if (
        re.match(r"^[0-9]{1,2}(\.[0-9]{1,2})?[.)]?\s", stripped)
        and stripped.endswith((".", ";", ":"))
        and len(stripped) > 60
    ):
        return False
    return bool(_HEADING.match(stripped))


def segment(text: str) -> list[Segment]:
    segments: list[Segment] = []
    heading = "Preamble"
    body: list[str] = []

    def flush() -> None:
        content = "\n".join(body).strip()
        if content:
            segments.append(Segment(heading=heading[:_MAX_HEADING], text=content))

    for line in text.splitlines():
        if _is_heading(line):
            flush()
            heading, body = line.strip(), []
        else:
            body.append(line)
    flush()

    if len(segments) <= 1:
        return [
            Segment(heading=f"Paragraph {index}", text=paragraph.strip())
            for index, paragraph in enumerate(re.split(r"\n\s*\n", text), start=1)
            if paragraph.strip()
        ]
    return segments
