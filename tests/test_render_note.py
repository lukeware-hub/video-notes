import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "video-notes" / "scripts" / "render_note.py"
spec = importlib.util.spec_from_file_location("render_note", SCRIPT)
render_note = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render_note)

NOTE = """# Fé e Graça

- **URL:** https://www.youtube.com/watch?v=dQw4w9WgXcQ
- **Canal:** Canal X

## Capítulos

- [0:00](https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=0s) Introdução

## Resumo

O vídeo fala de **graça** e amor.

## Texto completo

Primeiro parágrafo com ç, ã e é.

Segundo parágrafo.

## Conclusão

Conclusão final.
"""


def test_parse_blocks():
    blocks = render_note.parse_blocks(NOTE)
    assert blocks[0] == ("h1", "Fé e Graça")
    assert ("bullet", "**URL:** https://www.youtube.com/watch?v=dQw4w9WgXcQ") in blocks
    assert ("h2", "Resumo") in blocks
    assert ("p", "Primeiro parágrafo com ç, ã e é.") in blocks
    assert ("p", "Segundo parágrafo.") in blocks


def test_parse_blocks_joins_wrapped_paragraph_lines():
    assert render_note.parse_blocks("linha um\nlinha dois\n\noutro") == [
        ("p", "linha um linha dois"), ("p", "outro"),
    ]


def test_parse_inline():
    runs = render_note.parse_inline("a **b** [c](http://x) https://y.z d")
    assert runs == [
        ("a ", None, False),
        ("b", None, True),
        (" ", None, False),
        ("c", "http://x", False),
        (" ", None, False),
        ("https://y.z", "https://y.z", False),
        (" d", None, False),
    ]


def test_render_pdf(tmp_path):
    from pypdf import PdfReader

    note = tmp_path / "nota.md"
    note.write_text(NOTE, encoding="utf-8")
    out = render_note.render(note, "pdf")
    assert out == tmp_path / "nota.pdf"
    reader = PdfReader(str(out))
    text = "".join(page.extract_text() for page in reader.pages)
    assert "Fé e Graça" in text
    assert "ç, ã e é" in text
    assert reader.metadata.title == "Fé e Graça"


def test_render_docx(tmp_path):
    docx = pytest.importorskip("docx")
    note = tmp_path / "nota.md"
    note.write_text(NOTE, encoding="utf-8")
    out = render_note.render(note, "docx", tmp_path / "x.docx")
    doc = docx.Document(str(out))
    texts = [p.text for p in doc.paragraphs]
    assert texts[0] == "Fé e Graça"
    assert "Primeiro parágrafo com ç, ã e é." in texts
    assert doc.core_properties.title == "Fé e Graça"


def test_main_prints_path(tmp_path, capsys):
    note = tmp_path / "nota.md"
    note.write_text(NOTE, encoding="utf-8")
    render_note.main([str(note), "--to", "pdf"])
    assert capsys.readouterr().out.strip().splitlines()[-1] == str(tmp_path / "nota.pdf")


def test_main_missing_note(tmp_path):
    with pytest.raises(SystemExit) as exc:
        render_note.main([str(tmp_path / "nope.md"), "--to", "pdf"])
    assert "not found" in str(exc.value.code)
