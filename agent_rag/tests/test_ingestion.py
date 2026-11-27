from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from agent_rag.ingestion import load_chunks, parse_document, split_text


def test_parse_markdown(tmp_path: Path) -> None:
    path = tmp_path / "guide.MD"
    path.write_text(
        "# 使用指南\n\nRead **this** [guide](https://example.invalid) &amp; save.\n\n"
        "- First item\n- Second item\n\n```python\nprint('hello')\n```",
        encoding="utf-8-sig",
    )

    assert parse_document(path) == (
        "使用指南\n\nRead this guide & save.\n\n"
        "First item\n\nSecond item\n\nprint('hello')"
    )


def test_parse_pdf_pages(tmp_path: Path) -> None:
    path = tmp_path / "guide.pdf"
    writer = PdfWriter()
    for text in ("First page", "", "Last page"):
        page = writer.add_blank_page(width=300, height=300)
        if not text:
            continue
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): DictionaryObject({
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }),
            }),
        })
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 10 10 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(content)
    writer.write(path)

    assert parse_document(path) == "First page\n\nLast page"


@pytest.mark.parametrize(("text", "size", "overlap", "expected"), [
    ("abcdefghij", 4, 1, ["abcd", "defg", "ghij"]),
    ("abcdefgh", 4, 1, ["abcd", "defg", "gh"]),
    ("文本切分", 2, 0, ["文本", "切分"]),
    ("abc", 4, 1, ["abc"]),
    ("", 4, 1, []),
])
def test_split_text(text: str, size: int, overlap: int, expected: list[str]) -> None:
    assert split_text(text, size, overlap) == expected


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (4, -1), (4, 4), (4, 5)])
def test_split_text_rejects_invalid_windows(size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        split_text("content", size, overlap)


def test_load_chunks_adds_source_metadata(tmp_path: Path) -> None:
    path = tmp_path / "notes.md"
    path.write_text("abcdefgh", encoding="utf-8")

    chunks = load_chunks(path, chunk_size=4, overlap=1)

    assert [chunk.text for chunk in chunks] == ["abcd", "defg", "gh"]
    assert [chunk.metadata for chunk in chunks] == [{"source": "notes.md"}] * 3
