import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

import markdown
from pypdf import PdfReader


@dataclass(frozen=True, slots=True)
class Chunk:
    text: str
    metadata: dict[str, str]


class _PlainTextParser(HTMLParser):
    _blocks = {
        "blockquote", "div", "h1", "h2", "h3", "h4", "h5", "h6",
        "li", "p", "pre", "section", "tr",
    }
    _hidden = {"script", "style"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._hidden:
            self.hidden_depth += 1
        if self.hidden_depth:
            return
        if tag in self._blocks or tag in {"br", "hr"}:
            self.parts.append("\n")
        elif tag == "img":
            self.parts.append(dict(attrs).get("alt") or "")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._hidden and self.hidden_depth:
            self.hidden_depth -= 1
        if not self.hidden_depth and tag in self._blocks:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            self.parts.append(data)


def parse_document(path: str | Path) -> str:
    """Extract plain text from UTF-8 Markdown or a text-based PDF."""
    path = Path(path)
    match path.suffix.lower():
        case ".md" | ".markdown":
            html = markdown.markdown(path.read_text(encoding="utf-8-sig"), extensions=["fenced_code"])
            parser = _PlainTextParser()
            parser.feed(html)
            parser.close()
            return re.sub(r"\n{3,}", "\n\n", "".join(parser.parts)).strip()
        case ".pdf":
            with path.open("rb") as stream:
                pages = [page.extract_text().strip() for page in PdfReader(stream).pages]
            return "\n\n".join(page for page in pages if page)
        case _:
            raise ValueError(f"Unsupported document extension: {path.suffix!r}")


def split_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Split text by character count, retaining overlap between windows."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must satisfy 0 <= overlap < chunk_size")

    chunks = []
    for start in range(0, len(text), chunk_size - overlap):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
    return chunks


def load_chunks(path: str | Path, chunk_size: int = 800, overlap: int = 100) -> list[Chunk]:
    """Parse a document and attach the source filename to each nonblank chunk."""
    path = Path(path)
    return [
        Chunk(text=text, metadata={"source": path.name})
        for text in split_text(parse_document(path), chunk_size, overlap)
        if text.strip()
    ]
