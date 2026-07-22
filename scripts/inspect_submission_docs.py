from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}


def xml_text(raw: bytes) -> str:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return ""
    parts: list[str] = []
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"t", "instrText"} and node.text:
            parts.append(node.text)
    return " ".join(parts)


def read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        chunks = []
        for name in sorted(archive.namelist()):
            if name.startswith("word/") and name.endswith(".xml"):
                chunks.append(xml_text(archive.read(name)))
        return "\n".join(chunks)


def read_pptx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        chunks = []
        slide_names = [
            name
            for name in archive.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        ]
        slide_names.sort(key=lambda name: int(re.search(r"slide(\d+)\.xml", name).group(1)))
        for index, name in enumerate(slide_names, 1):
            text = xml_text(archive.read(name)).strip()
            chunks.append(f"\n--- SLIDE {index} ---\n{text}")
        return "\n".join(chunks)


def read_office(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return read_docx(path)
    if suffix == ".pptx":
        return read_pptx(path)
    return ""


def main() -> None:
    for raw_path in sys.argv[1:]:
        path = Path(raw_path)
        print(f"\n===== {path.name} =====")
        if not path.exists():
            print("MISSING")
            continue
        text = read_office(path)
        text = re.sub(r"\s+", " ", text).strip()
        print(text[:8000])


if __name__ == "__main__":
    main()
