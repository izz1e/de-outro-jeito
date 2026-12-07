"""Prepare photos and selected PDF pages for multimodal reading."""

import re
from base64 import b64encode
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Sequence

import pymupdf
from PIL import Image, ImageOps

from src.exemplo import example_pdf

MAX_ITEMS = 3
PHOTO_FORMATS = ["JPEG", "PNG", "WEBP"]


class StudyError(ValueError):
    """An error message that can be shown to the learner."""


@dataclass(frozen=True)
class Document:
    name: str
    total: int
    path: str | None
    photos: tuple[str, ...] = ()

    @property
    def example(self) -> bool:
        return self.path is None and not self.photos


@contextmanager
def open_pdf(path: str | None):
    try:
        file = pymupdf.open(path) if path else pymupdf.open(stream=example_pdf(), filetype="pdf")
        with file:
            if not file.is_pdf or file.page_count < 1:
                raise StudyError("Envie um arquivo PDF com pelo menos uma página.")
            if file.needs_pass:
                raise StudyError("Este PDF está protegido. Abra uma cópia sem senha.")
            yield file
    except (OSError, RuntimeError, pymupdf.FileDataError) as error:
        raise StudyError("Não consegui ler esse PDF. Tente abrir outra cópia do arquivo.") from error


def load_pdf(path: str | None) -> Document:
    with open_pdf(path) as file:
        name = Path(path).name if path else "Fisiologia · Válvula mitral.pdf"
        return Document(name, file.page_count, path)


def load_photos(paths: Sequence[str]) -> Document:
    if not 1 <= len(paths) <= MAX_ITEMS:
        raise StudyError(f"Escolha de uma a {MAX_ITEMS} fotos por vez.")
    name = Path(paths[0]).name if len(paths) == 1 else "Fotos do estudo"
    return Document(name, len(paths), None, tuple(map(str, paths)))


def select_pages(document: Document, request: str) -> tuple[int, ...]:
    if document.photos:
        return tuple(range(1, document.total + 1))
    request = re.sub(r"^p[áa]ginas?\s+", "", request.strip(), flags=re.IGNORECASE)
    pages = set()
    for part in re.split(r"[,;]|\s+e\s+", request, flags=re.IGNORECASE):
        selection = re.fullmatch(r"\s*([0-9]{1,9})(?:\s*[-–—a]\s*([0-9]{1,9}))?\s*", part, re.IGNORECASE)
        if not selection:
            raise StudyError("Informe números ou intervalos de páginas, por exemplo 12 ou 12, 15–16.")
        start = int(selection[1])
        end = int(selection[2] or selection[1])
        if not 1 <= start <= end <= document.total:
            raise StudyError(f"Use páginas de 1 a {document.total} e escreva os intervalos em ordem crescente.")
        if end - start + 1 > MAX_ITEMS:
            raise StudyError(f"Selecione até {MAX_ITEMS} páginas por vez.")
        pages.update(range(start, end + 1))
        if len(pages) > MAX_ITEMS:
            raise StudyError(f"Selecione até {MAX_ITEMS} páginas por vez.")
    return tuple(sorted(pages))


def _photo_jpeg(path: str, size: int) -> bytes:
    try:
        with Image.open(path, formats=PHOTO_FORMATS) as original:
            photo = ImageOps.exif_transpose(original)
            photo.thumbnail((size, size), Image.Resampling.LANCZOS)
            if "A" in photo.getbands() or "transparency" in photo.info:
                photo = photo.convert("RGBA")
                background = Image.new("RGBA", photo.size, "white")
                photo = Image.alpha_composite(background, photo)
            buffer = BytesIO()
            photo.convert("RGB").save(buffer, "JPEG", quality=88)
            return buffer.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        name = Path(path).name
        raise StudyError(f"Não consegui ler {name}. Tente outra imagem em JPG, PNG ou WebP.") from error


def _as_data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + b64encode(jpeg).decode("ascii")


def render_material(document: Document, pages: Sequence[int], *, size: int = 1500) -> list[tuple[int, str, str]]:
    if document.photos:
        return [(number, _as_data_url(_photo_jpeg(document.photos[number - 1], size)), "") for number in pages]
    with open_pdf(document.path) as file:
        images = []
        for number in pages:
            page = file[number - 1]
            scale = size / max(page.rect.width, page.rect.height, 1)
            image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
            images.append((number, _as_data_url(image.tobytes("jpeg", jpg_quality=88)), page.get_text().strip()))
        return images
